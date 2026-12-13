const name='slow-radar-mobile-v1';
self.addEventListener('install',e=>e.waitUntil(caches.open(name).then(c=>c.addAll(['./','./mobile.js','./mobile.webmanifest'])).then(()=>self.skipWaiting())));
self.addEventListener('activate',e=>e.waitUntil(self.clients.claim()));
self.addEventListener('fetch',e=>{
 const u=new URL(e.request.url),root=new URL('./',self.location).href;
 const data=u.href.startsWith(new URL('../data/',root).href)&&/\/(latest-24h|research-ai-weekly|latest-grants-24h|model-scores|latest-slow-professor-7d|github-projects)\.json$/.test(u.pathname);
 if(!data&&!u.href.startsWith(root))return;
 e.respondWith((async()=>{
 const c=await caches.open(name),k=e.request.mode==='navigate'?root:u.href;
 try{const r=await fetch(e.request);if(!r.ok)throw Error();if(data&&!Array.isArray((await r.clone().json()).items))throw Error();await c.put(k,r.clone()).catch(()=>{});return r}
 catch{const old=await c.match(k);if(!old)return Response.error();if(!data)return old;return new Response(old.body,{headers:{'Content-Type':'application/json','X-Radar-Cache':'1'}})}
 })())
});
