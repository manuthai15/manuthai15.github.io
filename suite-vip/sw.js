// Suite VIP : garde l'appli disponible hors connexion + reçoit les fichiers partagés
const C='suitevip-v13';
const SHARE='suitevip-partage';
const FILES=['./','index.html','manifest.webmanifest','icon-192.png','icon-512.png'];
self.addEventListener('install',e=>{e.waitUntil(caches.open(C).then(c=>c.addAll(FILES)).catch(()=>{}));self.skipWaiting()});
self.addEventListener('activate',e=>{e.waitUntil(caches.keys().then(ks=>Promise.all(ks.filter(k=>k.startsWith('suitevip-')&&k!==C&&k!==SHARE).map(k=>caches.delete(k)))));self.clients.claim()});
// « Partager → Suite VIP » : Android envoie les fichiers ici
async function recevoir(req){
  try{
    const fd=await req.formData();
    const fs=fd.getAll('fichiers').filter(f=>f&&typeof f!=='string'&&f.size);
    const c=await caches.open(SHARE);
    for(const k of await c.keys())await c.delete(k);
    let i=0;
    for(const f of fs){
      await c.put('./partage-fichier/'+(i++),new Response(f,{headers:{'content-type':f.type||'application/octet-stream','x-nom':encodeURIComponent(f.name||('fichier-'+i))}}));
    }
    const txt=[fd.get('title'),fd.get('text'),fd.get('url')].filter(Boolean).join('\n');
    if(txt)await c.put('./partage-texte',new Response(txt));
  }catch(e){}
  return Response.redirect('./?partage=1',303);
}
self.addEventListener('fetch',e=>{
  const u=new URL(e.request.url);
  if(e.request.method==='POST'&&u.pathname.endsWith('/partage')){e.respondWith(recevoir(e.request));return}
  if(e.request.method!=='GET'||u.pathname.includes('/__natif/'))return;
  e.respondWith(fetch(e.request,{cache:'no-cache'}).then(r=>{if(r.ok||r.type==='opaque'){const cp=r.clone();caches.open(C).then(c=>c.put(e.request,cp)).catch(()=>{})}return r}).catch(()=>caches.match(e.request,{ignoreSearch:true})));
});
