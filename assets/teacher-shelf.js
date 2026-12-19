// Ratings are edition-specific. They never replace the editor's own reading notes.
window.TeacherShelf = (() => {
  const tabs = [["douban","豆瓣高分"],["daily","每日发现"],["jd","京东好评"],["notes","读书笔记"]];
  const themes=["自我与学习","学生心理与指导","营销与传播","讲故事与表达"];
  const topicIds=["self","students","marketing","story","writing","research","methods","stats","teaching"];
  const topicNames=[...themes,"学术写作","科研","研究方法","统计学","教学"];
  const aliases=["自我 了解自己 认识自己 自我管理 注意力 学习工作","学生心理 研究生 心理学 教育心理学 师生关系 沟通 导师 导学 带学生 培养学生 心理安全",
    "营销学 科研传播 科普 公众 讲课 课程 招生 学术传播","讲故事 论文叙事 写作 汇报 答辩 演讲 图表 可视化"];
  const clean=x=>String(x).normalize("NFKC").toLowerCase().replace(/[\s·（）()，。,.、_]+/g,"");
  function related(hash,label,cls="shelf-related") {
    const node=el("a",cls,label);
    node.href="#"+hash;
    return node;
  }
  function route(facet) {
    const view=["daily","jd","notes"].includes(facet)?facet:"douban";
    const topic=view!=="douban"||facet==="all"?"":/^book-\d+$/.test(facet)?facet:topicNames[topicIds.indexOf(facet)]||"featured";
    return {view,topic};
  }
  function facet(view,topic) {
    if (view!=="douban") return view;
    if (/^book-\d+$/.test(topic)) return topic;
    if (topic==="featured") return "";
    return topicIds[topicNames.indexOf(topic)]||"all";
  }
  const colors = {"学术写作":"ink","文献综述":"ink","教学":"sand","科研":"green","统计学":"blue","统计分析":"blue","研究方法":"purple"};
  function el(tag,cls,text) {
    const x=document.createElement(tag);
    if(cls) x.className=cls;
    if(text) x.textContent=text;
    return x;
  }
  function link(url,text,cls) {
    const a=el("a",cls,text);
    try {
      const u=new URL(url);
      if(u.protocol==="https:" && !u.username && !u.password && ["book.douban.com","www.jd.com","item.jd.com","yp.jd.com"].includes(u.host)) {
        a.href=u.href; a.target="_blank"; a.rel="noopener noreferrer";
      }
    } catch {}
    return a;
  }
  async function load(url) {
    async function get(path) {
      const r=globalThis.RadarCache ? await RadarCache.get(path,10000) : await fetch(path,{cache:"no-store",signal:AbortSignal.timeout?.(10000)});
      if(!r.ok) throw Error("Book data unavailable");
      return {...await r.json(), cached:r.headers.has("X-Radar-Cache")};
    }
    const [books,notes,edition]=await Promise.allSettled([
      get(url),get(url.replace(/book-ratings\.json$/,"book-guides.json")),get(url.replace(/book-ratings\.json$/,"book-themes.json"))
    ]);
    const valid=x=>Array.isArray(x?.topics)&&x.thresholds?.douban>=8.5&&x.thresholds.jd>=98&&x.min_count>=100;
    const data=valid(books.value)?books.value:null, extra=valid(edition.value)?edition.value:null;
    const guides=new Map((Array.isArray(notes.value?.items)?notes.value.items:[]).map(x=>[x.id,x]));
    const daily=(extra?.lists||[]).map(s=>({...s,platform:"daily",sources:[s.source]}));
    const topics=[...(extra?.topics||[]),...(data?.topics||[]),...daily];
    const thresholds={...(data||extra)?.thresholds,daily:(data||extra)?.thresholds.douban};
    return {topics,thresholds,min_count:(data||extra)?.min_count,guides,themeError:!extra,mainError:!data,
      cached:data?.cached||notes.value?.cached||extra?.cached,guideError:!Array.isArray(notes.value?.items)};
  }
  function guideText(guide) {
    const p=el("p","edition-suggestion");
    const why=el("span","guide-reason");
    why.append(el("b","guide-label","推荐理由"),document.createTextNode(" "+guide.reason));
    p.append(document.createTextNode(guide.content+" "),why);
    return p;
  }
  function matchedGuide(ratings,x) {
    const g=ratings?.guides?.get(x.id);
    return g?.content && g.reason && g.title===x.title && (!x.isbn || !g.isbn || x.isbn===g.isbn) ? g : null;
  }
  function button(text,number,on,choice,attr,value) {
    const btn=el("button","",text);
    btn.type="button";
    btn.dataset[attr]=value;
    btn.setAttribute("aria-pressed",String(on));
    if(number!==null) btn.append(el("span","",String(number)));
    btn.addEventListener("click",choice);
    return btn;
  }
  function editionCard(x) {
    const isJD=x.platform==="jd";
    const row=el("article","edition-card");
    const text=el("div","edition-info");
    const header=el("div","edition-meta");
    const tag=el("span","edition-tag",x.topic);
    tag.dataset.color=colors[x.topic]||"green";
    header.append(tag);
    if(x.ok===false) header.append(el("span","shelf-lag","上次核验 "+formatDay(x.checked_at)));
    else if (x.added_at && Date.now()>=Date.parse(x.added_at) && Date.now()-Date.parse(x.added_at)<7*86400000)
      header.append(el("span","edition-fresh","近 7 天新增"));
    const title=el("h3");
    // Preserve the publisher edition in the title and omit product-page advertising.
    const cleanTitle=x.title.replace(/ 比SPSS更简单.*$/, "").replace(/（庖丁解牛式解读.*$/, "").replace(/\(博文视点出品\)$/, "").replace(/（新时代·技术新未来）$/, "");
    title.append(link(x.url,x.guide?.label||cleanTitle,"edition-link"));
    const meta=el("p","edition-version",[x.guide?.credit,x.edition].filter(Boolean).join(" · "));
    text.append(header,title,meta);
    if(x.guide?.question) header.append(el("span","shelf-question",x.guide.question));
    if(x.guide) text.append(guideText(x.guide));
    else text.append(el("p","guide-pending","本版已达到评分和评价人数要求，内容与推荐理由待核实。"));
    if(x.guide?.readFirst || x.isbn || x.guide?.isbn) {
      const after=el("div","edition-after"), info=el("details","shelf-fold");
      info.append(el("summary","",x.guide?.readFirst?"从哪里读起":"版本与依据"));
      if(x.guide?.readFirst) info.append(el("p","",x.guide.readFirst));
      const evidence=[x.guide?.basis,(x.isbn||x.guide?.isbn)?"ISBN "+(x.isbn||x.guide.isbn):"",x.checked_at?"核验于 "+formatDay(x.checked_at)+"（北京）":""];
      info.append(el("p","edition-version",evidence.filter(Boolean).join(" · ")));
      after.append(info);
      if(x.guide?.related && /^[a-z]+$/.test(x.guide.related)) {
        after.append(related("craft/"+x.guide.related,"延伸阅读 · "+(x.guide.relatedLabel||"科研基本功")));
      }
      text.append(after);
    }
    const stat=el("div","edition-stat");
    const number=el("div","edition-number");
    number.append(el("strong","",isJD?x.score+"%":x.score.toFixed(1)),el("span","",isJD?" 好评度":" / 10"));
    stat.append(number,link(x.count_source||x.url,x.count_display,"edition-count"),
      link(x.source,isJD?"京东优评 ↗":x.isbn?"豆瓣详情 ↗":"豆瓣原榜 ↗","edition-origin"));
    row.append(text,stat);
    return row;
  }
  function formatDay(stamp) {
    return Number.isFinite(Date.parse(stamp)) ? new Intl.DateTimeFormat("sv-SE",{timeZone:"Asia/Shanghai"}).format(new Date(stamp)):"暂无记录";
  }
  function status(container,view,ratings,topics,notes) {
    const bar=el("div","shelf-status");
    if(view==="notes") {
      bar.append(el("span","",notes?"每本书附选读建议 · 点开可看笔记和阅读依据":"读书笔记暂时无法加载"));
    } else if(ratings && topics.length) {
      const cut=ratings.thresholds[view];
      const n=ratings.min_count;
      const rule=view==="jd"?"好评度 ≥ "+cut+"% · 同一商品至少 "+n+" 条评论":"评分 ≥ "+cut+" 分 · 至少 "+n+" 人评价";
      bar.append(el("span","",rule));
      const dates=topics.map(s=>s.checked_at).filter(Boolean).sort((a,b)=>Date.parse(a)-Date.parse(b));
      const failed=topics.filter(x=>!x.ok);
      if(dates.length) {
        const stamp=el("span","shelf-stamp",failed.length?"部分来源未更新":"核验于 "+formatDay(dates[0])+"（北京）");
        if(!failed.length && Date.now()-Date.parse(dates[0])>36*3600000) {
          stamp.textContent="上次核验 "+formatDay(dates[0])+" · 等待刷新";
          stamp.classList.add("shelf-lag");
        }
        bar.append(stamp);
      }
      const info=el("details","shelf-method");
      info.append(el("summary","","选书依据"));
      info.append(el("p","",view==="jd"?"比对京东优评和评论榜的商品编号、书名。好评度是商品评价，可能包含印刷、包装和配送体验。评论量独立列示。":"专题选读按书名、ISBN 和豆瓣条目逐本核对。学术与教学及每日发现从公开主题榜筛选。译本、再版与原版各自计分。"));
      info.append(el("p","","同一平台按编号去重。每日发现从各榜另选至多 2 本达标书，单独计数。导读参考各版书目简介或目录，推荐理由为本站建议。日期均为北京时间。"));
      for(const s of topics) {
        const line=el("p","shelf-source-line");
        if(s.checks) {
          for (const item of s.checks) {
            const g=ratings.guides.get(item.id);
            if(!/^douban-\d+$/.test(item.id)) continue;
            const label=(g?.label||g?.title||item.id)+" ↗";
            const text=(item.ok?item.eligible?"":"未达标 · ":"未更新 · ")+(item.checked_at?formatDay(item.checked_at):"未获取");
            const note=el("p","shelf-source-line");
            note.append(link("https://book.douban.com/subject/"+item.id.slice(7)+"/",label,""),el("span",item.ok?"":"shelf-lag",text));
            info.append(note);
          }
          continue;
        }
        line.append(link(s.sources[0],(s.tag||s.topic)+" ↗",""),el("span","",s.checked_at?formatDay(s.checked_at):"未获取"));
        if(s.sources[1]) line.append(link(s.sources[1],"评论数 ↗",""));
        info.append(line);
      }
      bar.append(info);
      if (failed.length) bar.append(el("p","shelf-lag",
        (failed.length===topics.length?"本次暂未取得完整记录":"部分来源本次未能更新")+"，保留能核实的历史版本。详见选书依据。"));
    }
    container.append(bar);
  }
  function ratedEditions(ratings) {
    const all={douban:[],daily:[],jd:[]};
    const seen=new Set();
    const sources=ratings?.topics||[];
    for(const s of [...sources].sort((a,b)=>Number(a.platform==="daily")-Number(b.platform==="daily") || Number(b.ok)-Number(a.ok))) {
      if(!s.checked_at || !["douban","daily","jd"].includes(s.platform)) continue;
      for(const x of s.books||[]) {
        if(!x.id || !x.title || seen.has(x.id) || !Number.isFinite(x.score) || x.score<ratings.thresholds[s.platform] ||
          x.score>(s.platform==="jd"?100:10) || !Number.isInteger(x.count) || x.count<ratings.min_count) continue;
        seen.add(x.id);
        all[s.platform].push({...x,platform:s.platform,topic:s.topic,ok:x.ok??s.ok,checked_at:x.checked_at||s.checked_at});
      }
    }
    return all;
  }
  function counts(ratings) {
    const byPlatform=ratedEditions(ratings);
    return Object.fromEntries(["douban","jd"].map(id=>[id,
      ratings?.topics?.some(s=>s.platform===id && s.checked_at) ? byPlatform[id].length : null]));
  }
  function featured(ratings) {
    return ratedEditions(ratings).douban.map(x=>({...x,guide:matchedGuide(ratings,x)}));
  }
  function searchable(x) {
    return [x.title,x.topic,x.edition,x.guide?.credit,x.guide?.label,x.guide?.content,x.guide?.reason,x.guide?.question,x.guide?.readFirst,
      x.authors,x.publisher,x.isbn,x.guide?.isbn,x.gate_decision,x.one_sentence_conclusion,x.real_problem,x.first_reading_route,
      x.core_tension,x.fit,x.not_fit,x.why_for_university_teachers,x.evidence_boundary,aliases[themes.indexOf(x.topic)],
      x.id==="douban-26663704"?"用数据讲故事 让数据说话 英文":"",x.id==="douban-1316642"?"定量信息的视觉呈现 量化信息的视觉展示 塔夫特":""].join(" ");
  }
  function topicBar(wrap,items,active,change) {
    const controls=el("div","shelf-choices");
    const head=el("div","shelf-topics shelf-subsets"), chips=el("div","shelf-topics shelf-themes");
    for(const node of [head,chips]) node.setAttribute("role","group");
    head.setAttribute("aria-label","书单范围"); chips.setAttribute("aria-label","选书主题");
    const groupCount=k=>items.filter(x=>!k||(k==="featured"?themes.includes(x.topic):x.topic===k)).length;
    const pick=(v,text)=>button(text,groupCount(v),active===v,()=>change("douban",v,".shelf-choices [aria-pressed=true]"),"bookTopic",v);
    head.append(pick("","全部"),pick("featured","专题选读"));
    const menu=el("select","shelf-academic");
    menu.setAttribute("aria-label","学术与教学");
    for(const t of ["",...new Set(items.map(x=>x.topic).filter(x=>!themes.includes(x)))]) {
      const o=el("option","",t?t+" "+groupCount(t):"学术与教学");
      o.value=t;
      if(t&&t===active) o.selected=true;
      menu.append(o);
    }
    if(menu.value) menu.classList.add("selected");
    menu.addEventListener("change",()=>change("douban",menu.value,".shelf-academic"));
    head.append(menu);
    for(const t of themes) chips.append(pick(t,t));
    controls.append(head,chips); wrap.append(controls);
  }
  function groups(ratings,notes,query) {
    const q=query.trim().toLowerCase();
    const name=id=>notes?.groups?.find(g=>g.id===id)?.title||"其他";
    const all={...ratedEditions(ratings),notes:(notes?.items||[]).map(x=>({...x,topic:name(x.group)}))};
    for(const [id] of tabs){
      all[id]=all[id].map(x=>({...x,guide:matchedGuide(ratings,x)})).filter(x=>!q||q.split(/\s+/).every(word=>clean(searchable(x)).includes(clean(word))));
    }
    return all;
  }
  function draw(container,counter,ratings,notes,view,topic,query,noteCard,change) {
    container.replaceChildren();
    const q=query.trim().toLowerCase();
    const sources=ratings?.topics||[];
    const all=groups(ratings,notes,q);
    const nav=el("div","reader-switch shelf-tabs");
    nav.setAttribute("role","group"); nav.setAttribute("aria-label","书架分类");
    const hasData=id=>id==="notes"?!!notes:sources.some(s=>s.platform===id&&s.checked_at);
    for(const [id,label] of tabs) {
      nav.append(button(label,hasData(id)?all[id].length:"—",id===view,()=>change(id,id==="douban"&&!q?"featured":"",".shelf-tabs [aria-pressed=true]"),"shelf",id));
    }
    const wrap=el("div","shelf-wrap");
    container.append(wrap);
    wrap.append(nav);
    const special=view==="douban"&&!ratings?.themeError;
    const jump=special&&!q&&/^book-\d+$/.test(topic)?topic.slice(5):"";
    const keys=[...new Set(all[view].map(x=>x.topic))];
    const active=special&&topic==="featured"&&!q?"featured":keys.includes(topic)?topic:"";
    const accepts=t=>!active||(active==="featured"?themes.includes(t):t===active);
    const topics=sources.filter(s=>s.platform===view&&accepts(s.topic));
    status(wrap,view,ratings,topics,notes);
    if(ratings?.guideError) wrap.append(el("p","shelf-lag","书目导读暂时未能加载，请稍后刷新。"));
    if(ratings?.mainError && ["douban","jd"].includes(view)) wrap.append(el("p","shelf-lag","常规榜单暂时无法读取。"));
    if(ratings?.themeError && ["douban","daily"].includes(view)) wrap.append(el("p","shelf-lag","专题书目暂时无法读取。"));
    if(view==="daily") wrap.append(el("p","daily-intro","每天从豆瓣主题榜另选达标书目，与上架书籍分开计数。推荐理由只在核对过本版资料后展示。"));
    if(jump) wrap.append(related("grant_books/all","返回全部豆瓣书目","shelf-back"));
    else if(special) topicBar(wrap,all.douban,active,change);
    else if(keys.length>1) {
      const chips=el("div","shelf-topics");
      chips.setAttribute("role","group"); chips.setAttribute("aria-label","选书主题");
      for (const value of ["",...keys]) chips.append(button(value||"全部",null,active===value,()=>change(view,value,".shelf-topics [aria-pressed=true]"),"bookTopic",value));
      wrap.append(chips);
    }
    const rows=all[view].filter(x=>jump?x.id==="douban-"+jump:accepts(x.topic));
    if (view!=="notes") rows.sort((a,b)=>b.score-a.score||b.count-a.count||a.id.localeCompare(b.id));
    counter.textContent=hasData(view)?rows.length+(view==="notes"?" 本":" 个版本"):"暂不可用";
    if(!rows.length) {
      wrap.append(el("p","shelf-empty",!hasData(view)?"这份书单暂时无法获取，可切换到其他书单。":q?"没有符合搜索条件的书，可切换分类或清空搜索。":"当前没有达到条件的版本。"));
      return;
    }
    const list=el("div",view==="notes"?"shelf-notes":"edition-list");
    for(const x of rows) {
      if(view==="notes") {
        const card=noteCard(x);
        if(x.guide) card.querySelector(".grant-book-conclusion")?.replaceWith(guideText(x.guide));
        card.prepend(el("span","edition-tag",x.topic));
        list.append(card);
      } else list.append(editionCard(x));
    }
    wrap.append(list);
    if (view==="douban"&&!q&&!jump) {
      const extra=themes.slice(0,2).includes(active)?"20285243":active===themes[3]?"10567201":"";
      const book=all.douban.find(x=>x.id==="douban-"+extra);
      if(book) wrap.append(related("grant_books/book-"+extra,"同题书目 · "+book.title+"（已收录于"+book.topic+"）"));
    }
  }
  return {draw,load,counts,route,facet,featured,groups,tabs};
})();
