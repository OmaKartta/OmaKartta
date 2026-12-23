# OmaKartta · tontin aluetarkistuksen aineistot

Tarkistuskortti käyttää saman sivuston `parcel-data/`-hakemistoa. Valitun palstan
rajausta ei lähetetä Sykelle. Selain lataa vain palstan rajauslaatikon alueelle
osuvat tiedostot ja testaa leikkauksen koko palstan aluegeometrialla.

## Aineistojen valmistelu

Tarvitset Python 3:n, GDALin Python-sidokset, GEOSin ja Deflate64-pakkausta tukevan `unzip`-komennon (esimerkiksi Debianin
`python3-gdal`). Tulva-arkistot ovat yli 5 Gt kappaleelta ja puretut GeoPackaget
selvästi suurempia. Varaa vähintään 35 Gt vapaata levytilaa kohdelevylle.
Aineistot käsitellään yksi paketti kerrallaan.

```sh
/usr/bin/python3 scripts/build-parcel-data.py --output preview/parcel-data
```

Jos ZIP-tiedostot ovat valmiina, käytä lisäksi `--packages /polku/paketteihin`.
Tee jokainen uusi aineistopäivitys uuteen tyhjään kohdehakemistoon. Jos ajo keskeytyy, käynnistä sama komento uudelleen samoilla lähtöaineistoilla. Työkalu käyttää kohteen .staging-hakemistossa olevat valmiit lähteet uudelleen. Valitse uusi kohde, jos lähtöaineistot vaihtuvat. Työkalu luo hakemiston vasta,
kun kaikki aineistot on käsitelty ja hakemistoindeksi valmis. Kopioi samalle
esikatselutasolle kehityshaaran `index.html`, `sw.js` ja sivuston muut tiedostot
ja palvele hakemistoa HTTP-palvelimella. Julkinen sivusto tarvitsee koodin rinnalle
samalla tavalla rakennetun kokonaisen `parcel-data/`-hakemiston. Sivusto ei tee
automaattista julkaisua tai aineistojen latausta Sykeltä.

Aineistolähde on Suomen ympäristökeskus (Syke), CC BY 4.0. Luettelo sisältää
lähdepaketit ja niiden tiedostopäivät. Tulvatarkistus sisältää 1/100 vuoden
vesistö- ja meritulvan peittämät luokat 1–5 ja 11. Rajaukset muunnetaan WGS 84
-koordinaatistoon ja leikataan 0,25 asteen ruutuihin ilman yksinkertaistusta.
Osumaton tulos kuvaa käytettyä aineistoversiota ja sen kattavuutta.
