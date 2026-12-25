(()=>{
  "use strict";
  const $=id=>document.getElementById(id);
  const mobile=new URLSearchParams(location.search).get("view")==="mobile";
  const embedded=window.parent!==window;
  const topics=window.StudyTopics, search=window.StudySearch;
  if(!topics||!search){
    $("loadWarning").hidden=false;
    $("reloadPage").onclick=()=>location.reload();
    return;
  }
  const snapshot=$("previewData")?JSON.parse($("previewData").textContent):null;
  const title={topics:"科研专题库",daily:"AI 科研日报",search:"全站搜索"};
  const deck={topics:"从手上的问题出发，选几份资料，带一个练习去组会。",daily:"每天挑几条研究线索，看看哪些值得回到原文。",search:"一起查找导读、文章、课程讲次、技能和当期论文。"};
  const field=$("siteQuery");
  let current,selected="",limit=24,sourceIndex,expanded=false,version=0,loadedAt=Date.now();
  const reads=new Map();
  const journalPath="../journals/articles.json";
  const schedule=snapshot?null:window.RadarRelated?.watchJournals?.(refreshJournals);
  let journalUntil=Infinity;
  function forgetJournals(){
    schedule?.();
    journalUntil=Infinity;
    reads.delete(journalPath);
    sourceIndex=edition=null;
    version++;
  }
  function refreshJournals(){
    forgetJournals();
    if(current==="search"&&field.value.trim())results();
    if(current==="daily"){
      $("journals-0")?.closest(".news-section")?.remove();
      dailyPage("",true);
    }
    if(current==="topics"&&location.hash==="#topics/journals"){
      const list=$("path").querySelector(".routes");
      for(const link of list.querySelectorAll('a[href^="#daily/journals-"]'))link.parentNode.remove();
      topicPicks(list);
    }
  }
  if(embedded)document.body.classList.add("embedded");
  function el(parent,tag,text="",css=""){
    const n=document.createElement(tag);
    if(css)n.className=css;
    if(text)n.textContent=text;
    parent.append(n);
    return n;
  }
  function button(parent,text,handler,css){
    const b=el(parent,"button",text,css);
    b.type="button";b.onclick=handler;
    return b;
  }
  function readerURL(path){
    if(!path.startsWith("../"))return path;
    if(snapshot&&path.startsWith("../free-skills/"))return "courses.html"+(path.includes("#")?"#"+path.split("#")[1]:"");
    if(mobile){
      path=path.replace(/^\.\.\/index\.html/,"../app/index.html");
      if(/^\.{2}\/(free-skills|journals|awards|teaching|careers)\//.test(path)&&!path.includes("view=mobile")){
        const [p,hash]=path.split("#");
        path=p+(p.includes("?")?"&":"?")+"view=mobile"+(hash?"#"+hash:"");
      }
    }
    return snapshot?"https://ai.manslow.com/"+path.slice(3):path;
  }
  function link(parent,text,path,css){
    if(!search.destinations(path))return el(parent,"span",text,css);
    const a=el(parent,"a",text,css);
    a.href=readerURL(path);
    // The DOM resolves fragments to absolute HTTPS URLs on the live site.
    if(/^https:\/\//i.test(path)){
      a.target="_blank";a.rel="noopener noreferrer";
    }else if(embedded&&(!path.startsWith("#")||css==="match"))a.target="_top";
    return a;
  }
  for(const a of document.querySelectorAll("[data-reader]"))a.href=readerURL(a.getAttribute("href"));
  function read(path){
    if(!/^\.\.\/(?:data|journals|free-skills|teaching|careers|awards)\/[\w.-]+\.(?:json|html)$/.test(path))return Promise.reject(Error("非本站资料"));
    if(snapshot)return Object.hasOwn(snapshot.files,path)?Promise.resolve(snapshot.files[path]):Promise.reject(Error("预览未包含"));
    if(!reads.has(path)){
      const req=fetch(path,{cache:"no-cache",credentials:"omit",signal:AbortSignal.timeout?.(16000)}).then(r=>{
        if(!r.ok)throw Error("读取失败");
        return path.endsWith(".json")?r.json():r.text();
      });
      reads.set(path,req);
      if(path===journalPath&&schedule){
        const track=data=>{
          if(reads.get(path)!==req)return;
          journalUntil=window.RadarRelated.journalDeadline(data);
          schedule(journalUntil);
        };
        req.then(track,()=>track(null));
      }
      req.catch(()=>{if(reads.get(path)===req)reads.delete(path)});
    }
    return reads.get(path);
  }
  function downloadSheet(topic){
    const data=[["专题",topic.title],["练习",topic.example],[],["核对项",...topic.columns],
      ...topic.rows.map(label=>[label,...topic.columns.map(()=>"")]),[],["复核提醒",topic.check]];
    const csv=data.map(row=>row.map(cell=>'"'+cell.replace(/"/g,'""')+'"').join(",")).join("\r\n");
    const blob=new Blob(["\uFEFF",csv],{type:"text/csv;charset=utf-8"});
    const a=document.createElement("a");
    a.href=URL.createObjectURL(blob);a.download=topic.name+"-组会练习.csv";a.click();
    setTimeout(()=>URL.revokeObjectURL(a.href),15000);
  }
  for(const t of topics)link($("topicMenu"),t.name,"#topics/"+t.id);
  const topicWords={literature:["文献检索"],funding:["国自然"],evidence:["实验设计"],writing:["论文写作"],
    review:["审稿回复"],agents:["智能体"],journals:["Nature","Science"],meeting:["组会"]};
  function topicPicks(list){
    const batch=edition??=getEdition();
    batch.then(data=>{
      if(!list.isConnected||edition!==batch)return;
      const picks=document.createDocumentFragment();
      data.journals.forEach((card,i)=>{
        const a=link(el(picks,"li"),"","#daily/journals-"+i,"route");
        el(a,"small",card.source+" · "+card.tag);
        el(a,"strong",card.title);
        el(a,"span",card.action||card.summary);
      });
      list.prepend(picks);
    }).catch(()=>{}); // The verified journal directory is always present below.
  }
  function showPath(id){
    const t=topics.find(t=>t.id===id)||topics[0];
    for(const a of $("topicMenu").children){
      if(a.hash==="#topics/"+t.id)a.setAttribute("aria-current","true");else a.removeAttribute("aria-current");
    }
    const p=$("path");p.replaceChildren();
    const heading=el(p,"div","","question");
    el(heading,"h2",t.title);
    el(heading,"p",t.intro);
    const actions=el(heading,"div","","topic-actions");
    const jump=button(actions,"看组会练习",()=>{$("exercise").open=true;$("exercise").scrollIntoView({block:"start"});$("exercise").querySelector("summary").focus({preventScroll:true})},"exercise-jump");
    jump.setAttribute("aria-controls","exercise");
    for(const word of topicWords[t.id]||[]){
      button(actions,"全站搜「"+word+"」",()=>{field.value=word;lookup();window.scrollTo(0,0);field.focus({preventScroll:true})});
    }
    const list=el(p,"ol","","routes");
    if(t.id==="journals")topicPicks(list);
    for(const [type,name,note,to] of t.links){
      const li=el(list,"li");
      const a=link(li,"",to,"route");
      el(a,"small",type);
      el(a,"strong",name);
      el(a,"span",note);
    }
    const task=el(p,"details","","task");task.id="exercise";task.open=true;
    el(task,"summary","组会练习 · "+t.task);
    el(task,"p",t.example);
    const table=el(task,"table");table.setAttribute("aria-label",t.task);
    const headings=el(el(table,"thead"),"tr");
    for(const col of ["核对项",...t.columns])el(headings,"th",col).scope="col";
    const body=el(table,"tbody");
    for(const row of t.rows){
      const tr=el(body,"tr");el(tr,"th",row).scope="row";
      t.columns.forEach(()=>el(tr,"td"));
    }
    el(task,"p",t.check,"check");
    button(task,"下载空白练习表（CSV）",()=>downloadSheet(t),"solid");
  }
  let edition;
  async function getEdition(){
    const list={news:"../data/latest-24h.json",brief:"../data/daily-brief.json",weekly:"../data/research-ai-weekly.json",journals:journalPath};
    const input={};
    await Promise.all(Object.keys(list).map(async k=>{input[k]=await read(list[k]).catch(()=>null)}));
    if(snapshot)input.now=snapshot.time;
    return window.RadarDaily.build(input);
  }
  const dailyTitle={items:"24 小时科研线索",weekly:"近七天科研实践",journals:"Nature 与 Science 正刊选读"};
  const paths={"引文核查":"literature","文献筛选":"literature","资料溯源":"literature","智能体协作":"agents",
    "科研分工":"agents","项目申请":"funding","写作与审稿":"review","论文数据核查":"evidence","数据与复现":"evidence","原始材料辨读":"evidence"};
  function drawEdition(data,focus,journalsOnly){
    if(!journalsOnly)$("stories").replaceChildren();
    $("notices").replaceChildren();
    $("dateLine").textContent=(data.date?data.date+" · 北京时间采集":"采集时间待核")+(snapshot?" · 本地预览":"");
    $("roundup").textContent=data.summary;
    for(const note of data.notices)el($("notices"),"p",note);
    for(const [key,section] of Object.entries(dailyTitle)){
      if(journalsOnly&&key!=="journals")continue;
      const articles=data[key];
      if(!articles.length)continue;
      const part=el($("stories"),"section","","news-section");
      const head=el(part,"div","","section-head");
      el(head,"h2",section);
      const url={items:"../index.html#hot",weekly:"../index.html#research_ai",journals:"../journals/index.html"}[key];
      link(head,key==="journals"?"查阅两刊目录":"查看全部",url);
      const list=el(part,"div","","reports");
      articles.forEach((item,i)=>{
        const first=key==="items"&&i===0;
        const a=el(list,"article","",first?"first":"");
        a.id=key+"-"+i;
        const meta=el(a,"div","","meta");
        if(first)el(meta,"b","优先读");
        el(meta,"span",[item.source,item.date,item.tag].filter(Boolean).join(" · "));
        link(el(a,"h3"),item.title,item.url);
        el(a,"p",item.summary);
        if(item.action){
          const action=el(a,"p","","action");
          el(action,"strong",key==="journals"?"阅读建议":"可以试试");
          action.append(item.action);
        }
        const details=el(a,"details");
        el(details,"summary","核对依据与原文");
        if(item.original&&item.original!==item.title)el(details,"p",item.original);
        for(const text of [item.basis,item.boundary].filter(Boolean))el(details,"p",text);
        link(details,"打开来源原文 ↗",item.url);
        const t=paths[item.tag]||(key==="journals"?"journals":"");
        if(t)link(details,"相关专题 · "+topics.find(x=>x.id===t).name,"#topics/"+t);
      });
    }
    if(focus&&/^(items|weekly|journals)-\d+$/.test(focus)&&$(focus)){
      const item=$(focus);item.classList.add("found");item.scrollIntoView({block:"center"});
    }
  }
  function reset(){
    forgetJournals();loadedAt=Date.now();reads.clear();expanded=false;selected="";limit=24;
  }
  async function dailyPage(focus,journalsOnly=false){
    const token=version;
    $("refresh").disabled=true;
    try{
      const data=await (edition??=getEdition());
      if(current==="daily"&&version===token)drawEdition(data,focus,journalsOnly);
    }catch{$("roundup").textContent="暂时无法整理日报，请重新读取。"}
    finally{$("refresh").disabled=false}
  }
  $("refresh").hidden=!!snapshot;
  $("refresh").onclick=()=>{reset();dailyPage()};
  async function gather(){
    const [resources,lessons,report]=await Promise.allSettled([
      Promise.resolve().then(()=>window.StudyResources.load({read,mobile})),
      read("../free-skills/index.html").then(search.courses),
      edition??=getEdition()
    ]);
    const failed=[...(resources.value?.failed||[])];
    if(resources.status==="rejected")failed.push("科研栏目");
    if(lessons.status==="rejected")failed.push("课程与技能");
    if(report.status==="rejected"||report.value?.status==="unavailable")failed.push("科研日报");
    const rows=[...search.curated(topics,report.value),...(lessons.value||[]),...(resources.value?.rows||[])];
    const data=search.index(rows);
    if(expanded)data.push(...expanded);
    return {data,failed};
  }
  const exampleWords=["文献检索","国自然","CS193T","Skill Loop","Nature","Science","审稿回复"];
  for(const word of exampleWords)button($("examples"),word,()=>{field.value=word;lookup();field.focus()});
  function showGroups(all){
    const groups=new Map();
    for(const row of all){
      if(!groups.has(row.group))groups.set(row.group,[]);
      groups.get(row.group).push(row);
    }
    if(!groups.has(selected))selected="";
    $("groups").replaceChildren();$("facets").hidden=groups.size===0;
    const tabs=[["",all],...groups];
    for(const [group,list] of tabs){
      const b=button($("groups"),group||"全部结果",()=>{
        selected=group;limit=24;showGroups(all);
        $("resultCount").scrollIntoView({block:"nearest"});
        [...$("groups").children].find(x=>x.getAttribute("aria-pressed")==="true")?.focus({preventScroll:true});
      });
      b.setAttribute("aria-pressed",String(group===selected));
      el(b,"small",String(list.length));
    }
    const mix=selected?groups.get(selected):[...[...groups.values()].map(g=>g[0]),...all.filter(x=>groups.get(x.group)[0]!==x)];
    $("resultCount").textContent=selected?selected+" · "+mix.length+" 条":"找到 "+all.length+" 条"+(all.length?" · "+groups.size+" 类资料":"");
    const matches=$("matches");matches.replaceChildren();
    if(!all.length)el(matches,"p","试试更短的关键词，或改用作者姓名、课程编号、英文原题中的词。");
    function addBatch(from){
      for(const row of mix.slice(from,limit)){
        const a=link(matches,"",row.url,"match");
        const info=el(a,"div","","meta");el(info,"b",row.group);
        if(row.source&&row.source!==row.group)el(info,"span",row.source);
        el(a,"strong",row.title);
        if(row.summary&&row.summary!==row.title)el(a,"p",row.summary.slice(0,160)+(row.summary.length>160?"…":""));
      }
      if(limit<mix.length){
        const next=button(matches,"再看 "+Math.min(24,mix.length-limit)+" 条",()=>{
          next.remove();const start=limit;limit+=24;addBatch(start);matches.children[start].focus({preventScroll:true});
        },"more");
      }
    }
    addBatch(0);
  }
  let serial=0,timer;
  async function results(){
    if(Date.now()>=journalUntil)forgetJournals();
    const q=field.value.trim(),ticket=++serial;
    $("clearSearch").hidden=!field.value;
    $("moreSources").hidden=true;
    $("partial").replaceChildren();$("matches").replaceChildren();
    $("facets").hidden=true;
    $("resultCount").textContent=q?"正在查找相关资料…":"输入关键词，或试试上面的例子";
    if(!q){
      el($("matches"),"p","支持中英文标题、专题、讲师、讲次、栏目导读和已收录的摘要。可用空格组合多个关键词。只搜索本站公开资料。");
      return;
    }
    try{
      const {data,failed}=await (sourceIndex??=gather());
      if(ticket!==serial||current!=="search")return;
      if(failed.length){
        el($("partial"),"span","以下栏目未完整载入："+[...new Set(failed)].join("、")+"。");
        if(!snapshot)button($("partial"),"重试",()=>{reset();results()});
      }
      $("moreSources").hidden=!!expanded||!!snapshot&&!snapshot.files["../data/latest-24h-all.json"];
      showGroups(search.lookup(data,q));
    }catch{
      if(ticket!==serial)return;
      $("resultCount").textContent="资料暂时无法读取。";
      button($("partial"),"重新读取",()=>{reset();results()});
    }
  }
  $("moreSources").onclick=async()=>{
    const btn=$("moreSources"),token=version;
    btn.disabled=true;btn.textContent="正在扩展…";
    try{
      const [idx,all]=await Promise.all([sourceIndex,window.StudyResources.loadAllNews({read})]);
      if(token!==version)return;
      if(!all.rows.length||all.failed.length)throw Error();
      const urls=new Set(idx.data.map(x=>x.item.url));
      expanded=search.index(all.rows.filter(r=>!urls.has(r.url)));
      idx.data.push(...expanded);
      if(current==="search")results();
    }catch{el($("partial"),"span","暂时无法加载全部资讯，已保留当前结果。")}
    finally{btn.disabled=false;btn.textContent="扩展到全部资讯"}
  };
  function view(){
    const [section,id]=location.hash.slice(1).split("/");
    if(section==="content")return;
    current=Object.hasOwn(title,section)?section:"topics";
    if(!snapshot&&Date.now()-loadedAt>600000)reset();
    else if(Date.now()>=journalUntil)forgetJournals();
    document.title=$("headline").textContent=title[current];
    document.title+=" · AI+科研雷达";
    $("deck").textContent=deck[current];
    for(const k of Object.keys(title))$("view-"+k).hidden=k!==current;
    for(const a of document.querySelectorAll(".tabs a")){
      if(a.hash==="#"+current)a.setAttribute("aria-current","page");else a.removeAttribute("aria-current");
    }
    if(current==="topics")showPath(id);
    if(current==="daily")dailyPage(id);
    if(current==="search")results();
    else{field.value="";$("clearSearch").hidden=true;serial++}
  }
  function lookup(){
    selected="";limit=24;
    if(current!=="search"){
      history.pushState(null,"","#search");
      view();
    }else results();
  }
  field.oninput=()=>{clearTimeout(timer);serial++;timer=setTimeout(lookup,130)};
  field.onkeydown=e=>{if(e.key==="Enter"&&!e.isComposing){clearTimeout(timer);lookup()}};
  $("find").onclick=()=>{lookup();field.focus()};
  $("clearSearch").onclick=()=>{field.value="";lookup();field.focus()};
  addEventListener("hashchange",()=>{clearTimeout(timer);window.scrollTo(0,0);view()});
  addEventListener("pageshow",e=>{if(e.persisted)view()});
  view();
})();
