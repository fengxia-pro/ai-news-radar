(() => {
  "use strict";
  const $ = selector => document.querySelector(selector);
  const mobile = new URLSearchParams(location.search).get("view")==="mobile";
  const home = mobile ? "../app/" : "../";
  const list = $("#list"), query = $("#query"), reset = $("#reset"), notice = $("#notice");
  const groups = Array.from(document.querySelectorAll(".filters"));
  const field=$("#field"), mode=$("#mode");
  const types = ["论文","新闻","社论","评论","其他","更正"], sources = ["Nature","Science"];
  const articles = new Map();
  let selection = [], snapshot, lastLoad=0, loading=false;
  const special={"Author Correction":"作者更正","Publisher Correction":"出版更正","Retraction":"撤稿",
    "Editorial Expression of Concern":"编辑关注","Editor’s Note":"编辑说明","Erratum":"勘误",
    "Correspondence":"来信","Letter":"来信","Book Review":"书评","Career Feature":"职业",
    "Research Highlight":"研究亮点","News Feature":"新闻特写","Review":"综述","Working Life":"科研随笔"};
  const currentLinks={Nature:"https://www.nature.com/nature/volumes",Science:"https://www.science.org/toc/science/current"};
  $(".back").href=home+"#projects";

  function element(tag, text, className) {
    const node=document.createElement(tag);
    if(text) node.textContent=text;
    if(className) node.className=className;
    return node;
  }
  function dateLabel(date) {
    const [y,m,d]=date.split("-").map(Number);
    return y+" 年 "+m+" 月 "+d+" 日";
  }
  function valid(x) {
    if(!x || ![x.title,x.title_zh,x.id,x.doi,x.basis,x.author,x.field,x.article_type]
      .every(v=>typeof v==="string" && v.trim()))return false;
    if([x.summary,x.reader_note].some(v=>v!=null&&typeof v!=="string") ||
       Boolean(x.summary?.trim())!==Boolean(x.reader_note?.trim()))return false;
    if(!types.includes(x.type) || !sources.includes(x.journal) || !/^[a-z0-9.-]+$/.test(x.id))return false;
    if(!/^\d{4}-\d\d-\d\d$/.test(x.published_date) || !Number.isFinite(Date.parse(x.published_date))
      || new Date(x.published_date).toISOString().slice(0,10)!==x.published_date)return false;
    return x.journal==="Nature"
      ? /^10\.1038\/[a-z0-9.-]+$/i.test(x.doi) && x.url==="https://www.nature.com/articles/"+x.doi.split("/")[1]
      : /^10\.1126\/science\.[a-z0-9]+$/i.test(x.doi) && x.url==="https://www.science.org/doi/"+x.doi;
  }

  // Use the reader's existing identifiers and backup format. Never replace unreadable storage.
  function savedRows() {
    const rows=JSON.parse(localStorage.getItem("radarSaved") ?? "[]");
    if(!Array.isArray(rows))throw Error("Invalid bookmarks");
    return rows;
  }
  function same(a,x) {
    return a && (a.id===x.id || a.url===x.url || a.doi===x.doi);
  }
  function reflect(button, on, item) {
    button.textContent=on?"已收藏":"收藏";
    button.setAttribute("aria-pressed",String(on));
    button.setAttribute("aria-label",(on?"取消收藏":"收藏")+"《"+item.title_zh+"》");
  }
  function refreshSaved() {
    try{
      const rows=savedRows();
      for(const {card,entry} of articles.values()){
        reflect(card.querySelector(".save"),rows.some(row=>same(row,entry)),entry);
      }
    } catch {
      notice.textContent="暂时无法读取本机收藏。仍可阅读文章，原有收藏保持不变。";
    }
  }
  function save(x,button) {
    try{
      const current=savedRows(), existing=current.some(a=>same(a,x));
      if(existing===(button.getAttribute("aria-pressed")==="true")){
        const record=RadarSaved.portable({...x,title_en:x.title,site_id:"journals",site_name:x.journal,
          article_type:x.type,reader:x.craft?x.reader_note:""});
        if(!record)throw Error("Invalid item");
        const next=existing?current.filter(row=>!same(row,x)):[record,...current];
        localStorage.setItem("radarSaved",JSON.stringify(next));
      }
      notice.textContent="";
      refreshSaved();
    } catch {
      notice.textContent="本机无法保存这次更改，请检查浏览器存储权限或可用空间。原有收藏保持不变。";
      notice.scrollIntoView({block:"nearest"});
    }
  }
  window.addEventListener("storage",event=>{
    if(event.key==="radarSaved"||event.key===null)refreshSaved();
  });
  window.addEventListener("pageshow",refreshSaved);

  function cardFor(x) {
    const card=element("article","","card");
    card.dataset.j=x.journal;
    card.dataset.type=x.type;
    card.id="paper-"+x.id;
    const meta=element("div","","byline"), time=element("time",dateLabel(x.published_date));
    time.dateTime=x.published_date;
    meta.append(element("b",x.journal),element("span",special[x.article_type]||x.type),
      element("small",(x.topic||x.field)+" · 第 "+x.issue+" 期"));
    const heading=element("h2"), split=x.title_zh.indexOf("，")+1;
    if(split>0 && x.title_zh.length-split<=14){
      heading.append(x.title_zh.slice(0,split),element("span",x.title_zh.slice(split)));
    }else heading.textContent=x.title_zh;
    const reader=element("aside");
    if(x.reader_note)reader.append(element("b","适合谁读"),x.reader_note);
    const bottom=element("div","","bottom"), details=element("details");
    const cite=element("cite",x.title);
    cite.lang="en";
    details.append(element("summary",x.summary?"原题与导读依据":"原题与出处"),cite,x.author+" · "+x.article_type,
      element("br"),"第 "+x.volume+" 卷第 "+x.issue+" 期"+(x.pages?" · "+x.pages:"")+" · "+x.field,
      element("br"),"发表日期 ",time,element("br"),"DOI "+x.doi,element("p",x.basis));
    if(x.craft || x.reports){
      const more=element("a",x.craft?"在科研基本功里看案例":"在调查与报告中对照阅读");
      more.href=home+(x.craft?"#craft/"+encodeURIComponent(x.craft):"#research_ai/reports");
      details.append(more);
    }
    const button=element("button","收藏","save");
    button.type="button";
    reflect(button,false,x);
    button.addEventListener("click",()=>save(x,button));
    const link=element("a","读 "+x.journal+" 原文","read");
    link.href=x.url;
    link.target="_blank";
    link.rel="noopener noreferrer";
    link.setAttribute("aria-label","读 "+x.journal+" 原文《"+x.title+"》");
    bottom.append(details,button,link);
    card.append(meta,heading);
    if(x.summary)card.append(element("p",x.summary,"brief"),reader);
    else card.append(element("p","仅题录 · 已核对原题和出处，暂未核实正文。","limited"));
    card.append(bottom);
    return card;
  }

  function filter() {
    const [type,journal]=groups.map(g=>g.querySelector('[aria-pressed="true"]').dataset.kind);
    const q=query.value.trim().toLowerCase();
    let count=0, selected=0;
    for(const {card,entry:x,text} of articles.values()){
      const picked=!selection.length||selection.includes(x.id);
      if(picked)selected++;
      const hit=picked && (!type||type===x.type) && (!field.value||field.value===x.field)
        && (!journal||journal===x.journal) && text.includes(q);
      card.hidden=!hit;
      if(!hit)card.querySelector("details").open=false;
      if(hit)count++;
    }
    list.classList.toggle("single",count===1);
    $("#count").textContent=count?"共 "+count+" 篇":"没有符合条件的文章";
    reset.hidden=!(selection.length || type || journal || q || field.value);
    $("#stamp").textContent=selection.length?(selected?"站内搜索结果":"原条目已不在本期"):"";
  }
  function choose(group,button) {
    for(const other of group.querySelectorAll("button")){
      other.setAttribute("aria-pressed",String(other===button));
    }
  }
  for(const group of groups){
    group.addEventListener("click",e=>{
      const button=e.target.closest("button");
      if(button){choose(group,button);filter();}
    });
  }
  field.addEventListener("change",filter);
  mode.addEventListener("click",()=>{
    const compact=list.classList.toggle("compact");
    mode.setAttribute("aria-pressed",String(compact));
    mode.textContent=compact?"显示导读":"精简浏览";
  });
  query.addEventListener("input",filter);
  reset.addEventListener("click",()=>{
    selection=[];
    query.value=field.value="";
    for(const group of groups)choose(group,group.querySelector("button"));
    history.replaceState(null,"",location.pathname+location.search);
    filter();
    query.focus({preventScroll:true});
  });
  function initialSelection(){
    const picks=new URLSearchParams(location.hash.slice(1)).get("pick");
    selection=picks?picks.split(","):[];
    filter();
  }
  window.addEventListener("hashchange",initialSelection);
  $("footer a").addEventListener("click",event=>{
    event.preventDefault();
    window.scrollTo(0,0);
    $(".back").focus({preventScroll:true});
  });
  function usable(data){
    const {issues,items}=RadarRelated.currentIssues(data);
    for(const journal of Object.keys(issues)){
      const rows=items.filter(x=>x.journal===journal);
      if(!rows.every(valid)||["doi","id"].some(key=>new Set(rows.map(x=>x[key])).size!==rows.length)){
        delete issues[journal];
      }
    }
    return {issues,items:items.filter(x=>issues[x.journal])};
  }
  function render(data) {
    const {issues,items}=usable(data);
    const next=new Map();
    for(const entry of items){
      const text=[entry.title,entry.title_zh,entry.journal,entry.doi,entry.type,entry.author,entry.reader_note,
        entry.summary,entry.article_type,entry.published_date,entry.field,entry.topic,entry.volume,entry.issue,entry.pages,
        issues[entry.journal].date,special[entry.article_type]].join(" ").toLowerCase();
      next.set(entry.id,{entry,text,card:cardFor(entry)});
    }
    $("#issues").replaceChildren();
    $("#coverage").replaceChildren();
    for(const journal of sources){
      const issue=issues[journal], a=element("a","","issue-link");
      a.href=issue?.url||currentLinks[journal];
      a.target="_blank";
      a.rel="noopener noreferrer";
      a.append(element("b",journal),element("span",issue?"第 "+issue.volume+" 卷 · 第 "+issue.issue+" 期":"本期目录待核"));
      if(issue){
        a.append(element("span",dateLabel(issue.date),"when"),element("strong",issue.count+" 篇 ↗"));
        const checked=new Date(issue.checked_at).toLocaleDateString("zh-CN",{timeZone:"Asia/Shanghai"});
        $("#coverage").append(element("p",journal+" · "+checked+" 核对。"+issue.coverage));
      }else{
        a.append(element("strong","官网 ↗"));
        $("#coverage").append(element("p",journal+" 的最新一期暂未核实，已暂停展示。可前往官网查看。"));
      }
      $("#issues").append(a);
    }
    const prev=field.value;
    field.replaceChildren(new Option("全部学科",""));
    const fields=Array.from(new Set(items.map(x=>x.field))).sort((a,b)=>a.localeCompare(b,"zh-CN"));
    for(const name of fields)field.add(new Option(name,name));
    if(fields.includes(prev))field.value=prev;
    articles.clear();
    for(const [id,record] of next)articles.set(id,record);
    list.replaceChildren(...Array.from(articles.values(),x=>x.card));
    initialSelection();
    refreshSaved();
  }
  function expire(){
    if(!snapshot)return;
    if(usable(snapshot).items.length!==articles.size)render(snapshot);
  }
  async function load(){
    if(loading)return;
    loading=true;
    try{
      const response=await fetch("./articles.json?v=journals-20261221b",{cache:"no-cache",signal:AbortSignal.timeout?.(14000)});
      if(!response.ok)throw Error("Unavailable");
      const data=await response.json();
      if(!Array.isArray(data.items)||!data.issues)throw Error("Missing issues");
      if(JSON.stringify(data)!==JSON.stringify(snapshot)||notice.textContent){
        notice.replaceChildren();
        render(data);
        snapshot=data;
      }
      lastLoad=Date.now();
    }catch{
      expire();
      if(!snapshot)render({});
      notice.textContent="本期目录暂时无法更新，请检查网络后刷新。";
      const retry=element("button","重新读取");
      retry.onclick=load;
      notice.append(retry);
    }finally{
      loading=false;
      list.setAttribute("aria-busy","false");
    }
  }
  function revisit(){
    if(document.hidden)return;
    expire();
    if(Date.now()-lastLoad>=10*60*1000)load();
  }
  document.addEventListener("visibilitychange",revisit);
  window.addEventListener("pageshow",event=>{if(event.persisted)revisit()});
  setInterval(revisit,60000);
  $("#stamp").textContent="正在读取本期目录…";
  load();
})();
