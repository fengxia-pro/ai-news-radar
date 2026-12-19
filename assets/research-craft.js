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
  function origin(item) {
    const a=el("a","craft-source","期刊原文 ↗");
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
      a.id==="reply"?"返修 回信 回复信 审稿人 rebuttal 审稿意见 大修 小修 审稿人要求补实验":a.id==="review"?"同行评审 审稿人 referee reviewer":""];
    return query.trim().split(/\s+/).every(word=>clean(terms.join(" ")).includes(clean(word)));
  }
  function audit(data,recent) {
    const bar=el("div","craft-stamp"), d=data.discovery||{}, sources=d.sources||[];
    const n=sources.filter(s=>s.ok).length;
    const partial=sources.filter(s=>s.mode==="publisher").length;
    const stale=!(Date.now()-Date.parse(d.attempted_at)<36*3600000);
    const detail=el("details","craft-method");
    detail.append(el("summary","","我们怎么选文章"));
    detail.append(el("p","","每篇导读先讲文章说了什么，再说哪些读者可能用得上。点「导读依据」可看我们读到了原文的哪些部分。展开的例子由本站编写。"));
    detail.append(el("p","","每天查找近 28 天发表的文章，按纽约日期计算。优先看在线发表日期，去掉重复文章和 AI 专题。近期新文只列出处和根据标题整理的问题，尚未逐篇核读。"));
    for(const s of sources) {
      const label=s.ok?(s.mode==="publisher"?"期刊目录，覆盖部分日期":"Crossref 文章目录"):"本次未取到，保留旧记录";
      detail.append(el("p",s.ok?"":"craft-warning",s.journal+" · "+label+" · "+beijing(s.checked_at)));
    }
    bar.append(el("span","","Nature、Science 及子刊"+(recent?" · 近 28 天的文章目录":"选读")));
    if (sources.length) {
      const status=(stale?"上次检索 ":"检索于 ")+beijing(d.attempted_at)+"（北京） · "+n+"/"+sources.length+" 刊";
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
      .map(a=>({...a,recent:true,question:prompts[a.doi]?.title===a.title?prompts[a.doi].question:""}));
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
    const [value,range]=(facet||"").split(".");
    const single=!query.trim()&&all.find(a=>a.id===value);
    const key=categories.some(c=>c[0]===value)?value:"all";
    const category=categories.find(c=>c[0]===key)[1];
    const section=value==="latest"?"latest":["year","classic","latest"].includes(range)?range:"all";
    const pool=search(data,query,current);
    const matches=pool.filter(a=>key==="all"||a.group===category);
    const belongs=(a,s)=>s==="latest"?a.recent:!a.recent&&(s==="all"||a.date.startsWith(year)===(s==="year"));
    // Search titles and questions from both sources without mislabelling a metadata hit as a guide.
    const mode=query.trim()&&section==="all" && !matches.some(x=>!x.recent)&&matches.length?"latest":section;
    const rows=single?[single]:matches.filter(a=>belongs(a,mode));
    const route=(k,s)=>k==="all"&&s==="latest"?"latest":s==="all"?(k==="all"?"":k):k+"."+s;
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
    if(mode==="latest") wrap.append(el("p","craft-intro","这里每天查新。中文问题根据文章标题整理，具体内容请点「期刊原文」查看。"));
    if(!rows.length) {
      const unavailable=mode==="latest"&&!data.discovery?.sources?.some(s=>s.ok);
      wrap.append(el("p","craft-empty",unavailable?"这次没能读到期刊目录，可先看「全部导读」。":
        query.trim()?"本栏没有匹配内容，请换个关键词或切换分类。":mode==="latest"?"近 28 天没有找到符合条件的新文章。":"当前分类暂无符合条件的导读。"));
    }
    const books=globalThis.TeacherShelf?.featured(ratings)||[];
    const saved=rows.map(a=>({...a,title_zh:a.question||a.title,article_type:a.type||"近期题录",published_date:a.date}));
    rows.forEach((a,i)=>wrap.append(card(a,year,all,books,saveButton?.(saved[i],i))));
    return saved;
  }
  function focus(container,part) {
    const node=container.querySelector(".craft-"+part+" [aria-pressed=true]");
    node?.focus({preventScroll:true});
  }
  function reveal(container) {
    const n=container.querySelector(".craft-back, .shelf-back, .craft-wrap, .shelf-wrap");
    if(!n) return;
    const focus=n.tagName==="A"?n:n.querySelector("button[aria-pressed=true]");
    focus?.focus({preventScroll:true});
    n.scrollIntoView({block:"start"});
  }
  return {draw,focus,reveal,search};
})();
