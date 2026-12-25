/* Search the same public records the research sections actually display.
   Queries and campus choices stay in this document, including after Back. */
((root)=>{
  "use strict";
  const labels={journals:"正刊选读",craft:"科研基本功",slow_professor:"慢老师文章",projects:"项目申报",grant_policy:"选题与政策",
    research_ai:"科研用 AI",grant_books:"高校教师书架"};
  const parts={craft:["craft"],slow_professor:["essays"],projects:["grants"],grant_policy:["grants"],
    research_ai:["practice","archive"],grant_books:["shelf","books"]};
  const titles=x=>x.question||x.title_zh||x.title||x.short;
  const includes=(list,q)=>list.join(" ").toLowerCase().includes(q.toLowerCase());
  const reviewWindow=36*60*60*1000, journalTTL=10*60*1000;
  const issueDirectories={
    Nature:({volume,issue})=>"https://www.nature.com/nature/volumes/"+volume+"/issues/"+issue,
    Science:({volume,issue})=>"https://www.science.org/toc/science/"+volume+"/"+issue
  };
  function calendarDate(value){
    return typeof value==="string" && /^\d{4}-\d{2}-\d{2}$/.test(value) &&
      Number.isFinite(Date.parse(value)) && new Date(value).toISOString().slice(0,10)===value;
  }
  function checkedTime(value){
    if(typeof value!=="string" || !calendarDate(value.slice(0,10)) ||
       !/^.{10}T(?:[01]\d|2[0-3]):[0-5]\d(?::[0-5]\d(?:\.\d+)?)?(?:Z|[+-](?:0\d|1[0-4]):[0-5]\d)$/.test(value))return NaN;
    return Date.parse(value);
  }
  // A print issue can contain much earlier online publications. Its directory,
  // not the article's first publication date, determines membership.
  function currentIssues(data,now=Date.now()){
    const issues={},accepted=new Set();
    if(!Number.isFinite(now)||!Array.isArray(data?.items))return {issues,items:[]};
    for(const [name,directory] of Object.entries(issueDirectories)){
      const issue=data.issues?.[name];
      if(!issue || ![issue.volume,issue.issue].every(n=>typeof n==="string"&&/^[1-9]\d*$/.test(n)) ||
         issue.url!==directory(issue) || !calendarDate(issue.date) ||
         !Number.isSafeInteger(issue.count) || issue.count<1)continue;
      const age=now-checkedTime(issue.checked_at);
      if(!Number.isFinite(age)||age>reviewWindow||age< -10*60*1000)continue;
      const rows=data.items.filter(x=>x?.journal===name&&x.volume===issue.volume&&x.issue===issue.issue);
      if(rows.length!==issue.count || !rows.every(x=>calendarDate(x.published_date)))continue;
      issues[name]=issue;
      for(const row of rows)accepted.add(row);
    }
    return {issues,items:data.items.filter(x=>accepted.has(x))};
  }
  // A search can stay open across both a new issue and a single journal's expiry.
  function journalDeadline(data,now=Date.now()){
    const valid=Object.values(currentIssues(data,now).issues);
    return Math.min(now+journalTTL,...valid.map(x=>checkedTime(x.checked_at)+reviewWindow+1));
  }
  function watchJournals(refresh){
    let due=Infinity,timer;
    function schedule(at=Infinity){
      clearTimeout(timer);
      due=at;
      if(Number.isFinite(due))timer=setTimeout(check,Math.max(0,due-Date.now()));
    }
    function check(){
      if(document.hidden||!Number.isFinite(due))return;
      if(Date.now()<due){schedule(due);return}
      schedule();
      refresh();
    }
    document.addEventListener?.("visibilitychange",check);
    root.addEventListener?.("pageshow",check);
    return schedule;
  }
  // A title match wins over a passing mention. Show different sections before more facets.
  function ranked(rows,q){
    const seen=new Set(),first=[],remaining=[];
    const ordered=[...rows].sort((a,b)=>Number(includes([b.title],q))-Number(includes([a.title],q)));
    for(const row of ordered){
      (seen.has(row.section)?remaining:first).push(row);
      seen.add(row.section);
    }
    return [...first,...remaining];
  }
  function groups(section,data,q,now=Date.now()){
    const result=[];
    const add=(rows,facet="",sub="",units="篇")=>{
      if(!rows?.length)return;
      result.push({section,facet,label:labels[section]+(sub?" · "+sub:""),units,
        count:rows.length,title:titles(rows.find(x=>includes([titles(x)],q))||rows[0])});
    };
    if(section==="journals"){
      const {items,issues}=currentIssues(data.journals,now);
      const rows=items.filter(x=>includes([x.title,x.title_zh,x.summary,x.journal,x.type,x.author,x.doi,x.reader_note,
        x.field,x.topic,x.pages,x.volume,x.issue,x.article_type,x.published_date,issues[x.journal].date],q));
      // The destination reproduces the public results without transmitting the search term.
      add(rows,rows.map(x=>x.id).join(","));
    }else if(section==="craft"){
      const all=root.RadarCraft.search(data.craft,q);
      add(all.filter(a=>!a.recent),"","导读");
      add(all.filter(a=>a.recent),"latest","近期新文");
    }else if(section==="slow_professor"){
      add(data.essays.items.filter(x=>includes([x.title,x.title_zh,x.source,x.site_name,x.article_theme,x.summary,x.article_type],q)));
    }else if(section==="projects"){
      const api=root.RadarFunding;
      const rows=data.grants.calls.items.filter(x=>api.parent(x.branch)&&api.approved(x.url)&&/^[a-z0-9-]{1,48}$/.test(x.id));
      add(api.searchRows(rows,q),"","全部学科","份");
    }else if(section==="grant_policy"){
      const seen=new Set();
      add(root.RadarFunding.policyItems(data.grants).filter(x=>{
        if(!includes([x.title,x.title_zh,x.title_en,x.site_name,x.source,root.RadarMeetings?.kind(x)==="grant_xssc"?"香山会议":""],q))return false;
        if(x.url&&seen.has(x.url))return false;
        if(x.url)seen.add(x.url);
        return true;
      }),"","","条");
    }else if(section==="research_ai"){
      const lists=root.RadarPractice.groups(data.practice,data.archive,q);
      for(const [key,label] of root.RadarPractice.sections)add(lists[key],key==="weekly"?"":key,label);
    }else if(section==="grant_books"){
      const books=root.TeacherShelf.groups(data.shelf,data.books,q);
      for(const [key,label] of root.TeacherShelf.tabs)add(books[key],key==="douban"?"all":key,label,"本");
    }
    return result;
  }
  const el=(tag,cls,value)=>{
    const node=document.createElement(tag);
    node.className=cls;
    if(value)node.textContent=value;
    return node;
  };
  function button(cls,text,action){
    const b=el("button",cls,text);b.type="button";b.onclick=action;return b;
  }
  function create({load,open,clear,journals}){
    const box=document.getElementById("relatedSearch");
    if(!box||!document.getElementById("projectHub"))return null;
    const standard=box.parentNode, next=box.nextSibling, projects=document.getElementById("projectHub");
    let serial=0,timer,previous="",folded=false,journalData,journalUntil=0,refreshJournals;
    const schedule=journals&&watchJournals(()=>refreshJournals?.());
    function loadJournals(retry){
      const now=Date.now();
      if(!retry&&journalData&&now<journalUntil)return journalData;
      journalUntil=now+journalTTL;
      const request=Promise.resolve().then(journals.load).then(data=>{
        if(journalData===request)journalUntil=journalDeadline(data,now);
        return data;
      }).catch(error=>{
        if(journalData===request){journalData=null;journalUntil=0}
        throw error;
      });
      journalData=request;
      return request;
    }
    const remembered=new Map();
    function remember(key,q){
      if(q)remembered.set(key,q);else remembered.delete(key);
      if(remembered.size>50)remembered.delete(remembered.keys().next().value);
    }
    function stop(){
      schedule?.();refreshJournals=null;
      clearTimeout(timer);serial++;previous="";box.hidden=true;box.replaceChildren();
    }
    function run(active,text,compact=false,retry=false){
      const q=text.trim();
      if(!q||active==="saved"){stop();return}
      const key=JSON.stringify([active,q]);
      if(previous===key&&!retry&&(!journals||!journalData||Date.now()<journalUntil))return;
      stop();
      const ticket=serial;
      previous=key;folded=compact;
      if(active==="projects"){box.slot="other-results";projects.append(box)}
      else{box.removeAttribute("slot");standard.insertBefore(box,next)}
      const sections=Object.keys(parts).filter(s=>s!==active);
      if(journals)sections.push("journals");
      const hits=new Map(),failed=new Set(),waiting=new Set(sections);
      let cached=false,expanded=false;
      function show(){
        if(ticket!==serial)return;
        const rows=ranked(sections.flatMap(s=>hits.get(s)||[]),q);
        const tools=el("div","related-head");
        const intro=el("span","related-meta",labels[active]?"当前栏目 · "+labels[active]:"当前栏目");
        const count=new Set(rows.map(r=>r.section)).size;
        const heading=count?"另有 "+count+" 个栏目找到相关内容":
          waiting.size?"正在查找其他栏目":failed.size?"已读取的其他栏目暂无匹配":"另查了 "+sections.length+" 个栏目，暂无匹配";
        const title=el("strong","related-summary",heading);
        title.setAttribute("role","status");
        tools.append(intro,title);
        if(rows.length){
          const toggle=button("related-toggle",folded?"展开":"收起",()=>{
            folded=!folded;show();box.querySelector(".related-toggle")?.focus({preventScroll:true});
          });
          toggle.setAttribute("aria-expanded",String(!folded));tools.append(toggle);
        }
        if(active!=="projects")tools.append(button("related-clear","清除搜索",clear));
        const body=el("div","related-links");
        if(!folded){
          for(const row of rows.slice(0,expanded?rows.length:2)){
            const b=button("related-target","",()=>{
              remember(location.hash,q);
              if(row.section==="journals"){
                location.assign(journals.path+"#pick="+encodeURIComponent(row.facet));
                return;
              }
              open(row.section,row.facet,q);
            });
            b.append(el("span","related-name",row.label+" · "+row.count+" "+row.units),
              el("span","related-title",row.title),el("span","related-action",row.count>1?"查看全部":"查看"));
            body.append(b);
          }
          if(rows.length>2)body.append(button("related-more",expanded?"收起更多结果":"再看 "+(rows.length-2)+" 组结果",()=>{
            expanded=!expanded;show();box.querySelector(".related-more")?.focus({preventScroll:true});
          }));
        }
        const status=el("div","related-status");
        if(waiting.size)status.append(el("span","","还在查找"+[...waiting].map(s=>labels[s]).join("、")));
        if(failed.size){
          status.append(el("span","",[...failed].map(s=>labels[s]).join("、")+"部分数据未能读取"));
          status.append(button("related-retry","重新查找",()=>run(active,q,folded,true)));
        }
        if(cached)status.append(el("span","","部分栏目使用上次保存的内容"));
        const focus=box.contains(document.activeElement)&&document.activeElement;
        box.replaceChildren(tools,body,status);
        box.hidden=false;
        if(focus){
          const match=[...box.querySelectorAll("button")].find(b=>b.className===focus.className&&b.textContent===focus.textContent);
          match?.focus({preventScroll:true});
        }
      }
      timer=setTimeout(()=>{
        if(ticket!==serial)return;
        const requests=new Map();
        function requestSection(section){
          const keys=section==="journals"?["journals"]:parts[section];
          const promises=keys.map(k=>{
            if(k==="journals")return loadJournals(retry);
            if(!requests.has(k))requests.set(k,Promise.resolve().then(()=>load(k,retry)));
            return requests.get(k);
          });
          Promise.allSettled(promises).then(results=>{
            if(ticket!==serial)return;
            const data={};
            for(const [i,r] of results.entries()){
              const v=r.value;
              if(!v||v.mainError||v.guideError||v.themeError)failed.add(section);
              if(v?.cached)cached=true;
              data[keys[i]]=v;
            }
            try{hits.set(section,groups(section,data,q))}catch{failed.add(section)}
            if(section==="journals")schedule(journalUntil||Date.now()+journalTTL);
            waiting.delete(section);
            show();
          });
        }
        for(const section of sections)requestSection(section);
        if(journals)refreshJournals=()=>{
          if(ticket!==serial)return;
          hits.delete("journals");failed.delete("journals");waiting.add("journals");
          show();
          requestSection("journals");
        };
        show();
      },230);
    }
    return {run,stop,remember,recall:key=>remembered.get(key)||""};
  }
  const api={currentIssues,journalDeadline,watchJournals,groups,ranked,create};
  if(typeof module!=="undefined"&&module.exports)module.exports=api;
  else root.RadarRelated=api;
})(globalThis);
