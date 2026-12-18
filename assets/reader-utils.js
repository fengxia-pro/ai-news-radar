/* The publication time and the time we first saw a story mean different things. */
((root) => {
  "use strict";
  const names = {
    official_ai: "AI 官方动态", curated_media: "科技媒体精选", opmlrss: "订阅精选",
    "Official AI Updates": "AI 官方动态", "Curated Media": "科技媒体精选",
    "Hugging Face Blog": "Hugging Face 官方博客", "GitHub Changelog": "GitHub 更新日志",
    "Google AI Blog": "谷歌 AI 博客", "OpenAI News": "OpenAI 官方动态",
    "Google DeepMind Blog": "谷歌 DeepMind 博客", "Claude Code Releases": "Claude Code 版本更新",
    "Microsoft AI Blog": "微软 AI 博客", "NVIDIA Generative AI Blog": "英伟达生成式 AI 博客",
    "Hacker News": "Hacker News 社区", "Wired AI": "《连线》AI 频道",
  };
  function source(label) {
    return Object.prototype.hasOwnProperty.call(names,label) ? names[label] : label;
  }
  function link(raw) {
    if (typeof raw !== "string" || !/^https?:\/\/[^/]/i.test(raw) || /[\x00-\x1f\\]/.test(raw)) return "";
    try {
      const u = new URL(raw);
      return u.hostname && !u.username && !u.password ? raw : "";
    } catch { return ""; }
  }
  function kind(x,at) {
    const stamp = Date.parse(at), p = Date.parse(x.published_at), seen = Date.parse(x.first_seen_at);
    if (!Number.isFinite(stamp)) return "unknown";
    const within = n => Number.isFinite(n) && n <= stamp+300000 && n >= stamp-86400000;
    if (within(p)) return "published";
    if (!Number.isFinite(p) && within(seen)) return "discovered";
    return "unverified";
  }
  function when(x,at,format) {
    if (x.retained_at) return "上次收录 " + format(x.retained_at);
    const result = kind(x,at);
    if (result === "published") return format(x.published_at);
    if (result === "discovered") return "新发现 " + format(x.first_seen_at);
    return "发布时间待核";
  }
  function timeSummary(rows,at) {
    const out = {published:0, discovered:0, unverified:0};
    for (const row of rows) {
      const k = kind(row,at);
      if (k in out) ++out[k];
    }
    return [out.published && ("近 24 小时发布 " + out.published + " 条"),
      out.discovered && ("新发现 " + out.discovered + " 条"),
      out.unverified && ("时间待核 " + out.unverified + " 条")].filter(Boolean).join(" · ");
  }
  function freshness(at, critical) {
    const age = Date.now() - Date.parse(at);
    const alerts = [];
    if (!Number.isFinite(age) || age < -300000) alerts.push("采集时间待核，请以来源页面为准。");
    else if (age > 86400000) alerts.push("新闻已超过 24 小时未更新。以下为上次采集的内容。");
    if (Array.isArray(critical) && critical.length) alerts.push(critical.join("、") + " 本次未取到内容，请查看官方通知。");
    return alerts.join(" ");
  }
  root.RadarReader = Object.freeze({source, link, kind, when, timeSummary, freshness});
})(globalThis);
