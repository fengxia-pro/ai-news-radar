// "科研基本功" is distinct from the seven-day AI practice feed. Works on desktop and the installed reader.
window.RadarCraft = (() => {
  const categories = [
    ["all","全部"],["reviewing","投稿与审稿"],["figures","图表与数据"],["design","实验设计"],["mentoring","组会与指导"]
  ];
  function el(tag,cls,txt) {
    const node = document.createElement(tag);
    if (cls) node.className=cls;
    if (txt) node.textContent=txt;
    return node;
  }
  function inside(hash,label,cls="craft-link") {
    const a=el("a",cls,label);
    a.href="#"+hash;
    return a;
  }
  function origin(item,label="期刊原文 ↗",cls="craft-source") {
    const a=el("a",cls,label);
    try {
      const link=new URL(item.url);
      if(link.protocol==="https:" && !link.username && !link.password &&
          ["www.nature.com","www.science.org","doi.org"].includes(link.host)) {
        a.href=link.href; a.target="_blank"; a.rel="noopener noreferrer";
        return a;
      }
    } catch {}
    return el("span","craft-warning","原文地址待核");
  }
  function option(label,count,active,key,action) {
    const b=el("button","",label);
    b.type="button";
    b.dataset.craft=key;
    b.setAttribute("aria-pressed",String(active));
    b.append(el("span","",String(count)));
    b.addEventListener("click",action);
    return b;
  }
  function group(cls,label) {
    const bar=el("div",cls);
    bar.setAttribute("role","group"); bar.setAttribute("aria-label",label);
    return bar;
  }
  const day=(zone,d=new Date()) => new Intl.DateTimeFormat("sv-SE",{timeZone:zone}).format(d);
  const beijing=stamp=>Number.isFinite(Date.parse(stamp))?day("Asia/Shanghai",new Date(stamp)):"暂无记录";
  const clean=s=>String(s).normalize("NFKC").toLowerCase().replace(/[\s·（）()，。,.、_]+/g,"");
  function find(a,query) {
    const terms=[a.group,a.role,a.title,a.journal,a.question,a.type,a.summary,a.reader,a.scene,a.exampleLabel,a.application,a.doi,a.date,a.boundary,
      a.sceneTitle,a.exampleTitle,Array.isArray(a.keywords)?a.keywords.join(" "):"",
      a.id==="reply"?"返修 回信 回复信 审稿人 rebuttal 审稿意见 大修 小修 审稿人要求补实验":a.id==="review"?"同行评审 审稿人 referee reviewer":""];
    return query.trim().split(/\s+/).every(word=>clean(terms.join(" ")).includes(clean(word)));
  }
  // Group by calendar dates in Beijing. Date-only arithmetic is independent of the device's UTC offset.
  function selection(series,rows,year,today,requested) {
    if(!Array.isArray(series?.rounds)||!/^\d{4}-\d\d-\d\d$/.test(series.starts_on)) return null;
    const elapsed=Date.parse(today)-Date.parse(series.starts_on);
    if(!Number.isFinite(elapsed)||elapsed<0||new Date(series.starts_on).getUTCDay()!==1) return null;
    const eligible=new Set(rows.filter(a=>!a.recent&&a.basis&&a.summary&&a.date.slice(0,4)<year).map(a=>a.id));
    const groups=series.rounds.filter(r=>r&&/^[a-z]+$/.test(r.id||"")&&r.theme&&r.exercise&&
      Array.isArray(r.ids)&&r.ids.length===2&&new Set(r.ids).size===2&&r.ids.every(id=>eligible.has(id)));
    // Never renumber the rotation when an old snapshot is missing a scheduled guide.
    if(!groups.length||groups.length!==series.rounds.length||new Set(groups.map(r=>r.id)).size!==groups.length) return null;
    const current=Math.floor(elapsed/604800000)%groups.length;
    const pick=groups.findIndex(r=>r.id===requested);
    const index=pick===-1?current:pick;
    return {index,current,groups,entry:groups[index]};
  }
  function spotlight({index,current,groups,entry},choose) {
    const box=el("section","craft-series"), top=el("div","craft-series-head");
    const live=index===current;
    box.setAttribute("aria-label","经典回读选题");
    const issue=el("span","craft-issue",(index+1)+" / "+groups.length);
    if(live&&groups.length>1) issue.append(el("span","craft-cadence"," · 每周一换题"));
    top.append(el("strong","",live?"本周回读":"经典回读"),issue);
    const actions=el("div","craft-cycle");
    const contents=group("craft-topics","按问题选读");
    contents.hidden=true;
    contents.id="craft-topics";
    function button(label,cls,to,parent=actions) {
      const b=el("button",cls,label);
      b.type="button";
      if(to!==null) b.addEventListener("click",()=>choose(to===current?"":groups[to].id));
      parent.append(b);
      return b;
    }
    if(!live) button("回到本周","craft-current",current);
    if(groups.length>1) {
      const menu=button("选题目录","craft-menu",null);
      menu.setAttribute("aria-controls",contents.id);
      menu.setAttribute("aria-expanded","false");
      menu.addEventListener("click",()=>{
        contents.hidden=!contents.hidden;
        menu.setAttribute("aria-expanded",String(!contents.hidden));
      });
      groups.forEach((g,i)=>{
        const item=button((i+1)+". "+g.theme,"craft-topic",i,contents);
        if(i===index) item.setAttribute("aria-current","true");
      });
      button("换一组","craft-next",(index+1)%groups.length);
    }
    top.append(actions);
    const heading=el("h3","",entry.theme);
    heading.setAttribute("aria-live","polite");
    const task=el("p","craft-exercise");
    task.append(el("b","","组会练习"),el("span","",entry.exercise));
    box.append(top,contents,heading,task);
    return box;
  }
  function audit(data,recent) {
    const bar=el("div","craft-stamp"), d=data.discovery||{}, sources=d.sources||[];
    const n=sources.filter(s=>s.ok).length;
    const partial=sources.filter(s=>s.mode==="publisher").length;
    const stale=!(Date.now()-Date.parse(d.attempted_at)<36*3600000);
    const detail=el("details","craft-method");
    detail.append(el("summary","","我们怎么选文章"));
    detail.append(el("p","","每篇导读先讲文章说了什么，再说哪些读者可能用得上。点「导读依据」可看我们读到了原文的哪些部分。展开的例子由本站编写。"));
    if(data.classic_series) detail.append(el("p","","经典回读从往年期刊中按科研问题选文，核读原文后编写导读。北京时间每周一从已有导读中轮换一组，每组两篇。轮换不计入新增。组会练习由本站编写。"));
    if(data.edited_at) detail.append(el("p","","最近编辑导读于 "+beijing(data.edited_at)+"（北京）。下方列出各刊近期题录的检索情况。"));
    detail.append(el("p","","每天查找近 28 天发表的文章，按纽约日期计算。优先看在线发表日期，去掉重复文章和 AI 专题。近期新文只列出处和根据标题整理的问题，尚未逐篇核读。"));
    for(const s of sources) {
      const label=s.ok?(s.mode==="publisher"?"期刊目录，覆盖部分日期":"Crossref 文章目录"):"本次未取到，保留旧记录";
      detail.append(el("p",s.ok?"":"craft-warning",s.journal+" · "+label+" · "+beijing(s.checked_at)));
    }
    const batch=data.classic_series?.latest_batch;
    const known=new Set(data.items.map(a=>a.id));
    const valid=Array.isArray(batch?.ids)&&batch.ids.length&&new Set(batch.ids).size===batch.ids.length&&
      batch.ids.every(id=>known.has(id))&&/^\d{4}-\d\d-\d\d$/.test(batch.date);
    bar.append(el("span","",recent?"Nature、Science 及子刊 · 近 28 天题录":
      valid?batch.date+" 增补 "+batch.ids.length+" 篇经典导读":data.edited_at?"导读编辑于 "+beijing(data.edited_at):"Nature、Science 及子刊选读"));
    if (sources.length) {
      const status=(stale?"上次查新 ":"新文检索 ")+beijing(d.attempted_at)+"（北京） · "+n+"/"+sources.length+" 刊";
      bar.append(el("span",stale||n<sources.length||partial?"craft-warning":"",status+
        (n<sources.length?" · "+(sources.length-n)+" 刊未更新":"")+(partial?" · "+partial+" 刊仅查到目录":"")));
    } else bar.append(el("span","craft-warning","近期检索记录暂不可用"));
    bar.append(detail);
    return bar;
  }
  function guide(a,all,books,paper,foot) {
    // Separate the paper's message from our reading advice and worked example.
    const intro=el("div","craft-intro-grid");
    intro.append(el("p","craft-brief",a.summary));
    if (a.reader) {
      const audience=el("div","craft-reader");
      audience.append(el("strong","","适合谁读"),el("p","",a.reader));
      intro.append(audience);
    }
    paper.append(intro);
    if(a.scene && a.application) {
      const example=el("details","craft-example");
      const trigger=el("summary","","举个例子");
      if(a.exampleLabel) trigger.append(el("span",""," · "+a.exampleLabel));
      const body=el("div","craft-columns");
      for(const [title,copy] of [[a.sceneTitle,a.scene],[a.exampleTitle,a.application]]) {
        const block=el("div");
        block.append(el("b","",title),el("p","",copy)); body.append(block);
      }
      example.append(trigger,el("p","craft-note","下面的例子由本站编写。"),body);
      if(a.boundary) example.append(el("p","craft-limit",a.boundary));
      const pair=all.find(x=>x.id===a.paired && x.id!==a.id);
      if(pair) example.append(inside("craft/"+pair.id,"接着读 · "+pair.question));
      // Show only a verified, reciprocal reading suggestion, never an implicit citation.
      const book=a.bookNote && books.find(x=>x.id==="douban-"+a.book && x.guide?.related===a.id);
      if(book) {
        const extra=el("aside","craft-extra");
        extra.append(el("p","",a.bookNote),inside("grant_books/book-"+a.book,"本站书架 · "+(book.guide.label||book.title)));
        example.append(extra);
      }
      foot.append(example);
    }
    const details=el("details","craft-evidence");
    details.append(el("summary","","导读依据"),el("p","",a.basis),el("p","",a.title+" · "+a.journal+" · "+a.date+" · DOI "+a.doi));
    if(a.correction?.url) details.append(origin(a.correction,a.correction.title+" ↗","craft-link"));
    if(a.id==="reply" && a.paired==="review" && all.some(x=>x.id==="review")) {
      details.append(el("p","","这篇社论引用了同刊 2018 年给审稿人写的 The good referee。"),
        inside("craft/review","读《The good referee》的导读"));
    }
    if(!a.scene && a.application) details.append(el("p","","本站建议　"+a.application),el("p","",a.boundary));
    foot.append(details);
  }
  function card(a,year,all,books,save) {
    const paper=el("article","craft-card"+(a.recent?" craft-recent":""));
    paper.dataset.reading=a.id;
    const top=el("div","craft-meta");
    const time=el("time","",a.recent?a.date:a.date.slice(0,7)+(a.date.startsWith(year)?"":" · 经典回读"));
    time.dateTime=a.date;
    top.append(el("span","craft-role",a.role||a.group),el("span","",[a.journal,a.type].filter(Boolean).join(" · ")),time);
    if(save) top.append(save);
    paper.append(top);
    const heading=el("h3","",a.question||a.title);
    if(!a.question) heading.lang="en";
    paper.append(heading);
    if(a.question) {
      const original=el("p","craft-original",a.title);
      original.lang="en";
      paper.append(original);
    }
    const foot=el("div","craft-foot");
    if(a.recent) {
      foot.append(el("span",a.cached?"craft-warning":"","仅收录题名和出处"+(a.cached?" · 沿用 "+beijing(a.checked_at)+" 的记录":"")+" · "+a.doi));
      const back=all.find(x=>x.id===a.classic_id&&x.basis&&x.date.slice(0,4)<year);
      if(back) foot.append(inside("craft/"+back.id,"本站相关经典 · "+back.question));
    } else {
      guide(a,all,books,paper,foot);
    }
    foot.append(origin(a));
    paper.append(foot);
    return paper;
  }
  function search(data,query,current=day("America/New_York")){
    const prompts=data.reading_prompts||{};
    const recent=(data.discovery?.items||[]).filter(a=>a.date<=current && Date.parse(current)-Date.parse(a.date)<28*86400000)
      .map(a=>{
        const prompt=prompts[a.doi]?.title===a.title?prompts[a.doi]:null;
        return {...a,recent:true,question:prompt?.question||"",classic_id:prompt?.classic_id};
      });
    return [...data.items,...recent].filter(a=>find(a,query));
  }
  function draw(container,counter,data,ratings,facet,query,change,saveButton) {
    const wrap=el("div","craft-wrap");
    container.replaceChildren(wrap);
    if(!Array.isArray(data?.items) || !data.items.length) {
      counter.textContent="暂不可用";
      wrap.append(el("p","craft-warning","科研基本功暂时无法加载，请联网后刷新。"));
      return [];
    }
    const current=day("America/New_York"), year=current.slice(0,4);
    const all=data.items;
    const [value,range,choice]=(facet||"").split(".");
    const single=!query.trim()&&all.find(a=>a.id===value);
    const key=categories.some(c=>c[0]===value)?value:"all";
    const category=categories.find(c=>c[0]===key)[1];
    const section=["latest","classic"].includes(value)?value:["year","classic","latest"].includes(range)?range:"all";
    const pool=search(data,query,current);
    const matches=pool.filter(a=>key==="all"||a.group===category);
    const belongs=(a,s)=>s==="latest"?a.recent:!a.recent&&(s==="all"||a.date.startsWith(year)===(s==="year"));
    // Search titles and questions from both sources without mislabelling a metadata hit as a guide.
    const mode=query.trim()&&section==="all" && !matches.some(x=>!x.recent)&&matches.length?"latest":section;
    const rows=single?[single]:matches.filter(a=>belongs(a,mode));
    const route=(k,s)=>k==="all"&&s==="latest"?"latest":s==="all"?(k==="all"?"":k):k+"."+s;
    // Feature two existing records in place. Keep bookmark indices identical to the visible list.
    const series=!single&&!query.trim()&&key==="all"&&(mode==="all"||mode==="classic")&&
      selection(data.classic_series,rows,year,day("Asia/Shanghai"),choice);
    if(series) {
      const order=a=>series.entry.ids.indexOf(a.id)+1||3;
      rows.sort((a,b)=>order(a)-order(b));
    }
    counter.textContent=rows.length+(mode==="latest"?" 篇新文":" 篇");
    if(single) {
      wrap.append(inside("craft","返回全部导读","craft-back"));
    } else {
      const tasks=group("reader-switch craft-tasks","科研任务");
      for (const [k,label] of categories) {
        const count=pool.filter(a=>(k==="all"||a.group===label)&&belongs(a,mode)).length;
        tasks.append(option(label,count,k===key,k,()=>change(route(k,mode),"tasks")));
      }
      const years=group("craft-years","文章范围");
      for (const [k,label] of [["all","全部导读"],["year",year+" 新作"],["classic","经典回读"],["latest","近期新文"]]) {
        years.append(option(label,matches.filter(a=>belongs(a,k)).length,k===mode,k,()=>change(route(key,k),"years")));
      }
      wrap.append(tasks,years);
    }
    wrap.append(audit(data,mode==="latest"));
    if(series) wrap.append(spotlight(series,id=>change(id?"all."+mode+"."+id:route(key,mode),"cycle")));
    if(mode==="latest") wrap.append(el("p","craft-intro","这里每天查新。中文问题根据文章标题整理，具体内容请点「期刊原文」查看。"));
    if(!rows.length) {
      const unavailable=mode==="latest"&&!data.discovery?.sources?.some(s=>s.ok);
      wrap.append(el("p","craft-empty",unavailable?"这次没能读到期刊目录，可先看「全部导读」。":
        query.trim()?"本栏没有匹配内容，请换个关键词或切换分类。":mode==="latest"?"近 28 天没有找到符合条件的新文章。":"当前分类暂无符合条件的导读。"));
    }
    const books=globalThis.TeacherShelf?.featured(ratings)||[];
    const saved=rows.map(a=>({...a,title_zh:a.question||a.title,article_type:a.type||"近期题录",published_date:a.date}));
    rows.forEach((a,i)=>{
      if(series&&i===2) wrap.append(el("h3","craft-rest",mode==="classic"?"其他经典导读":"其他导读"));
      wrap.append(card(a,year,all,books,saveButton?.(saved[i],i)));
    });
    return saved;
  }
  function focus(container,part) {
    const node=container.querySelector(part==="cycle"?".craft-next":".craft-"+part+" [aria-pressed=true]");
    node?.focus({preventScroll:true});
    if(part==="cycle") container.querySelector(".craft-series")?.scrollIntoView({block:"nearest"});
  }
  function reveal(container) {
    const n=container.querySelector(".craft-back, .shelf-back, .craft-wrap, .shelf-wrap");
    if(!n) return;
    const focus=n.tagName==="A"?n:n.querySelector("button[aria-pressed=true]");
    focus?.focus({preventScroll:true});
    n.scrollIntoView({block:"start"});
  }
  return {draw,focus,reveal,search,selection};
})();
