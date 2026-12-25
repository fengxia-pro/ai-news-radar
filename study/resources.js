/* Public, reader-visible fields only. The caller owns all same-origin reads.
   No external requests, storage access, HTML output or search terms here. */
((root)=>{
  "use strict";
  const array = value => Array.isArray(value) ? value : [];
  const clean = value => typeof value === "string" ? value.replace(/<[^>]+>/g," ").replace(/\s+/g," ").trim() : "";
  const join = (...parts) => parts.map(clean).filter(Boolean).join(" · ");
  const terms = (...parts) => [...new Set(parts.flat(2).map(clean).filter(Boolean))].join(" ");
  const title = x => clean(x.title_zh)||clean(x.title)||clean(x.title_en);
  const date = new Intl.DateTimeFormat("sv-SE",{timeZone:"Asia/Shanghai"});
  const day = value => Number.isFinite(Date.parse(value)) ? date.format(new Date(value)) : "";
  const short = (text,max) => text.length<=max ? text : Array.from(text).slice(0,max-1).join("").trimEnd()+"…";

  function external(raw,hosts) {
    if(typeof raw!=="string" || !/^https:\/\/[^/]/i.test(raw) || /[\x00-\x20\\<>"\x7f]|%(?:00|0a|0d)/i.test(raw))return "";
    try{
      const u=new URL(raw), h=u.hostname;
      if(u.username||u.password||u.port||!h.includes(".")||!/[a-z]$/i.test(h)||
         /(?:^|\.)(?:localhost|local|internal|onion|invalid|test|lan)$/i.test(h)||
         /^(?:bit\.ly|tinyurl\.com|t\.co|goo\.gl|is\.gd|ow\.ly|t\.cn)$/i.test(h)||
         (hosts&&!hosts.includes(h)))return "";
      for(const key of u.searchParams.keys()){
        if(/^(?:access_token|auth_token|token|api[_-]?key|password|sessionid|cookie|secret|redirect(?:_uri)?|returnurl)$/i.test(key))return "";
      }
      return u.href;
    }catch{return ""}
  }

  function output(mobile){
    const rows=[], failed=new Set(), seen=new Set();
    function add(group,name,description,extra,url,source){
      const heading=clean(name), summary=clean(description), label=clean(source);
      const key=group+"\n"+url+"\n"+heading;
      if(!url||!heading||seen.has(key))return;
      seen.add(key);
      rows.push({group,title:short(heading,112),summary:short(summary===heading?"":summary,146),
        keywords:terms(heading,summary,extra,label),url,source:label||group});
    }
    function attempt(groups,fn){
      try{fn()}catch{groups.forEach(x=>failed.add(x))}
    }
    return {add,attempt,failed,home:mobile?"../app/index.html#":"../index.html#",
      journal:mobile?"../journals/index.html?view=mobile#pick=":"../journals/index.html#pick=",
      result:()=>({rows,failed:[...failed]})};
  }

  function essays({add},data){
    for(const x of data.items){
      const url=external(x.url,["mp.weixin.qq.com"]);
      if(!/^https:\/\/mp\.weixin\.qq\.com\/s\/[\w-]+(?:[?#]|$)/.test(url)||x.date_status==="confirmed_entry"||/标题待核实/.test(title(x)))continue;
      const paid=/付费/.test(x.article_type)||/^微信付费阅读/.test(x.summary);
      const firstSeen=day(x.first_seen_at);
      const when=x.date_status==="collected_only"?
        (firstSeen?firstSeen+" 收录，发布日期待核":"发布日期待核"):day(x.published_at);
      add("慢老师文章",title(x),paid?"微信付费阅读，具体内容见公众号原文。":x.summary,
        terms(x.title,x.site_name,x.article_type,x.article_theme),url,
        join(x.article_theme||x.site_name,paid?"微信付费阅读":"",when));
    }
  }
  function craft({add,home},data){
    for(const x of root.RadarCraft.search(data,"")){
      const url=external(x.url,["www.nature.com","www.science.org","doi.org"]);
      if(!url)continue;
      const guide=!x.recent&&/^[a-z0-9-]+$/.test(x.id);
      const extra=x.id==="reply"?"返修 回信 回复信 审稿人 审稿意见 大修 小修 补实验":x.id==="review"?"同行评审 审稿人 referee reviewer":"";
      add("科研基本功",x.question||x.title,x.summary||(x.question?x.title:x.group),
        terms(x.role,x.group,x.title,x.type,x.reader,x.scene,x.exampleLabel,x.application,x.doi,x.boundary,
          x.sceneTitle,x.exampleTitle,array(x.keywords),extra),
        guide?home+"craft/"+x.id:url,join(x.group,x.journal,x.date));
    }
  }
  function practice({add},week,archive){
    const api=root.RadarPractice, lists=api.groups(week,archive);
    for(const [key,group] of api.sections){
      for(const x of array(lists[key])){
        const brief=x.reading_brief;
        const parts=["problem","before","gap","method","result","basis"].map(k=>clean(brief?.[k]));
        add(group,title(x),x.summary||x.task,
          terms("AI 科研实践",x.title,x.author,x.field,x.task,x.application,x.boundary,x.evidence_level,
            key==="weekly"&&parts.every(Boolean)?parts:[]),
          external(x.url),join(x.journal,x.article_type,key==="weekly"?x.published_date:x.date_label));
      }
    }
  }
  function books({add,home},ratings,themes,guides,notes){
    // Same three inputs as TeacherShelf.load, routed through the caller's shared cache.
    const base=ratings||themes;
    const shelf={
      topics:[...array(themes?.topics),...array(ratings?.topics),
        ...array(themes?.lists).map(s=>({...s,platform:"daily"}))],
      thresholds:{...base?.thresholds,daily:base?.thresholds.douban},min_count:base?.min_count,
      guides:new Map(array(guides?.items).map(x=>[x.id,x]))
    };
    const all=root.TeacherShelf.groups(shelf,notes,"");
    for(const [tab,label] of root.TeacherShelf.tabs){
      for(const x of all[tab]){
        if(tab==="notes"){
          add("高校教师书架",x.title,x.one_sentence_conclusion||x.real_problem,
            terms(x.authors,x.publisher,x.isbn,x.gate_decision,x.real_problem,x.core_tension,x.fit,x.not_fit,
              x.why_for_university_teachers,x.first_reading_route,x.evidence_boundary),
            external(x.url),join(label,x.topic,x.published_date));
          continue;
        }
        const url=external(x.url,tab==="jd"?["item.jd.com","www.jd.com","yp.jd.com"]:["book.douban.com"]);
        if(!url)continue;
        const guide=x.guide||{}, id=/^douban-(\d+)$/.exec(x.id)?.[1];
        const name=guide.label||x.title.replace(/ 比SPSS更简单.*$|（庖丁解牛式解读.*$|\(博文视点出品\)$|（新时代·技术新未来）$/,"");
        const topic={"自我与学习":"自我管理 注意力 学习工作","学生心理与指导":"研究生 心理学 教育心理学 师生关系 导师 导学 带学生 培养学生 心理安全",
          "营销与传播":"营销学 科研传播 科普 公众 讲课 课程 招生 学术传播","讲故事与表达":"论文叙事 写作 汇报 答辩 演讲 图表 可视化"}[x.topic];
        const aliases=x.id==="douban-26663704"?"用数据讲故事 让数据说话 英文":
          x.id==="douban-1316642"?"定量信息的视觉呈现 量化信息的视觉展示 塔夫特":"";
        add("高校教师书架",name,guide.content||x.edition,
          terms(x.title,x.edition,x.isbn,guide.credit,guide.isbn,guide.question,guide.reason,guide.readFirst,topic,aliases),
          tab==="douban"&&id?home+"grant_books/book-"+id:url,
          join(label,x.topic,(x.ok===false?"上次核验 ":"核验 ")+day(x.checked_at)));
      }
    }
  }

  function projects({add},data){
    const api=root.RadarFunding, now=api.ymd(Date.now());
    const alias={nsfc:"国自然 国家自然科学基金 NSFC",nssfc:"国家社会科学基金 国社科 社科基金",
      education:"全国教育科学规划 教科规划",provfund:"省级自然科学基金 省自然 省基金 省自科",rd:"国家重点研发计划 科技部"};
    for(const x of data.calls.items){
      if(!api.parent(x.branch)||!api.approved(x.url)||!/^[a-z0-9-]{1,48}$/.test(x.id))continue;
      // Do not infer a reader's campus or equate an institution's deadline with their own.
      const row=api.classify(x,null,now);
      const deadline=row.cutoff&&row.phase!=="pending"?
        [x.what||"通知节点",row.cutoff,row.clock,row.cutoffBefore?"前":""].filter(Boolean).join(" "):"";
      const level=api.levels[row.level]?.label;
      add("项目申报",x.title,join(deadline,x.note||x.action||level),
        terms(x.short,x.year,x.region,x.city,x.rule,x.tags,x.org,x.action,x.money,level,alias[x.branch],
          row.level==="labs"?"开放基金 开放课题":"",deadline?"截止日期 申报时间":"",api.fieldsOf(x).map(k=>api.disciplines[k]),
          Object.values(x.schools||{}).map(s=>s.title),x.steps),
        external(x.url),join(row.status,x.org,x.date?"发布 "+x.date:""));
    }
  }
  function policies({add},data,notes){
    const byURL=new Map(array(notes?.items).map(x=>[x.url,x])), seen=new Set();
    const meetings=root.RadarMeetings;
    for(const x of root.RadarFunding.policyItems(data)){
      const url=external(x.url);
      if(!url||seen.has(url))continue;
      seen.add(url);
      const note=byURL.get(x.url), kind=meetings.kind(x);
      const topic=kind==="grant_xssc"?"香山科学会议":kind==="grant_shuangqing"?"双清论坛":note?.type||x.grant_topic;
      const date=x.retained_at?"上次收录 "+day(x.retained_at):kind?meetings.localDate(x):
        x.grant_date_status==="unknown"?"日期待核":day(x.published_at)||"日期待核";
      const brief=clean(x.summary_zh||x.summary||x.abstract);
      const usable=brief.length>=12&&brief!==title(x)&&!brief.startsWith("中国科技期刊国际传播和知识服务平台是");
      add(kind?"学术会议":"选题与政策",title(x),note?.summary||(usable?brief:topic),
        terms(x.title,x.title_en,x.source,x.site_name,topic,note?.window,kind==="grant_xssc"?"香山会议":""),
        url,join(x.site_name||x.source,date));
    }
  }
  // Mirrors journals/guide.js. Reject an entire inconsistent issue instead of
  // indexing a partial snapshot the journal reader itself would not open.
  function validPaper(x){
    if(![x.title,x.title_zh,x.id,x.doi,x.basis,x.author,x.field,x.article_type].every(v=>clean(v))||
       !["论文","新闻","社论","评论","其他","更正"].includes(x.type)||!/^[a-z0-9.-]+$/.test(x.id)||
       [x.summary,x.reader_note].some(v=>v!=null&&typeof v!=="string")||
       Boolean(clean(x.summary))!==Boolean(clean(x.reader_note)))return false;
    return x.journal==="Nature"?
      /^10\.1038\/[a-z0-9.-]+$/i.test(x.doi)&&x.url==="https://www.nature.com/articles/"+x.doi.split("/")[1]:
      /^10\.1126\/science\.[a-z0-9]+$/i.test(x.doi)&&x.url==="https://www.science.org/doi/"+x.doi;
  }
  function journals({add,journal,failed},data){
    const {items,issues}=root.RadarRelated.currentIssues(data);
    for(const name of ["Nature","Science"]){
      const issue=issues[name], list=items.filter(x=>x.journal===name);
      if(!issue||!list.every(validPaper)||["id","doi"].some(k=>new Set(list.map(x=>x[k])).size!==list.length)){
        failed.add("正刊选读");
        continue;
      }
      for(const x of list){
        add("正刊选读",x.title_zh,clean(x.summary)||"仅题录，已核对原题和出处，暂未核实正文。",
          terms(x.title,x.author,x.doi,x.reader_note,x.field,x.topic,x.pages,x.volume,x.issue,x.article_type,x.published_date),
          journal+x.id,join(name+" 第 "+issue.issue+" 期",x.type,issue.date));
      }
    }
  }

  const labels={ai_general:"AI 动态",model_release:"模型发布",agent_workflow:"智能体工作流",
    ai_product_update:"产品更新",developer_tooling:"开发工具",developer_tool:"开发工具",
    infrastructure:"基础设施",infra_compute:"基础设施",industry_business:"行业动态",
    research_paper:"研究论文",research_policy:"科研政策",research_writing:"科研写作",
    github_project:"开源项目",robotics:"机器人",curated_hotlist:"热点",ai_tech:"技术趋势"};
  function news({add},data,all=false){
    const reader=root.RadarReader;
    const items=all?data.items_all:data.items_ai||data.items;
    for(const x of items){
      if(root.RadarWeekly.isIssue(x))continue;
      const source=reader.source(x.site_id==="waytoagi"?"WaytoAGI":x.source||x.site_name);
      const when=reader.when(x,data.generated_at,value=>day(value)||"日期待核");
      const name=title(x);
      const other=[x.summary_zh,x.summary,x.title_en,labels[x.ai_label],x.site_name].map(clean).find(s=>s&&s!==name);
      add(all?"全量资讯":"AI 资讯",name,other,
        terms(x.title,x.title_en,x.title_original,x.site_name,reader.source(x.site_name),labels[x.ai_label]),
        external(x.url),join(source,when));
    }
  }
  function github({add},data){
    for(const x of data.items){
      const url=external(x.url,["github.com"]);
      if(!/^https:\/\/github\.com\/[\w.-]+\/[\w.-]+\/?$/.test(url)||x.disabled||x.archived)continue;
      const when=day(x.retained_at||x.last_seen_at||data.generated_at);
      const intro=clean(array(x.mention_summaries).find(Boolean)||x.description||x.summary).replace(/^[^：:]{1,48}[：:]\s*/,"");
      add("GitHub 项目",title(x)||x.repo_full_name,intro&&intro!==title(x)?intro:x.repo_full_name,
        terms(x.repo_full_name,x.description,x.topics,x.recommend_sources),url,
        join(x.language,x.site_name,when?"收录 "+when:""));
    }
  }
  function weekly({add},data,legacy){
    for(const x of root.RadarWeekly.collection(data,array(legacy?.items_ai||legacy?.items)).items){
      add("BestBlogs 周刊","第 "+x.issue+" 期 · "+x.title,x.summary,x.title_en,
        external(x.url,["www.bestblogs.dev"]),join("BestBlogs",x.date_label));
    }
  }
  function community({add},data){
    for(const x of [...data.updates_7d,...array(data.updates_today)]){
      const text=clean(x.title);
      const first=text.match(/^.{8,68}?[。！？]/)?.[0];
      add("WaytoAGI",first||short(text,65),first?text.slice(first.length):text,text,
        external(x.url,["waytoagi.feishu.cn"]),join("WaytoAGI",x.date));
    }
  }
  function scores({add,home},data){
    for(const metric of data.research_metrics){
      const at=metric.generated_at||data.generated_at;
      const waiting=data.refresh_status?.ok===false||Date.now()-Date.parse(at)>36*3600000;
      const status=metric.refresh_status?.ok===false?"历史数据":waiting?"上次采集":"采集于";
      const link=external(metric.source_url,["llmleaderboard.com","artificialanalysis.ai","www.vellum.ai"]);
      add("模型评测",join(metric.title,metric.label),metric.why||metric.intro,
        terms("模型评分",metric.intro,array(metric.items).map(x=>x.model)),link||home+"model_scores",
        status+" "+(day(at)||"日期待核"));
    }
  }

  // Parse the three same-origin static catalogues in an inert template. Never
  // attach the contents, adopt their nodes, follow links or read script data.
  const texts=(el,selector)=>[...el.querySelectorAll(selector)].map(n=>clean(n.textContent));
  const text=(el,selector)=>clean(el.querySelector(selector)?.textContent);
  const href=(el,selector)=>external(el.querySelector(selector)?.getAttribute("href"));
  function catalogue(html,selector){
    const template=document.createElement("template");
    template.innerHTML=html;
    const entries=template.content.querySelectorAll(selector);
    if(!entries.length)throw Error("Missing public catalogue");
    return entries;
  }
  function stage(el,archive){
    if(archive)return "往期参考";
    const {review,cut,due,precision}=el.dataset;
    if(review==="true")return "日期冲突，需复核";
    if(!Number.isFinite(Date.parse(cut))||!due)return "时间待核";
    const now=Date.now();
    if(Date.parse(cut)>now)return "标注节点";
    if(due===day(new Date(now))&&!["12:00","16:00","17:00","night"].includes(precision))return "到期日，需复核";
    return "已过标注节点";
  }
  function teaching({add},html){
    const indexed=new Set();
    for(const el of catalogue(html,"article.record.project, #directory .dir")){
      if(el.classList.contains("dir")){
        const url=href(el,"a.ext");
        if(!indexed.has(url))add("教改项目",join(text(el,"b"),text(el,"a.ext").replace(/↗/g,"")),
          "地区目录用于查找项目名称和主管单位。是否接受申报请看当年通知。","省级 教学改革",url,"地区目录");
        continue;
      }
      const x=el.dataset, name=text(el,"h2"), tags=terms(x.alias,x.field,x.role,texts(el,".itemtop span"));
      if(x.kind==="cooperation"){
        add("教改项目",name,text(el,".recbody p"),tags,href(el,".refs a.ext"),"校企合作 · 平台需登录");
        continue;
      }
      for(const school of el.querySelectorAll(".school")){
        const url=href(school,"a.ext");
        indexed.add(url);
        const label=x.kind==="nominated"?"仅限已推荐":text(el,".itemtop b");
        add("教改项目",join(name,text(school,"h3")),text(school,"p"),tags,url,
          join(label,stage(school,x.kind==="archive"),text(school,"time")));
      }
    }
  }
  function careers({add},html){
    for(const el of catalogue(html,"article.record")){
      const x=el.dataset;
      if(!["staff","academic"].includes(x.kind))continue;
      const kind=x.kind==="staff"?"招聘岗位":"学术任职";
      add("科研职业",join(text(el,"h2"),text(el,".itemtop b")),join(text(el,".location"),text(el,".req")),
        terms("期刊任职",x.field,x.alias,x.role,x.family,x.indexes,x.quartiles,x.issns,
          texts(el,"details p, .metric span, .metric strong, .metric small, .refs small")),
        href(el,".refs a.ext"),join(kind,stage(el),x.review==="true"?"":text(el,".edge time")));
    }
  }
  function awards({add},html){
    for(const el of catalogue(html,"article.notice")){
      const x=el.dataset, steps=[...el.querySelectorAll(".all-dates li")];
      const next=steps.find(s=>!["start","past"].includes(s.dataset.phase)&&Date.parse(s.querySelector("time")?.dateTime)>Date.now());
      const step=next||steps.at(-1);
      const state=next?"通知节点":step&&steps.every(s=>Date.parse(s.querySelector("time")?.dateTime)<=Date.now())?"往期通知":"日期待核";
      const region=join(x.place,x.awardYear?x.awardYear+" 年度":"");
      const name=text(el,"h2");
      const note=step&&text(step,"small");
      const detail=step&&text(step,"div");
      add("科技奖励",name,join(text(el,".office"),note?detail.replace(note,""):detail,note),
        terms("科学技术进步奖 科技进步奖 提名",texts(el,".all-dates li")),href(el,"a.notice-link"),
        join(region,state,step&&text(step,"time")));
      for(const link of el.querySelectorAll(".more-refs a.extra-notice")){
        add("科技奖励",text(link.parentElement,"a.extra-notice").replace(/↗/g,""),name,
          terms("科技进步奖",text(link.parentElement,".ref-date")),external(link.getAttribute("href")),
          join(region,"相关通知",text(link.parentElement,"time")));
      }
    }
  }

  const has=key=>data=>Array.isArray(data?.[key]);
  const rated=data=>has("topics")(data)&&data.thresholds?.douban>=8.5&&data.thresholds.jd>=98&&data.min_count>=100;
  const html=value=>typeof value==="string"&&value.trim();
  const notes=["学者手记","调查与报告"], policy=["选题与政策","学术会议"], shelf=["高校教师书架"];
  const sources=[
    ["essays","latest-slow-professor-7d",["慢老师文章"]],
    ["craft","research-craft",["科研基本功"]],
    ["week","research-ai-weekly",["顶刊周选"]],
    ["practice","research-ai-practice",notes],
    ["ratings","book-ratings",shelf,rated],
    ["themes","book-themes",shelf,rated],
    ["guides","book-guides",shelf],
    ["books","grant-books",shelf],
    ["grants","latest-grants-24h",["项目申报",...policy],d=>has("items")(d)&&has("items")(d.calls)],
    ["notes","grant-reading-notes",["选题与政策"]],
    ["journals","../journals/articles.json",["正刊选读"]],
    ["news","latest-24h",["AI 资讯"],d=>has("items_ai")(d)||has("items")(d)],
    ["github","github-projects",["GitHub 项目"]],
    ["weekly","bestblogs-weekly",["BestBlogs 周刊"]],
    ["community","waytoagi-7d",["WaytoAGI"],d=>has("updates_7d")(d)&&!d.has_error],
    ["scores","model-scores",["模型评测"],has("research_metrics")],
    ["teaching","../teaching/index.html",["教改项目"],html],
    ["awards","../awards/index.html",["科技奖励"],html],
    ["careers","../careers/index.html",["科研职业"],html]
  ];
  async function load({read,mobile=false}){
    const out=output(mobile), d={};
    await Promise.all(sources.map(async ([key,name,groups,valid=has("items")])=>{
      try{
        const data=await read(name.startsWith("../")?name:"../data/"+name+".json");
        if(valid(data)){d[key]=data;return}
      }catch{/* Report the section, never raw response or error text. */}
      groups.forEach(g=>out.failed.add(g));
    }));
    for(const [key,fn] of Object.entries({essays,craft,grants:projects,journals,news,github,community,scores,teaching,awards,careers})){
      if(d[key])out.attempt(sources.find(s=>s[0]===key)[2],()=>fn(out,d[key]));
    }
    out.attempt(["顶刊周选",...notes],()=>practice(out,d.week,d.practice));
    out.attempt(shelf,()=>books(out,d.ratings,d.themes,d.guides,d.books));
    if(d.grants)out.attempt(policy,()=>policies(out,d.grants,d.notes));
    out.attempt(["BestBlogs 周刊"],()=>weekly(out,d.weekly,d.news));
    return out.result();
  }
  // Opt in only. Do not index the raw feed, archive, source logs or private lists.
  async function loadAllNews({read}){
    const out=output(false);
    try{
      const data=await read("../data/latest-24h-all.json");
      if(!Array.isArray(data?.items_all)||!data.items_all.length)throw Error();
      news(out,data,true);
    }catch{out.failed.add("全量资讯")}
    return out.result();
  }
  root.StudyResources=Object.freeze({load,loadAllNews});
})(window);
