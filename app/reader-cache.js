/* Runs on the first page view as well as in the service worker after it takes control. */
((root) => {
  "use strict";
  const cacheName = "slow-radar-mobile-v1";
  const supported = /\/(latest-24h|bestblogs-weekly|research-ai-weekly|research-ai-practice|research-craft|book-ratings|book-themes|book-guides|grant-books|latest-grants-24h|model-scores|latest-slow-professor-7d|github-projects)\.json$/;
  function valid(url, d) {
    if (!d || typeof d !== "object") return false;
    if (/\/book-(ratings|themes)\.json$/.test(url)) return !!(Array.isArray(d.topics) && d.topics.length && d.thresholds?.douban >= 8.5 && d.thresholds?.jd >= 98 && d.min_count >= 100);
    if (!Array.isArray(d.items)) return false;
    if (/\/latest-24h\.json$/.test(url)) {
      const t = Date.parse(d.generated_at);
      return Number.isFinite(t) && t < Date.now()+300000 && d.items.length > 0 &&
        (d.total_items == null || d.items.length === d.total_items) &&
        d.items.every(x => {
          if (typeof x?.title !== "string" || !x.title.trim() || typeof x?.url !== "string" ||
              !/^https?:\/\/[^/]/i.test(x.url) || /[\x00-\x1f\\]/.test(x.url)) return false;
          try {
            const url = new URL(x.url);
            return url.hostname && !url.username && !url.password;
          } catch {return false;}
        });
    }
    if (/\/model-scores\.json$/.test(url)) return d.research_metrics?.length === 6;
    return /\/research-ai-weekly\.json$/.test(url) || d.items.length > 0;
  }
  function response(data, saved, offline=false) {
    const headers = new Headers({"Content-Type":"application/json; charset=utf-8", "Cache-Control":"no-store"});
    if (saved) headers.set("X-Radar-Saved",saved);
    if (offline) headers.set("X-Radar-Cache","1");
    return new Response(JSON.stringify(data),{headers});
  }
  async function data(request, get) {
    const key = new URL(request.url || request,root.location.href);
    key.search = ""; key.hash = "";
    if (key.origin !== root.location.origin || !supported.test(key.pathname)) throw Error("Unsupported data file");
    const store = await Promise.resolve().then(()=>root.caches.open(cacheName)).catch(()=>null);
    let old;
    async function lastGood() {
      try {
        const prev = await store?.match(key.href);
        if (!prev) return;
        const body = await prev.json();
        if (valid(key.pathname,body)) return {body, saved:prev.headers.get("X-Radar-Saved")};
      } catch { /* The storage quota or a private window can disable Cache Storage. */ }
    }
    try {
      const incoming = await get();
      if (!incoming.ok) throw Error("No edition");
      const body = await incoming.json();
      if (!valid(key.pathname,body)) throw Error("Invalid edition");
      if (incoming.headers.has("X-Radar-Cache")) return response(body,incoming.headers.get("X-Radar-Saved"),true);
      if (!store) return response(body);
      if (/\/latest-24h\.json$/.test(key.pathname)) {
        old = await lastGood();
        if (old && Date.parse(old.body.generated_at)>Date.parse(body.generated_at)) return response(old.body,old.saved,true);
      }
      const saved = new Date().toISOString();
      const live = response(body,saved);
      try { await store.put(key.href, live.clone()); }
      catch { return response(body); }
      return live;
    } catch (error) {
      old ||= await lastGood();
      if (!old) throw error;
      return response(old.body,old.saved,true);
    }
  }
  function get(path, timeout=18000) {
    const fetchLive = () => fetch(path,{cache:"no-store",signal:AbortSignal.timeout?.(timeout)});
    if (navigator.serviceWorker?.controller?.scriptURL?.includes("/app/sw.js")) {
      // A controller can still be the previous release during an app upgrade.
      return fetchLive().then(r => r.headers.has("X-Radar-Saved") || r.headers.has("X-Radar-Cache") ?
          r : data(path, () => Promise.resolve(r))).catch(error=>data(path,()=>Promise.reject(error)));
    }
    return data(path,fetchLive);
  }
  root.RadarCache = Object.freeze({valid,cacheName,supported,data,get});
})(globalThis);
