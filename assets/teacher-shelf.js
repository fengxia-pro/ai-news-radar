// Ratings are edition-specific. They never replace the editor's own reading notes.
window.TeacherShelf = (() => {
  const tabs = [["douban","豆瓣高分"],["jd","京东好评"],["notes","读书笔记"]];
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
      const r=await fetch(path,{cache:"no-store",signal:AbortSignal.timeout?.(10000)});
      if(!r.ok) throw Error("Book data unavailable");
      return {...await r.json(), cached:r.headers.has("X-Radar-Cache")};
    }
    const [books,notes]=await Promise.allSettled([get(url),get(url.replace(/book-ratings\.json$/,"book-guides.json"))]);
    const data=books.value;
    const valid=Array.isArray(data?.topics) && data.thresholds && data.min_count;
    const guides=new Map((Array.isArray(notes.value?.items)?notes.value.items:[]).map(x=>[x.id,x]));
    return {...(valid?data:{topics:[]}), guides, cached:data?.cached || notes.value?.cached, guideError:notes.status==="rejected"};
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
    return g?.content && g.reason && g.title===x.title ? g : null;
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
    if (x.added_at && Date.now()>=Date.parse(x.added_at) && Date.now()-Date.parse(x.added_at)<7*86400000)
      header.append(el("span","edition-fresh","近 7 天新增"));
    const title=el("h3");
    // Preserve the publisher edition in the title and omit product-page advertising.
    const cleanTitle=x.title.replace(/ 比SPSS更简单.*$/, "").replace(/（庖丁解牛式解读.*$/, "").replace(/\(博文视点出品\)$/, "").replace(/（新时代·技术新未来）$/, "");
    title.append(link(x.url,cleanTitle,"edition-link"));
    const meta=el("p","edition-version",[x.guide?.credit,x.edition].filter(Boolean).join(" · "));
    text.append(header,title,meta);
    if(x.guide) text.append(guideText(x.guide));
    else text.append(el("p","guide-pending","本版已达到评分和评价人数要求，内容与推荐理由待核实。"));
    const stat=el("div","edition-stat");
    const number=el("div","edition-number");
    number.append(el("strong","",isJD?x.score+"%":x.score.toFixed(1)),el("span","",isJD?" 好评度":" / 10"));
    stat.append(number,link(x.count_source||x.url,x.count_display,"edition-count"),
      link(x.source,isJD?"京东优评 ↗":"豆瓣原榜 ↗","edition-origin"));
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
      const dates=topics.map(s=>s.checked_at).filter(Boolean).sort();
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
      info.append(el("p","",view==="jd"?"比对京东优评和评论榜的商品编号、书名。好评度是商品评价，可能包含印刷、包装和配送体验。评论量独立列示。":"从豆瓣按评价排序的主题页中筛选书目。评分只对应当前条目所列版本，译本、再版和原版各自计分。"));
      info.append(el("p","","每个主题最多 5 个版本，同一平台按条目编号去重。内容依据书目简介或目录，推荐理由为本站选读建议。原有的详细阅读记录在“读书笔记”。日期按北京时间显示。"));
      for(const s of topics) {
        const line=el("p","shelf-source-line");
        line.append(link(s.sources[0],s.topic+" ↗",""),el("span","",s.checked_at?formatDay(s.checked_at):"未获取"));
        if(s.sources[1]) line.append(link(s.sources[1],"评论数 ↗",""));
        info.append(line);
      }
      bar.append(info);
      for(const s of failed) bar.append(el("p","shelf-lag",s.topic+"本次未能核实"+(s.checked_at?"，沿用 "+formatDay(s.checked_at)+" 的记录。":"，暂不展示。")));
    }
    container.append(bar);
  }
  function ratedEditions(ratings) {
    const all={douban:[],jd:[]};
    const seen=new Set();
    const sources=ratings?.topics||[];
    for(const s of [...sources].sort((a,b)=>Number(b.ok)-Number(a.ok))) {
      if(!s.checked_at || !["douban","jd"].includes(s.platform)) continue;
      for(const x of s.books||[]) {
        if(!x.id || !x.title || seen.has(x.id) || !Number.isFinite(x.score) || x.score<ratings.thresholds[s.platform] ||
          x.score>(s.platform==="jd"?100:10) || !Number.isInteger(x.count) || x.count<ratings.min_count) continue;
        seen.add(x.id);
        all[s.platform].push({...x,platform:s.platform,topic:s.topic});
      }
    }
    return all;
  }
  function counts(ratings) {
    const byPlatform=ratedEditions(ratings);
    return Object.fromEntries(["douban","jd"].map(id=>[id,
      ratings?.topics?.some(s=>s.platform===id && s.checked_at) ? byPlatform[id].length : null]));
  }
  function draw(container,counter,ratings,notes,view,topic,query,noteCard,change) {
    container.replaceChildren();
    const q=query.trim().toLowerCase();
    const name=id=>notes?.groups?.find(g=>g.id===id)?.title||"其他";
    const sources=ratings?.topics||[];
    const all={...ratedEditions(ratings),notes:(notes?.items||[]).map(x=>({...x,topic:name(x.group)}))};
    const nav=el("div","reader-switch shelf-tabs");
    nav.setAttribute("role","group"); nav.setAttribute("aria-label","书架分类");
    const hasData=id=>id==="notes"?!!notes:sources.some(s=>s.platform===id&&s.checked_at);
    for(const [id,label] of tabs) {
      all[id]=all[id].map(x=>({...x,guide:matchedGuide(ratings,x)})).filter(x=>!q||[x.title,x.topic,x.edition,x.guide?.credit,x.guide?.content,x.guide?.reason,x.authors,x.publisher,x.isbn,x.gate_decision,x.one_sentence_conclusion,x.real_problem,x.first_reading_route,x.core_tension,x.fit,x.not_fit,x.why_for_university_teachers,x.evidence_boundary].join(" ").toLowerCase().includes(q));
      nav.append(button(label,hasData(id)?all[id].length:"—",id===view,()=>change(id,"",".shelf-tabs [aria-pressed=true]"),"shelf",id));
    }
    const wrap=el("div","shelf-wrap");
    container.append(wrap);
    wrap.append(nav);
    const topics=sources.filter(s=>s.platform===view);
    status(wrap,view,ratings,topics,notes);
    if(ratings?.guideError) wrap.append(el("p","shelf-lag","书目导读暂时未能加载，请稍后刷新。"));
    const keys=[...new Set(all[view].map(x=>x.topic))];
    const active=keys.includes(topic)?topic:"";
    if(keys.length>1) {
      const chips=el("div","shelf-topics");
      chips.setAttribute("role","group"); chips.setAttribute("aria-label","选书主题");
      for (const value of ["",...keys]) chips.append(button(value||"全部",null,active===value,()=>change(view,value,".shelf-topics [aria-pressed=true]"),"bookTopic",value));
      wrap.append(chips);
    }
    const rows=all[view].filter(x=>!active || x.topic===active);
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
  }
  return {draw,load,counts};
})();
