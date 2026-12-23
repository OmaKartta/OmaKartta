const prefix='omakartta-shell-',cacheName=prefix+'0714-tarkistuskortti-pdf';
const home=new URL('./',self.registration.scope).href;
const assets=['./','index.html','manifest.json','icon-180.png','icon-192.png','icon-512.png','icon.svg'].map(p=>new URL(p,home).href);
const vendor={"https://cdn.jsdelivr.net/npm/leaflet@1.9.4/dist/leaflet.css":"sha384-sHL9NAb7lN7rfvG5lfHpm643Xkcjzp4jFvuavGOndn6pjVqS6ny56CAt3nsEVT4H","https://cdn.jsdelivr.net/npm/leaflet@1.9.4/dist/leaflet.js":"sha384-cxOPjt7s7Iz04uaHJceBmS+qpjv2JkIHNVcuOrM+YHwZOmJGBXI00mdUXEq65HTH","https://cdn.jsdelivr.net/npm/@turf/turf@7.2.0/turf.min.js":"sha384-ll8qH0IE3im19Dtlr1jtv5fdy+gm+0bx8T4+OYxPeJpc6PO1XLNFnyvdzaKJ78bU"};
self.addEventListener('install',e=>e.waitUntil((async()=>{
 const cache=await caches.open(cacheName);
 await Promise.all([...assets,...Object.keys(vendor)].map(async u=>{
  const r=await fetch(u,{cache:'reload',credentials:'omit',integrity:vendor[u]||''});
  if(!r.ok)throw Error('Offline asset unavailable');
  if((u===home||u===assets[1])&&!(await r.clone().text()).includes('OmaKartta-offline-0714-tarkistuskortti-pdf'))throw Error('Version mismatch');
  await cache.put(u,r);
 }));
 await self.skipWaiting();
})()));
self.addEventListener('activate',e=>e.waitUntil((async()=>{
 for(const key of await caches.keys())if(key.startsWith(prefix)&&key!==cacheName)await caches.delete(key);
 await self.clients.claim();
})()));
self.addEventListener('message',e=>{
 if(e.data==='omakartta-ready'&&e.ports[0])e.waitUntil((async()=>{
  const c=await caches.open(cacheName);
  const ok=(await Promise.all([...assets,...Object.keys(vendor)].map(u=>c.match(u)))).every(Boolean);
  e.ports[0].postMessage(ok?'OmaKartta-offline-0714-tarkistuskortti-pdf':'');
 })());
});
self.addEventListener('fetch',e=>{
 const r=e.request;if(r.method!=='GET')return;
 const u=new URL(r.url);u.hash='';
 if(r.mode==='navigate')u.search='';
 if(!assets.includes(u.href)&&!Object.hasOwn(vendor,u.href))return;
 e.respondWith((async()=>{
  const c=await caches.open(cacheName),saved=await c.match(u.href);
  if(r.mode==='navigate'){
   const ctl=new AbortController(),timer=setTimeout(()=>ctl.abort(),4500);
   try{const res=await fetch(r,{signal:ctl.signal});if(res.ok)return res}
   catch{}finally{clearTimeout(timer)}
  }
  return saved||fetch(r);
 })());
});
