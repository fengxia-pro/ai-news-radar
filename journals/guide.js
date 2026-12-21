(() => {
  "use strict";
  const $ = selector => document.querySelector(selector);
  const mobile = new URLSearchParams(location.search).get("view")==="mobile";
  const home = mobile ? "../app/" : "../";
  const list = $("#list"), query = $("#query"), reset = $("#reset"), notice = $("#notice");
  const groups = Array.from(document.querySelectorAll(".filters"));
  const types = ["论文","新闻","社论","评论"], sources = ["Nature","Science"];
  const articles = new Map();
  let selection = [];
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
    if(!x || ![x.title,x.title_zh,x.id,x.doi,x.basis,x.author,x.summary,x.reader_note,x.article_type]
      .every(v=>typeof v==="string" && v.trim()))return false;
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
    const card=element("article");
    card.dataset.j=x.journal;
    card.dataset.type=x.type;
    card.id="paper-"+x.id;
    const meta=element("div","","byline"), time=element("time",dateLabel(x.published_date));
    time.dateTime=x.published_date;
    meta.append(element("b",x.journal),element("span",x.type),time);
    const heading=element("h2"), split=x.title_zh.indexOf("，")+1;
    if(split>0 && x.title_zh.length-split<=14){
      heading.append(x.title_zh.slice(0,split),element("span",x.title_zh.slice(split)));
    }else heading.textContent=x.title_zh;
    const reader=element("aside");
    reader.append(element("b","适合谁读"),x.reader_note);
    const bottom=element("div","","bottom"), details=element("details");
    const cite=element("cite",x.title);
    cite.lang="en";
    details.append(element("summary","原题与导读依据"),cite,x.author+" · "+x.article_type,
      element("br"),"DOI "+x.doi,element("p",x.basis));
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
    card.append(meta,heading,element("p",x.summary,"brief"),reader,bottom);
    return card;
  }

  function filter() {
    const [type,journal]=groups.map(g=>g.querySelector('[aria-pressed="true"]').dataset.kind);
    const q=query.value.trim().toLowerCase();
    let count=0;
    for(const {card,entry:x,text} of articles.values()){
      const hit=(!selection.length||selection.includes(x.id)) && (!type||type===x.type)
        && (!journal||journal===x.journal) && text.includes(q);
      card.hidden=!hit;
      if(!hit)card.querySelector("details").open=false;
      if(hit)count++;
    }
    list.classList.toggle("single",count===1);
    $("#count").textContent=count?"共 "+count+" 篇":"没有符合条件的文章";
    reset.hidden=!(selection.length || type || journal || q);
    $("#stamp").textContent=selection.length?"站内搜索结果":"按发表日期排列";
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
  query.addEventListener("input",filter);
  reset.addEventListener("click",()=>{
    selection=[];
    query.value="";
    for(const group of groups)choose(group,group.querySelector("button"));
    history.replaceState(null,"",location.pathname+location.search);
    filter();
    query.focus({preventScroll:true});
  });
  function initialSelection(){
    const picks=new URLSearchParams(location.hash.slice(1)).get("pick");
    selection=picks?picks.split(",").filter(x=>articles.has(x)):[];
    filter();
  }
  window.addEventListener("hashchange",initialSelection);
  $("footer a").addEventListener("click",event=>{
    event.preventDefault();
    window.scrollTo(0,0);
    $(".back").focus({preventScroll:true});
  });
  async function load() {
    try{
      const response=await fetch("./articles.json?v=journals-20261221a",{cache:"no-cache",signal:AbortSignal.timeout?.(14000)});
      if(!response.ok)throw Error("Unavailable");
      const data=await response.json();
      const seen=new Set();
      if(!Array.isArray(data.items)||!data.items.length)throw Error("Missing articles");
      for(const entry of data.items.sort((a,b)=>b.published_date.localeCompare(a.published_date))){
        if(!valid(entry)||seen.has(entry.doi)||articles.has(entry.id))throw Error("Invalid article");
        seen.add(entry.doi);
        const text=[entry.title,entry.title_zh,entry.journal,entry.doi,entry.type,entry.author,entry.reader_note,
          entry.summary,entry.article_type,entry.published_date].join(" ").toLowerCase();
        articles.set(entry.id,{entry,text,card:cardFor(entry)});
      }
      list.replaceChildren(...Array.from(articles.values(),x=>x.card));
      initialSelection();
      refreshSaved();
    }catch{
      notice.textContent="正刊选读暂时无法加载，请检查网络后刷新。";
      const retry=element("button","刷新");
      retry.onclick=()=>location.reload();
      notice.append(retry);
    }finally{
      list.setAttribute("aria-busy","false");
    }
  }
  $("#stamp").textContent="正在读取选文…";
  load();
})();
