// Both readers use the same two meeting series. All counts come from deduplicated records.
window.RadarMeetings = (() => {
  const name="香山会议和双清论坛";
  const sources=[
    ["grant_xssc","香山科学会议","https://xssc.ac.cn/waiwangNew/index.html#/xsscNew/homeNew"],
    ["grant_shuangqing","双清论坛","https://www.nsfc.gov.cn/p1/4086/sqlt.html"]
  ];
  function kind(x) {
    if(x.site_id==="grant_xssc_news") return "grant_xssc";
    if(x.site_id==="grant_xssc" || x.site_id==="grant_shuangqing") return x.site_id;
    const title=String(x.title_zh || x.title || "").replace(/\s+/g,"");
    if (x.site_id==="grant_nsfc" || x.grant_source_type==="conference") {
      if(/双清论坛/.test(title))return "grant_shuangqing";
      if(/香山(?:科学)?会议/.test(title))return "grant_xssc";
    }
    return "";
  }
  function isMeeting(x) { return Boolean(kind(x)); }
  function day(stamp) {
    return Number.isFinite(Date.parse(stamp)) ? new Date(stamp).toLocaleDateString("sv-SE",{timeZone:"Asia/Shanghai"}) : "";
  }
  function render(container,active,records,checks) {
    if(!container)return;
    container.replaceChildren();
    container.hidden=!active;
    if(!active)return;
    for (const [id,label,url] of sources) {
      const count=records.filter(x=>kind(x)===id).length;
      const link=document.createElement("a");
      link.href=url;link.target="_blank";link.rel="noopener noreferrer";
      link.textContent=label+(count?" "+count+" 条":"")+" ↗";
      link.setAttribute("aria-label",label+(count?"，已收录 "+count+" 条":"")+"，打开官方网站");
      container.append(link);
    }
    const feeds=[["grant_xssc","香山会议公告与动态"],["grant_xssc_news","香山会后报道"],["grant_shuangqing","双清论坛"]];
    for(const [id,label] of feeds){
      const check=checks?.find(x=>x.site_id===id);
      if(check?.ok===false){
        const warning=document.createElement("span");
        const last=day(check.last_success_at);
        warning.textContent=label+"本次未更新"+(last && check.cached?"，沿用 "+last+" 的记录":"");warning.className="meeting-warning";container.append(warning);
      }
    }
    const hint=document.createElement("span");
    const times=feeds.map(([k])=>day(checks?.find(x=>x.site_id===k)?.last_success_at));
    const when=times[0] && times.every(d=>d===times[0])?"最近核查 "+times[0]+"（北京） · ":"";
    hint.textContent=when+"同一场会议的公告和报道分开收录。";
    container.append(hint);
  }
  function localDate(x) {
    if(!x.published_at || x.grant_date_status==="unknown" || !Number.isFinite(Date.parse(x.published_at)))return "日期待核";
    return day(x.published_at)+(x.site_id==="grant_xssc" && x.grant_topic==="会议动态"?" 开会":" 发布");
  }
  return {name,kind,isMeeting,render,localDate};
})();
