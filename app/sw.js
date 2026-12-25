importScripts("./reader-cache.js?v=reader-20261218b");
const name=RadarCache.cacheName;
const root = new URL("./",self.location);
const shared=['../assets/resource-nav.css?v=journals-20261221b','../assets/images/manslow-wechat-258.jpg','../assets/wechat-header.css?v=follow-20261219b','../assets/wechat-header.js?v=follow-20261219a',
 '../assets/funding-browser.js?v=search-20261219a','../assets/funding-browser.css?v=search-20261219a',"./reader-cache.js?v=reader-20261218b","./bookmarks.js?v=reader-20261218c","../assets/reader-utils.js?v=reader-20261218b",
 '../assets/related-search.js?v=journals-20261225a','../assets/related-search.css?v=search-20261219a',
'../assets/bestblogs.js?v=weekly-20261217','../assets/bestblogs.css?v=weekly-20261217',
 '../assets/funding-meetings.js?v=meetings-20261216','../assets/research-craft.css?v=classics-20261221a','../assets/research-craft.js?v=classics-20261221a',
 '../assets/theme.css?v=journal-20261216','./mobile.css?v=paths-20261219a',
 '../assets/signal-sweep.svg?v=journal-20261216',
 '../assets/research-practice.js?v=reader-20261218b','../assets/teacher-shelf.js?v=search-20261219a',
 '../assets/research-practice.css?v=meetings-20261216','../assets/teacher-shelf.css?v=craft-20261216'];
shared.push('../assets/study-links.css?v=20261225d','../assets/study-links.js?v=20261225d');
const visuals=['../assets/images/grant-policy-research-path-pine-20261216.png','../assets/images/grant-policy-research-path-light-20260701.png','../assets/screenshots/research-first-principles-20260701.png'];
self.addEventListener('install',e=>e.waitUntil(caches.open(name).then(c=>c.addAll(['./','./mobile.js?v=journals-20261221b','./mobile.webmanifest',...shared])).then(()=>self.skipWaiting())));
self.addEventListener('activate',e=>e.waitUntil(self.clients.claim()));
self.addEventListener("fetch",e=>{
 if(e.request.method!=="GET")return;
 const u=new URL(e.request.url);
 if(u.origin!==root.origin)return;
 if(u.href.startsWith(new URL("../data/",root).href)&&RadarCache.supported.test(u.pathname)){
   e.respondWith(RadarCache.data(e.request,()=>fetch(e.request)).catch(()=>Response.error()));
   return;
 }
 const asset=[...shared,...visuals].some(p=>new URL(p,root).href===u.href.split("#")[0]);
 const page=e.request.mode==="navigate" && [root.pathname,root.pathname+"index.html"].includes(u.pathname);
 if(!asset&&!page&&!u.href.startsWith(root.href))return;
 e.respondWith((async()=>{
   const key=page?root.href:u.href;
   const store=await caches.open(name).catch(()=>null);
   try{
     const r=await fetch(e.request);
     if(!r.ok)throw Error();
     if(page&&!r.headers.get("content-type")?.includes("text/html"))throw Error();
     if(store)await store.put(key,r.clone()).catch(()=>{});
     return r;
   }catch{
     const cached=await store?.match(key);
     return cached||Response.error();
   }
 })());
});
