#!/usr/bin/env python3
"""Build same-origin parcel-check tiles from Syke download packages."""
import argparse
from datetime import date
import gzip
import json
import math
from pathlib import Path
import shutil
import subprocess
import tempfile
from urllib.request import urlopen
from zipfile import ZipFile

from osgeo import ogr, osr

SIZE = 0.25
DOWNLOADS = "https://wwwd3.ymparisto.fi/d3/gis_data/spesific/"
FLOODS = "https://sykedata.ymparisto.fi/gisdata-1/tulva/tulvavaaravyohykkeet/"
SOURCES = [
    ("groundwater", "Pohjavesialueet", DOWNLOADS, "pohjavesialueet", ["PvesiAlue"], None),
    ("protection", "Valtion luonnonsuojelualueet", DOWNLOADS, "luonnonsuojelualueet_valtio", ["LsAlueValtio"], None),
    ("protection", "Yksityiset luonnonsuojelualueet", DOWNLOADS, "luonnonsuojelualueet_yksityinen", ["LsAlueYks"], None),
    ("protection", "Natura 2000", DOWNLOADS, "natura", ["natura2000sac_alueet", "natura2000spa_alueet"], None),
    ("flood", "Vesistötulva 1/100 vuotta", FLOODS, "tulvavaaravyohykkeet_vesisto", ["maartlvves0100syv"], "syvysuojluokka_id"),
    ("flood", "Meritulva 1/100 vuotta", FLOODS, "tulvavaaravyohykkeet_meri", ["maartlvmeri0100syv"], "syvsuojluokka_id"),
]

def polygons(geometry):
    if geometry is None or geometry.IsEmpty():
        return
    name = geometry.GetGeometryName()
    if name == "POLYGON":
        yield geometry
    elif name in ("MULTIPOLYGON", "GEOMETRYCOLLECTION"):
        for member in geometry:
            yield from polygons(member)

def rectangles(geometry):
    west, east, south, north = geometry.GetEnvelope()
    for x in range(math.floor(west / SIZE), math.floor(east / SIZE) + 1):
        for y in range(math.floor(south / SIZE), math.floor(north / SIZE) + 1):
            w, s = x * SIZE, y * SIZE
            e, n = w + SIZE, s + SIZE
            bounds = ogr.CreateGeometryFromWkt(f"POLYGON (({w} {s},{e} {s},{e} {n},{w} {n},{w} {s}))")
            yield f"{x}_{y}", bounds

def export_layer(layer, field, target, scratch, tiles):
    src = layer.GetSpatialRef().Clone()
    src.SetAxisMappingStrategy(osr.OAMS_TRADITIONAL_GIS_ORDER)
    transform = osr.CoordinateTransformation(src, target)
    if field:
        if layer.GetLayerDefn().GetFieldIndex(field) < 0:
            raise ValueError(f"{layer.GetName()}: missing {field}")
        layer.SetAttributeFilter(f"{field} IN (1,2,3,4,5,11)")
    count = 0
    for feature in layer:
        geometry = feature.GetGeometryRef()
        if geometry is None or geometry.IsEmpty():
            raise ValueError(f"{layer.GetName()}: missing geometry")
        geometry = geometry.Clone()
        geometry.FlattenTo2D()
        if geometry.Transform(transform) != 0:
            raise ValueError(f"{layer.GetName()}: transform failed")
        if not geometry.IsValid():
            geometry = geometry.MakeValid()
        parts = list(polygons(geometry))
        if not parts:
            raise ValueError(f"{layer.GetName()}: no polygon geometry")
        for part in parts:
            for tile, rect in rectangles(part):
                clipped = part if rect.Contains(part) else rect.Intersection(part)
                for polygon in polygons(clipped):
                    with (scratch / tile).open("a", encoding="utf-8") as file:
                        file.write(polygon.ExportToJson() + "\n")
                    tiles.add(tile)
                    count += 1
    if not count:
        raise ValueError(f"{layer.GetName()}: no output polygons")
    return count

def build_source(spec, packages, output, target):
    group, label, base, name, names, field = spec
    url = base + name + ".zip"
    with tempfile.TemporaryDirectory(dir=output.parent) as temp:
        scratch = Path(temp)
        archive = packages / (name + ".zip") if packages else scratch / "source.zip"
        if not packages:
            with urlopen(url, timeout=180) as response, archive.open("wb") as file:
                shutil.copyfileobj(response, file, length=1024 * 1024)
        tiles = set()
        with ZipFile(archive) as zipped:
            if field:
                member, = [i for i in zipped.infolist() if i.filename.lower().endswith(".gpkg")]
                path = scratch / "source.gpkg"
                with path.open("wb") as destination:
                    subprocess.run(["unzip", "-p", str(archive.resolve()), member.filename],
                                   stdout=destination, check=True)
                data = ogr.Open(str(path))
                layers = [data.GetLayerByName(layer) for layer in names]
                if any(layer is None for layer in layers):
                    raise ValueError(f"{name}: expected {names}; found {[l.GetName() for l in data]}")
                updated = date(*member.date_time[:3]).isoformat()
            else:
                members = {Path(i.filename).stem.lower(): i for i in zipped.infolist()
                           if i.filename.lower().endswith(".shp")}
                selected = [members[layer.lower()] for layer in names]
                datasets = [ogr.Open(f"/vsizip/{archive.resolve()}/{member.filename}") for member in selected]
                layers = [data.GetLayer(0) for data in datasets]
                updated = max(date(*member.date_time[:3]).isoformat() for member in selected)
            count = sum(export_layer(layer, field, target, scratch, tiles) for layer in layers)
        directory = output / name
        directory.mkdir()
        for tile in sorted(tiles):
            with (scratch / tile).open(encoding="utf-8") as source, gzip.open(directory / (tile + ".json.gz"), "wt", encoding="utf-8") as result:
                result.write("[")
                for i, line in enumerate(source):
                    result.write(("," if i else "") + line.strip())
                result.write("]")
        print(f"{name}: {count} polygons in {len(tiles)} tiles", flush=True)
        return {"id": name, "group": group, "label": label, "updated": updated, "url": url, "tiles": sorted(tiles)}

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--packages", type=Path, help="directory with predownloaded ZIP packages")
    parser.add_argument("--output", type=Path, default=Path("parcel-data"))
    parser.add_argument("--preview-without-flood", action="store_true",
                        help="build a development dataset without flood packages")
    args = parser.parse_args()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    if args.output.exists():
        parser.error("output already exists; choose a fresh directory")
    ogr.UseExceptions()
    target = osr.SpatialReference()
    target.ImportFromEPSG(4326)
    target.SetAxisMappingStrategy(osr.OAMS_TRADITIONAL_GIS_ORDER)
    staging = args.output.with_name(args.output.name + (".preview.staging" if args.preview_without_flood else ".staging"))
    staging.mkdir(exist_ok=True)
    sources = []
    for spec in SOURCES:
        if args.preview_without_flood and spec[0] == "flood":
            continue
        name = spec[3]
        directory = staging / name
        metadata = directory / "source.json"
        if directory.exists():
            source = json.loads(metadata.read_text(encoding="utf-8"))
            if (source["id"] != name or source["group"] != spec[0] or
                    not all((directory / (tile + ".json.gz")).is_file() for tile in source["tiles"])):
                raise ValueError(f"{name}: staged data incomplete; use a fresh output path")
            print(f"{name}: reusing completed tiles", flush=True)
        else:
            with tempfile.TemporaryDirectory(dir=args.output.parent) as temp:
                output = Path(temp)
                source = build_source(spec, args.packages, output, target)
                ready = output / name
                (ready / "source.json").write_text(json.dumps(source, ensure_ascii=False), encoding="utf-8")
                ready.rename(directory)
        sources.append(source)
    manifest = {"schema": 1, "tileSize": SIZE, "attribution": "Suomen ympäristökeskus (Syke), CC BY 4.0", "sources": sources}
    if args.preview_without_flood:
        manifest["previewWithoutFlood"] = True
    (staging / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False), encoding="utf-8")
    staging.rename(args.output)


if __name__ == "__main__":
    main()
