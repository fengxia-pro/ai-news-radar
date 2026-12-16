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
    const terms=[a.group,a.role,a.title,a.journal,a.question,a.type,a.summary,a.application,a.doi,a.date,a.boundary,
      a.id==="reply"?"返修 回信 回复 审稿人 rebuttal 审稿意见 大修 小修":a.id==="review"?"同行评审 审稿人 referee reviewer":""];
    return query.trim().split(/\s+/).every(word=>clean(terms.join(" ")).includes(clean(word)));
  }
  function audit(data,recent) {
    const bar=el("div","craft-stamp"), d=data.discovery||{}, sources=d.sources||[];
    const n=sources.filter(s=>s.ok).length;
    const partial=sources.filter(s=>s.mode==="publisher").length;
    const stale=!(Date.now()-Date.parse(d.attempted_at)<36*3600000);
    const detail=el("details","craft-method");
    detail.append(el("summary","","选文依据"));
    detail.append(el("p","","导读来自逐篇核对的文章，「原文怎么说」概括原文，课题组练习由本站提出。具体投稿要求请看目标期刊。"));
    detail.append(el("p","","每日检索纽约近 28 个自然日的公开题录，按任务筛选，排除重复和 AI 专题。按在线发表日期优先排序。近期新文仅列题录和阅读问题，未逐篇阅读全文。"));
    for(const s of sources) {
      const label=s.ok?(s.mode==="publisher"?"期刊目录，覆盖部分日期":"Crossref 题录"):"本次未取到，保留旧记录";
      detail.append(el("p",s.ok?"":"craft-warning",s.journal+" · "+label+" · "+beijing(s.checked_at)));
    }
    bar.append(el("span","","Nature、Science 及子刊 · "+(recent?"近 28 天的公开题录":"按科研任务选读")));
    if (sources.length) {
      const status=(stale?"上次检索 ":"检索于 ")+beijing(d.attempted_at)+"（北京） · "+n+"/"+sources.length+" 刊";
      bar.append(el("span",stale||n<sources.length||partial?"craft-warning":"",status+
        (n<sources.length?" · "+(sources.length-n)+" 刊未更新":"")+(partial?" · "+partial+" 刊仅查到目录":"")));
    } else bar.append(el("span","craft-warning","近期检索记录暂不可用"));
    bar.append(detail);
    return bar;
  }
  function feature() {
    const box=el("section","craft-pair");
    box.append(el("h3","","审稿人提出的实验，作者都要补吗？"),
      el("p","","先问一句，缺了这组实验，哪条结论就站不住？《Nature Methods》2026 年的回复信社论，引用了该刊 2018 年给审稿人的建议。"));
    const links=el("div","craft-pair-links");
    links.append(inside("craft/reply","我是作者 · 看怎样回复"),inside("craft/review","我是审稿人 · 看怎样提要求"));
    box.append(links);
    return box;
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
      foot.append(el("span",a.cached?"craft-warning":"","题录"+(a.cached?" · 沿用 "+beijing(a.checked_at)+" 的记录":"")+" · "+a.doi));
    } else {
      const cols=el("div","craft-columns");
      for (const [k,v] of [["原文怎么说",a.summary],["带回课题组",a.application]]) {
        const box=el("div");
        box.append(el("b","",k),el("p","",v)); cols.append(box);
      }
      paper.append(cols);
      const details=el("details","craft-evidence");
      details.append(el("summary","","依据与适用范围"),el("p","",a.boundary),el("p","",a.basis+" · DOI "+a.doi));
      foot.append(details);
      const pair=all.find(x=>x.id===a.paired);
      if(pair) foot.append(inside("craft/"+pair.id,"对读 · "+pair.question));
      const book=books.find(x=>x.id==="douban-"+a.book);
      if(book) foot.append(inside("grant_books/book-"+a.book,"书架 · "+(book.guide?.label||book.title)));
    }
    foot.append(origin(a));
    paper.append(foot);
    return paper;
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
    const all=data.items, prompts=data.reading_prompts||{};
    const recent=(data.discovery?.items||[]).filter(a=>a.date<=current && Date.parse(current)-Date.parse(a.date)<28*86400000)
      .map(a=>({...a,recent:true,question:prompts[a.doi]?.title===a.title?prompts[a.doi].question:""}));
    const [value,range]=(facet||"").split(".");
    const single=!query.trim()&&all.find(a=>a.id===value);
    const key=categories.some(c=>c[0]===value)?value:"all";
    const category=categories.find(c=>c[0]===key)[1];
    const section=value==="latest"?"latest":["year","classic","latest"].includes(range)?range:"all";
    const pool=[...all,...recent].filter(a=>find(a,query));
    const matches=pool.filter(a=>key==="all"||a.group===category);
    const belongs=(a,s)=>s==="latest"?a.recent:!a.recent&&(s==="all"||a.date.startsWith(year)===(s==="year"));
    // Search titles and questions from both sources without mislabelling a metadata hit as a guide.
    const mode=query.trim()&&section==="all" && !matches.some(x=>!x.recent)&&matches.length?"latest":section;
    const rows=single?[single]:matches.filter(a=>belongs(a,mode));
    const route=(k,s)=>k==="all"&&s==="latest"?"latest":s==="all"?(k==="all"?"":k):k+"."+s;
    counter.textContent=rows.length+(mode==="latest"?" 条题录":" 篇");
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
    if(!query.trim()&&!single&&mode==="all"&&["all","reviewing"].includes(key)&&["reply","review"].every(k=>all.some(a=>a.id===k))) {
      wrap.append(feature());
    }
    if(mode==="latest") wrap.append(el("p","craft-intro","每日查新。下列阅读问题根据标题整理，点「期刊原文」查看作者的论述。"));
    if(!rows.length) {
      const unavailable=mode==="latest"&&!data.discovery?.sources?.some(s=>s.ok);
      wrap.append(el("p","craft-empty",unavailable?"本次未能取得期刊题录，可先读已核对的导读。":
        query.trim()?"本栏没有匹配内容，请换个关键词或切换分类。":mode==="latest"?"近 28 天暂无符合当前条件的新题录。":"当前分类暂无符合条件的导读。"));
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
  return {draw,focus,reveal};
})();
