const name='slow-radar-mobile-v1';
const shared=['../assets/bestblogs.js?v=weekly-20261217','../assets/bestblogs.css?v=weekly-20261217',
 '../assets/funding-meetings.js?v=meetings-20261216','../assets/research-craft.css?v=reading-20261216b','../assets/research-craft.js?v=reading-20261216b',
 '../assets/theme.css?v=journal-20261216','./mobile.css?v=journal-20261216',
 '../assets/signal-sweep.svg?v=journal-20261216',
 '../assets/research-practice.js?v=brief-20261216','../assets/teacher-shelf.js?v=craft-20261216',
 '../assets/research-practice.css?v=meetings-20261216','../assets/teacher-shelf.css?v=craft-20261216'];
const visuals=['../assets/images/grant-policy-research-path-pine-20261216.png','../assets/images/grant-policy-research-path-light-20260701.png','../assets/screenshots/research-first-principles-20260701.png'];
self.addEventListener('install',e=>e.waitUntil(caches.open(name).then(c=>c.addAll(['./','./mobile.js?v=weekly-20261217','./mobile.webmanifest',...shared])).then(()=>self.skipWaiting())));
self.addEventListener('activate',e=>e.waitUntil(self.clients.claim()));
self.addEventListener('fetch',e=>{
 const u=new URL(e.request.url),root=new URL('./',self.location).href;
 const data=u.href.startsWith(new URL('../data/',root).href)&&/\/(latest-24h|bestblogs-weekly|research-ai-weekly|research-ai-practice|research-craft|book-ratings|book-themes|book-guides|grant-books|latest-grants-24h|model-scores|latest-slow-professor-7d|github-projects)\.json$/.test(u.pathname);
 // SVG <use> addresses a symbol, while the cache holds its enclosing file.
 const asset=[...shared,...visuals].some(p=>new URL(p,root).href===u.href.split('#')[0]);
 if(!data&&!asset&&!u.href.startsWith(root))return;
 e.respondWith((async()=>{
 const c=await caches.open(name),k=e.request.mode==='navigate'?root:u.href;
 try{const r=await fetch(e.request);if(!r.ok)throw Error();if(data){const payload=await r.clone().json();if(!Array.isArray(/\/book-(ratings|themes)\.json$/.test(u.pathname)?payload.topics:payload.items))throw Error()}await c.put(k,r.clone()).catch(()=>{});return r}
 catch{const old=await c.match(k);if(!old)return Response.error();if(!data)return old;return new Response(old.body,{headers:{'Content-Type':'application/json','X-Radar-Cache':'1'}})}
 })())
});
