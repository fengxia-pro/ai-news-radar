const name='slow-radar-mobile-v1';
const shared=['../assets/research-practice.js?v=practice-20261215','../assets/teacher-shelf.js?v=books-20261215',
 '../assets/research-practice.css?v=practice-20261215','../assets/teacher-shelf.css?v=books-20261215'];
const visuals=['../assets/images/grant-policy-research-path-light-20260701.png','../assets/screenshots/research-first-principles-20260701.png'];
self.addEventListener('install',e=>e.waitUntil(caches.open(name).then(c=>c.addAll(['./','./mobile.js?v=practice-20261215','./mobile.webmanifest',...shared])).then(()=>self.skipWaiting())));
self.addEventListener('activate',e=>e.waitUntil(self.clients.claim()));
self.addEventListener('fetch',e=>{
 const u=new URL(e.request.url),root=new URL('./',self.location).href;
 const data=u.href.startsWith(new URL('../data/',root).href)&&/\/(latest-24h|research-ai-weekly|research-ai-practice|book-ratings|book-guides|grant-books|latest-grants-24h|model-scores|latest-slow-professor-7d|github-projects)\.json$/.test(u.pathname);
 const asset=[...shared,...visuals].some(p=>new URL(p,root).href===u.href);
 if(!data&&!asset&&!u.href.startsWith(root))return;
 e.respondWith((async()=>{
 const c=await caches.open(name),k=e.request.mode==='navigate'?root:u.href;
 try{const r=await fetch(e.request);if(!r.ok)throw Error();if(data){const payload=await r.clone().json();if(!Array.isArray(u.pathname.endsWith('/book-ratings.json')?payload.topics:payload.items))throw Error()}await c.put(k,r.clone()).catch(()=>{});return r}
 catch{const old=await c.match(k);if(!old)return Response.error();if(!data)return old;return new Response(old.body,{headers:{'Content-Type':'application/json','X-Radar-Cache':'1'}})}
 })())
});
