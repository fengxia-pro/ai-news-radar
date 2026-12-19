/* Shared desktop / installed-reader project navigator. One register, different entry points. */
((global) => {
  "use strict";
  const levels = {
    national: {label:"国家级项目", hint:"先看计划，再找专项和指南", icon:"building",
      paths:["nsfc","rd","nssfc","major","education","ministry"]},
    local: {label:"省市级项目", hint:"先选地区，再看属地和推荐要求", icon:"pin",
      paths:["provfund","provrd","provsocial","special","city"]},
    labs: {label:"实验室开放课题", hint:"先看研究方向和合作条件", icon:"science",
      paths:["nationlab","provlab","citylab","otherlab"]}
  };
  const names = {nsfc:"国家自然科学基金",rd:"国家重点研发计划",major:"国家科技重大专项",
    nssfc:"国家社科基金",education:"全国教育科学规划",ministry:"教育部人文社科",provsocial:"省级社科与教育",
    provfund:"省级自然科学基金",provrd:"省级重点研发",special:"其他省级专项",city:"地市级项目",
    nationlab:"全国重点实验室",provlab:"省部级重点实验室",citylab:"市级重点实验室",otherlab:"其他开放课题"};
  const pathway = {nsfc:"先核对申请代码、申请人条件和限项。",rd:"先看指南要求完成什么，再判断适合牵头还是参与。",major:"核对任务范围、组织方式和项目负责人的条件。",
    nssfc:"先区分年度项目、重大项目和单列学科，再核对限额。",education:"核对项目类别、年龄要求和单位推荐名额。",
    ministry:"核实申请人身份、项目类型和重复申报限制。",provsocial:"核对申报单位、选题范围与推荐名额。",
    provfund:"个人资格、依托单位和校内名额要一起看。",provrd:"先查谁能牵头，再核对企业合作和自筹经费。",special:"看专项面向的任务和申报方式。",city:"先分清是资助新研究，还是认定已完成的合作。",
    nationlab:"外单位能不能报？要不要和实验室成员合作？",provlab:"先查开放对象，再看经费使用地点和成果要求。",citylab:"先核实合作要求和验收条件。",otherlab:"以当期指南列明的开放对象为准。"};
  const geoZones = {
    华北:{"bj":"北京","tj":"天津","heb":"河北","sxj":"山西","nmg":"内蒙古"},
    东北:{"ln":"辽宁","jl":"吉林","hlj":"黑龙江"},
    华东:{"sh":"上海","js":"江苏","zj":"浙江","ah":"安徽","fj":"福建","jx":"江西","sd":"山东"},
    华中:{"hen":"河南","hb":"湖北","hn":"湖南"},
    华南:{"gd":"广东","gx":"广西","hai":"海南"},
    西南:{"cq":"重庆","sc":"四川","gzp":"贵州","yn":"云南","xz":"西藏"},
    西北:{"sx":"陕西","gs":"甘肃","qh":"青海","nx":"宁夏","xj":"新疆"}
  };
  const geography = Object.assign({}, ...Object.values(geoZones));
  const disciplines = {
    math:"数学与物理",
    chemistry:"化学与材料",
    engineering:"工程与能源",
    information:"信息与计算",
    resources:"环境与资源",
    earth:"地球与空间科学",
    bio:"生命与医学",
    agro:"农林与食品",
    economy:"经济与管理",
    society:"法学与社会科学",
    humanities:"文学历史与哲学",
    education:"教育与心理",
    arts:"艺术与设计",
    general:"综合及多学科",
    unknown:"方向待核"
  };
  // Field names are navigation aids, not formal application codes or eligibility rules.
  const clues = {
    math:/数学|物理|光学|力学|统计学|天文学/,
    chemistry:/化学|化工|材料|催化|合成|高分子/,
    engineering:/工程|工学|电气|机械|航天|交通|仪器|能源|制造|机器人|电池|储能/,
    information:/信息技术|人工智能|计算机|智能计算|大数据|网络空间|软件|通信|电子信息/,
    resources:/生态|环境|资源循环|污染|低碳|碳中和|资源化|水资源/,
    earth:/地球|地理|气象|气候|天文|空间科学|地质|地震|海洋|大气科学/,
    bio:/生命科学|生物|医学|医疗|临床|医药|药学|健康|公共卫生|疾病|药物/,
    agro:/农业|农林|林业|渔业|农学|畜牧|食品|兽医|作物|育种/,
    economy:/经济|管理学|软科学|企业管理|金融|产业政策/,
    society:/法学|政治学|社会学|公共政策|社会科学|社科基金|法治|社会治理/,
    humanities:/人文|文学|历史|哲学|文史|古籍|外语|考古|语言|文化遗产/,
    education:/教育学|教育科学|教学|教师|心理|教育研究|人才培养/,
    arts:/艺术|美术|设计学|音乐|舞蹈|戏剧|影视/
  };
  function fieldsOf(r){
    if(r.fields?.length)return r.fields.filter(k=>Object.hasOwn(disciplines,k));
    const found=Object.keys(clues).filter(k=>clues[k].test(r.title));
    return found.length ? found : ["unknown"];
  }
  const byField=(r,k,includeGeneral=false)=>!k||fieldsOf(r).some(s=>s===k||includeGeneral&&s==="general");
  const archive = "已截止", pending = "时间待核";
  const storeKey = "radar-projects-watch-v2";
  // Keep the school only for this document, including browser back/forward. Never send it to a server.
  const schoolFor = new WeakMap();
  const viewFor = new WeakMap();
  const parent = id => Object.keys(levels).find(k => levels[k].paths.includes(id));
  const pad = n => String(n).padStart(2,"0");
  const ymd = instant => new Date(instant+28800000).toISOString().slice(0,16).replace("T"," ");
  const shortDay = day => day ? day.slice(5).replace("-","/") : "";
  const daysTo = (a,b) => Math.round((Date.parse(b+"T00:00Z")-Date.parse(a+"T00:00Z"))/86400000);
  const clockOf = (day,time) => day ? day+" "+(time||"23:59") : "";
  const labelTime = (day,time) => [day,time].filter(Boolean).join(" ");
  const html = value => String(value??"").replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
  function approved(url) {
    try {
      const x = new URL(url);
      return x.protocol==="https:" && !x.username && !x.password && !x.port && !x.search &&
        /\.(gov|ac|edu)\.cn$/.test(x.hostname) ? x.href : "";
    } catch {return ""}
  }
  function schools(rows) {
    const available = new Map();
    for(const r of rows)for(const [key,v] of Object.entries(r.schools||{}))available.set(key,v.title);
    return available;
  }
  // A notice saying “23 日前” excludes the 23rd. A date without a time stays a date.
  function elapsed(step,now) {
    if(!step?.due)return false;
    if(step.time)return clockOf(step.due,step.time)<=now;
    return step.exclusive?step.due<=now.slice(0,10):step.due<now.slice(0,10);
  }
  const boundary=step=>clockOf(step.due,step.time||(step.exclusive?"00:00":"23:59"));
  const printed=(step,format=x=>x)=>labelTime(format(step.due),step.time)+(step.exclusive?" 前":"");
  const registrationLabel=step=>({
    brief:["先交简表","学院报送简表"],intent:["先报意向","院系报送意向"],access:["先开权限","申请申报权限"]
  })[step?.kind]||["先登记","校内登记"];
  function classify(r,unit,now) {
    const campus = unit && Object.hasOwn(r.schools||{},unit) ? r.schools[unit] : null;
    const before = !!campus?.due && (!r.due || boundary(campus)<=boundary(r));
    const final=before?campus:r, registration=campus?.registration;
    const passed=elapsed(final,now), missed=elapsed(registration,now);
    const early=!!registration&&!missed&&!passed&&boundary(registration)<boundary(final);
    const next=early?registration:final, day=next.due, time=next.time;
    const deadline=boundary(next), today=now.slice(0,10);
    const future=r.start && clockOf(r.start,r.startTime||"00:00")>now;
    const staleRolling=!!r.rolling && !!r.reviewThrough && today>r.reviewThrough;
    const check=!!r.needs_check || staleRolling || (!day && !r.rolling);
    // A missed departmental form is a reason to ask, not a decision about eligibility.
    const phase=check?"pending":passed?"past":missed||campus?.earlier?"consult":early?"register":future?"later":r.rolling?"rolling":r.pre?"pre":"open";
    const status=({pending, past:before?"校内已截止":archive, consult:"先问校内", later:"即将开放",
      register:registrationLabel(registration)[0],
      rolling:"常年受理",pre:"先交预申请",open:"申报中"})[phase];
    const wait=day ? daysTo(today,day) : Infinity;
    const bucket=["consult","pending"].includes(phase)?"pending":phase==="past"?"past":"current";
    return {...r,level:parent(r.branch),phase,status,bucket,campus,before,staleRolling,
      early,missed,cutoff:day,clock:time,cutoffBefore:!!next.exclusive,deadline,wait,soon:bucket==="current"&&wait>=0&&wait<=7};
  }
  const stageOf=r=>r.phase==="later"?"upcoming":r.phase==="register"?"register":r.bucket;
  function monthEvents(rows) {
    const events=[];
    for(const r of rows) {
      if(r.needs_check||r.staleRolling)continue;
      const add=(day,time,action,type,exclusive=false)=>{if(day)events.push({id:r.id,day,time:time||"",action,type,exclusive,short:r.short||r.title,branch:r.branch})};
      if(r.start)add(r.start,r.startTime,"开放填报","start");
      if(r.campus){
        const c=r.campus, reg=c.registration;
        if(reg)add(reg.due,reg.time,c.title+" · "+reg.desc+(reg.exclusive?"（不含当日）":""),"registration",reg.exclusive);
        if(c.due)add(c.due,c.time,c.title+" · "+c.desc+(c.exclusive?"（不含当日）":""),"campus",c.exclusive);
      }
      if(r.due)add(r.due,r.time,r.exclusive?"须在当日之前提交":whenLabel(r.what),"apply",r.exclusive);
      if(r.recommend){const [day,time]=r.recommend.split(" ");add(day,time,r.recommendLabel||"推荐单位确认","recommend")}
    }
    return events.sort((a,b)=>boundary({...a,due:a.day}).localeCompare(boundary({...b,due:b.day})));
  }
  // A day with no local event must not inherit another project's next campus date.
  function campusForPanel(rows,{agenda,opened,compare}){
    if(agenda){
      const event=agenda.find(e=>e.type==="registration"||e.type==="campus");
      return event?rows.find(x=>x.id===event.id&&x.campus):null;
    }
    if(opened)return opened.campus?opened:null;
    return rows.filter(x=>x.campus).sort((a,b)=>Number(a.bucket==="past")-Number(b.bucket==="past")||compare(a,b))[0];
  }
  function whenLabel(s){
    return /截止|为准|关闭$/.test(s||"")?s:(s||"申报")+"截止";
  }
  // Only split approved compounds, never fuzzy-match individual characters.
  const compounds=new Map([
    ["环境电化学",["环境","电化学"]],["电化学水处理",["电化学","水处理"]],
    ["水处理电化学",["水处理","电化学"]],["电化学资源化",["电化学","资源化"]],
    ["电化学资源回收",["电化学","资源回收"]],["储能电池",["储能","电池"]],
    ["电池储能",["电池","储能"]],["环境资源化",["环境","资源化"]]
  ]);
  const normalize=s=>String(s??"").normalize("NFKC").toLowerCase();
  function planQuery(text) {
    const words=normalize(text).trim().split(/[\s,、;]+/).filter(Boolean);
    const terms=[...new Set(words.flatMap(w=>compounds.get(w)||w))];
    return {words,terms,split:words.some(w=>compounds.has(w))};
  }
  function matchReason(r,plan,strict=false) {
    const level=r.level||parent(r.branch);
    const sources=[
      ["题名",[r.title,r.short]],["发布单位",[r.org]],["校内通知",Object.values(r.schools||{}).map(x=>x.title)],
      ["年份和地区",[r.year,r.region,r.city]],["申报条件",[r.rule]],["通知要点",[r.note]],
      ["本站标签",[r.tags]],["研究方向",fieldsOf(r).map(k=>disciplines[k])],["慢老师建议",[r.action]],
      ["项目分类",[levels[level]?.label,names[r.branch],r.branch==="nsfc"?"国自然 NSFC":"",
        r.branch==="nssfc"?"国家社会科学基金 国社科 社科基金":r.branch==="education"?"教科规划":"",
        r.branch==="provfund"?"省自然 省基金 省自科":"",r.branch==="rd"?"国家重点研发 科技部":"",
        level==="labs"?"开放基金 开放课题":""]]
    ].map(([name,values])=>[name,normalize(values.join(" "))]);
    function locate(words){
      const where=new Map();
      for(const word of words){
        const hit=sources.find(([,text])=>text.includes(word));
        if(!hit)return null;
        if(!where.has(hit[0]))where.set(hit[0],[]);
        where.get(hit[0]).push(word);
      }
      return [...where].map(([name,terms])=>name+"含“"+terms.join("”和“")+"”").join("，");
    }
    const exact=locate(plan.words);
    if(exact!==null)return {exact:true,reason:exact};
    const reason=!strict&&plan.split&&locate(plan.terms);
    return reason?{exact:false,reason}:null;
  }
  function matches(r,text){
    const plan=planQuery(text);
    return plan.words.length?!!matchReason(r,plan):!text.trim();
  }
  function searchRows(rows,text,strict=false){
    const plan=planQuery(text);
    if(!plan.words.length)return [];
    return rows.flatMap(row=>{
      const hit=matchReason(row,plan,strict);
      return hit?[{...row,hit}]:[];
    });
  }
  function routed(input="") {
    const [first,second] = String(input).split(".");
    if(first==="local" && Object.hasOwn(geography,second))return {level:"local",area:second};
    if(Object.hasOwn(levels,first))return {level:first};
    if(parent(first))return {level:parent(first),branch:first,area:parent(first)==="local"&&Object.hasOwn(geography,second)?second:""};
    return ["watch","calendar","week","pending","past"].includes(first)?{special:first}:{};
  }
  function knownLinks(data){
    const m=new Set();
    for(const row of data?.calls?.items||[]) {
      if(!parent(row.branch)||!approved(row.url))continue;
      const urls=[row.url,...(row.other||[]).map(pair=>pair[1]),...Object.values(row.schools||{}).map(v=>v.url)];
      for(const url of urls) {
        if(!approved(url))continue;
        m.add(url);
        if(/^https:\/\/service2?\.most\.gov\.cn\//.test(url)){
          m.add(url.replace(/service2?\./,"service."));
          m.add(url.replace(/service2?\./,"service2."));
        }
      }
    }
    return m;
  }
  function policyItems(data) {
    const moved=knownLinks(data);
    return (data?.items||[]).filter(r=>!moved.has(r.url));
  }

  const resource=typeof document!=="undefined"&&document.currentScript?.src;
  const cssURL=resource?new URL("funding-browser.css?v=search-20261219a",resource).href:"";
  const symbols=`<svg class="shapes" width="0" height="0" aria-hidden="true" xmlns="http://www.w3.org/2000/svg">
<symbol id="building" viewBox="0 0 24 24"><path d="M2 9 12 3l10 6H2Zm2 12h16M6 12v6m6-6v6m6-6v6"/></symbol>
<symbol id="science" viewBox="0 0 24 24"><path d="M9 3h6m-5 0v7l-6 9a1.3 1.3 0 0 0 1 2h14a1.3 1.3 0 0 0 1-2l-6-9V3M7 15h10M19 3v5m-2.5-2.5h5"/></symbol>
<symbol id="news" viewBox="0 0 24 24"><path d="M17 19V4H3v15q0 2 2 2h14q2 0 2-2V9h-4M7 8h6M7 12h6M7 16h3"/></symbol>
<symbol id="book" viewBox="0 0 24 24"><path d="M12 6Q7 3 2 5v15q5-2 10 1 5-3 10-1V5q-5-2-10 1v15"/></symbol>
<symbol id="search" viewBox="0 0 24 24"><circle cx="10.5" cy="10.5" r="7.4"/><path d="m16 16 5.3 5.3"/></symbol>
<symbol id="jump" viewBox="0 0 24 24"><path d="M6 18 18 6M6 6h12v12"/></symbol>
<symbol id="flag" viewBox="0 0 24 24"><path d="M5 20V5a2 2 0 0 1 2-2h10a2 2 0 0 1 2 2v16l-7-4-7 4z"/></symbol>
<symbol id="clock" viewBox="0 0 24 24"><circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/></symbol>
<symbol id="down" viewBox="0 0 24 24"><path d="m6 9 6 6 6-6"/></symbol>
<symbol id="next" viewBox="0 0 24 24"><path d="m9 6 6 6-6 6"/></symbol>
<symbol id="calendar" viewBox="0 0 24 24"><rect x="3" y="5" width="18" height="16" rx="2"/><path d="M3 10h18M8 3v4m8-4v4M8 14h2m4 0h2"/></symbol>
<symbol id="info" viewBox="0 0 24 24"><circle cx="12" cy="12" r="9"/><path d="M12 11v5m0-9v.3"/></symbol>
<symbol id="pin" viewBox="0 0 24 24"><path d="M4.5 10a7.5 7.5 0 0 1 15 0c0 5-7.5 12-7.5 12s-7.5-7-7.5-12Z"/><circle cx="12" cy="10" r="2.7"/></symbol><symbol id="home" viewBox="0 0 24 24"><path d="M3 4h7v7H3zM3 15h7v6H3zM14 4h7v7h-7zM14 15h7v6h-7z"/></symbol></svg>`;
  const icon=(id,cls="")=>`<svg class="${cls}" aria-hidden="true"><use href="#${id}"/></svg>`;
  const link=(url,label)=>approved(url)?`<a href="${html(approved(url))}" target="_blank" rel="noopener noreferrer">${html(label)} ${icon("jump")}</a>`:"";
  const button=(route,label,cls="",selected)=>`<button type="button" data-go="${html(route)}" class="${cls}"${selected==null?"":' aria-pressed="'+!!selected+'"'}>${label}</button>`;
  const nonempty=(arr,selector)=>arr.filter(selector).length;
  const labelOption=(id,text,value)=>`<option value="${html(id)}"${value===id?" selected":""}>${html(text)}</option>`;
  const makeSelect=(name,label,choices,value,extra="")=>`<label class="pick ${extra}"><select aria-label="${html(label)}" id="${name}">${choices.map(([key,label])=>labelOption(key,label,value)).join("")}</select>${icon("down")}</label>`;
  const regionId = name => Object.keys(geography).find(k=>geography[k]===name);
  const count = rows => rows.filter(x=>x.bucket==="current").length;
  const hint = (rows,showUnits=false) => {
    const n=count(rows), waiting=nonempty(rows,x=>x.bucket==="pending");
    return n?`<b>${n}</b>${showUnits?" 份未截止":" 份"}`:waiting?"待核 "+waiting+" 份":rows.length?`已截止 ${rows.length} 份`:"暂无";
  };
  function draw(host,data,settings={}) {
    const root=host.shadowRoot||host.attachShadow({mode:"open"});
    if(!root.getElementById("pane")){
      const style=document.createElement(settings.css?"style":"link");
      if(settings.css)style.textContent=settings.css;
      else {style.rel="stylesheet";style.href=cssURL}
      const container=document.createElement("div");container.id="pane";root.append(style,container);
    }
    const pane=root.getElementById("pane"), raw=data?.calls?.items;
    if(!Array.isArray(raw)||!raw.length){
      pane.innerHTML=`<section class="empty"><h2>项目目录暂时无法读取</h2><p>请联网刷新，或先查主管部门原文。</p>${link("https://www.nsfc.gov.cn/p1/3381/2824/zntg.html","基金委项目指南")}　${link("https://service.most.gov.cn/","国家科技管理信息系统")}</section>`;
      return;
    }
    const items=raw.filter(x=>parent(x.branch)&&approved(x.url)&&/^[a-z0-9-]{1,48}$/.test(x.id));
    const $=sel=>pane.querySelector(sel);
    const dateNow=()=>settings.at||ymd(Date.now());
    const sources=data.calls.sources||[];
    const checked=data.calls.checked;
    const unitList=schools(items);
    const areas=[...new Set(sources.filter(s=>s.kind==="province"||s.kind==="city").map(s=>s.region))].map(regionId).filter(Boolean);
    let index=routed(settings.route), selection=settings.route||"", unit=schoolFor.get(host)||"";
    if(!unitList.has(unit)&&unit!=="other")unit="";
    // Keep the current browser tab's filters in memory. The URL carries only the public directory path.
    const memory=viewFor.get(host)||{views:new Map()};
    viewFor.set(host,memory);
    const last=memory.views.get(selection)||{};
    let field=memory.field||"",broad=!!memory.broad,bookmarks=new Set(),persist=true,position="";
    let {monthDelta=0,chosenDay="",whole=false,q="",strict=false,phase="",order="soon",expanded=new Set()}=last;
    if(typeof settings.query==="string"&&settings.query!==q){
      q=settings.query.slice(0,80);strict=false;memory.lastQuery="";
    }
    const fieldOptions=[["","全部学科"],...Object.entries(disciplines).filter(([k])=>k!=="unknown"||items.some(r=>fieldsOf(r).includes(k)))];
    try{
      const saved=JSON.parse(localStorage.getItem(storeKey)||"[]");
      if(Array.isArray(saved))bookmarks=new Set(saved.filter(id=>items.some(x=>x.id===id)));
    } catch {persist=false}
    let rows=[],now="",today="";
    function refreshTime(){
      now=dateNow();today=now.slice(0,10);rows=items.filter(r=>byField(r,field,broad)).map(r=>classify(r,unit,now));
    }
    refreshTime();
    const dayText=day=>day ? (day.slice(0,4)===today.slice(0,4)?"":day.slice(0,4)+" 年 ")+Number(day.slice(5,7))+" 月 "+Number(day.slice(-2))+" 日" : "";
    const dateText=day=>day&&day.slice(0,4)!==today.slice(0,4)?day.replaceAll("-","/"):shortDay(day);
    const stamp=iso=>iso&&Number.isFinite(Date.parse(iso))?ymd(Date.parse(iso)):"暂无成功记录";
    const locKey=()=>index.area?"."+index.area:"";
    const choose=(key,title=geography[key])=>{
      const n=count(rows.filter(x=>x.level==="local"&&x.region===title));
      return button("local."+key,html(title)+(n?` <small aria-label="${n} 份未截止">${n}</small>`:""),"regionLink");
    };
    const destination=x=>x.branch+(x.level==="local"&&regionId(x.region)?"."+regionId(x.region):"");
    const scoped=()=>rows.filter(r=>(!index.level||index.level===r.level)&&(!index.area||r.region===geography[index.area])&&(!index.branch||index.branch===r.branch));
    function go(path,{push=true,keepSearch=false,keepMonth=false,open="",bucket=""}={}){
      memory.lastQuery=open?q.trim():"";
      memory.lastStrict=strict;
      selection=path; index=routed(path);phase=bucket;order="soon";expanded=new Set(open?[open]:[]);position=open;
      if(!keepSearch){q="";strict=false;$("#q").value=""}
      if(!keepMonth){monthDelta=0;chosenDay="";whole=false}
      if(push&&settings.navigate)settings.navigate(path);
      render();
      const target=open?$("#p-"+open):$("#view");
      if(target){
        const anchor=open?target:$("#title");
        if(open||host.getBoundingClientRect().top<0||host.clientWidth<666)anchor?.scrollIntoView({block:"start"});
        anchor?.focus({preventScroll:true});
      }
    }
    function jump(id){
      const r=rows.find(x=>x.id===id);if(r)go(destination(r),{open:id,bucket:stageOf(r)});
    }
    function schoolPicker(){
      return makeSelect("school","对照校内收件时间",[["","选学校看时间"],...[...unitList].sort((a,b)=>a[1].localeCompare(b[1],"zh")),["other","没有我的学校"]],unit,"schoolPick");
    }
    function schoolMessage(r){
      const name=r?"《"+r.title+"》"+(r.year?"（"+r.year+"）":""):"这项申报";
      const ask=r?.phase==="consult"?"前期办理时间已过，请问还可以补办吗？":
        r?.campus?.registration?"请问院系内部需要提前多久办好手续？":"请问学院需要先交简表、报意向或申请权限吗？";
      return "老师您好，我想了解"+name+"的校内安排。"+ask+"牵头和参与的要求是否相同？最早要交哪些材料、什么时间前交给谁？谢谢！";
    }
    function inquiry(r){
      return `<details class="inquiry"><summary>怎么问科研秘书</summary><p>${html(schoolMessage(r))}</p>
        <button type="button" class="text" data-copy-question>复制询问文字</button><span role="status"></span></details>`;
    }
    function schoolHint(set){
      const own=set.filter(x=>x.campus), known=unitList.get(unit);
      const suggestion=[...unitList].find(([key,title])=>key!==unit&&q.includes(title));
      if(suggestion)return `搜索校名只查找相关通知。<button type="button" data-unit="${html(suggestion[0])}">按${html(suggestion[1])}的时间对照</button>`;
      if(!unit)return "";
      const covered=known?html(known)+" · "+(q.trim()?"搜索结果中":field?"当前学科范围内":"本站")+"有 "+own.length+" 份校内通知":"暂未收录你的学校";
      const list=known&&q.trim()!==known&&rows.some(r=>r.campus)?'<button type="button" data-own>查看本校通知</button>':"";
      return `<div><b>${covered}</b>${list}<button type="button" data-unschool>取消对照</button></div>
        ${!own.length?"<p>本校时间待查，请先问学院或科研处。学校可能提前收件。</p>"+inquiry(set.length===1?set[0]:null):""}`;
    }
    function firstNotice(r) {
      const reg=r.campus?.registration;
      if(!reg)return r.campus?.earlier||"";
      const action=r.missed?"该节点已过。"+(r.phase==="consult"?"未办理请先问学院能否补办，已办理请核对正式收件日。":""):
        reg.kind==="access"?"请先确认申报权限是否已经开通。":"请先确认院系收件时间，个人可能还要提前提交。";
      return r.campus.title+"要求"+reg.desc+"（"+printed(reg)+(reg.exclusive?"，不含当日":reg.time?" 前":"")+"）。"+action+
        (!r.campus.due?" 本校正式收件时间待查。":"");
    }
    function campusPanel(agenda){
      const local=scoped();
      const active=index.branch?local.filter(x=>expanded.has(x.id)&&stageOf(x)===phase):[];
      const opened=active.find(x=>x.id===position)||active[0];
      const r=campusForPanel(local,{agenda,opened,compare});
      const alert=r&&firstNotice(r);
      const missing=agenda&&unit?(chosenDay?"所选日期":"这段时间")+"没有收录本校的登记或收件节点。": "只列出有校内原文的项目。没列出时，请先向科研处核实。";
      return `<section class="block unitBox"><header><h3>${icon("building")}${agenda&&chosenDay?"当日校内安排":"校内截止时间"}</h3></header>
        <button type="button" class="text" data-school-focus>${html(unitList.get(unit)||"选择学校")} ${icon("next")}</button>
        ${r?`<button class="match" aria-label="对照${html(r.short)}的校内通知" data-open="${r.id}"><b>${html(r.short)}</b>${icon("next")}</button>
          <p class="dates">${r.campus.registration?`<span>前期登记</span><strong>${html(printed(r.campus.registration,dateText))}${r.missed?" · 已过":""}</strong>`:""}
          <span>校内收件</span><strong>${r.campus.due?html(printed(r.campus,dateText)):"待查"}</strong>
          <span>${r.level==="local"?"省系统":"国家系统"}</span><strong>${html(labelTime(dateText(r.due),r.time))}</strong></p>
          <p class="caution">${html(alert|| (r.phase==="past"?"本校收件时间已过，请先问科研处。":"未列出校内时间的项目，请另向学校核对。"))}</p>`:
          "<p>"+missing+"</p>"+(unit||opened?"":inquiry())}
      </section>`;
    }
    function itemShortcut(r,label){
      return `<button type="button" class="shortcut" data-open="${r.id}"><time>${html(label)}</time><span><b>${html(r.short||r.title)}</b>
        <small>${html(r.campus?.title||names[r.branch])} · ${html(r.early?r.campus.registration.desc:r.before?"校内截止":whenLabel(r.what))}${r.cutoffBefore?"（不含当日）":r.clock?" "+html(r.clock):"（未列时刻）"}</small></span>${icon("next")}</button>`;
    }
    function regionPick(){
      return `<label class="pick chooseArea"><select id="region" aria-label="选择省级地区">
        ${labelOption("","选择省级地区",index.area)}
        ${Object.entries(geoZones).map(([zone,codes])=>`<optgroup label="${zone}">${Object.keys(codes).filter(k=>areas.includes(k)).map(k=>labelOption(k,geography[k],index.area)).join("")}</optgroup>`).join("")}
        </select>${icon("down")}</label>`;
    }
    function regionGrid(){
      const zones=Object.entries(geoZones).map(([zone,codes])=>{
        const list=Object.keys(codes).filter(k=>areas.includes(k));
        return list.length?`<div class="zone"><h4>${zone}</h4><div>${list.map(k=>choose(k)).join("")}</div></div>`:"";
      });
      const found=index.area&&sources.filter(s=>s.region===geography[index.area]&&["province","city"].includes(s.kind));
      if(!found)return `<div class="zones">${zones.join("")}</div>
        <p class="fine">地名旁的数字是本站已收录、尚未截止的通知数。各地收录范围不同，部分项目也接受外地团队申请。</p>`;
      const science=found.some(s=>s.kind==="province"&&!s.id.endsWith("_socio"));
      const coverage=science?"只列下方来源能核实的通知。":found.some(s=>s.kind==="city")?"目前接入的是地市级目录，省级项目仅补充已核实的通知。":"目前只接入省社科联的目录。";
      return `<div class="areaLine">${regionPick()}${button("local","全部地区","text")}<span>${coverage} 申报资格请看原文。</span></div>`;
    }
    function directoryGroup(key,set){
      const tier=levels[key], region=key==="local";
      const active=tier.paths.filter(k=>set.some(x=>x.branch===k));
      const list=field?active:tier.paths.filter(k=>k!=="otherlab"||active.includes(k));
      const children=region?Object.keys(geography).filter(k=>set.some(x=>x.region===geography[k]))
        .sort((a,b)=>count(set.filter(x=>x.region===geography[b]))-count(set.filter(x=>x.region===geography[a]))).slice(0,4):
        list.slice(0,3);
      const pairs=children.map(k=>{
        const part=set.filter(x=>region?x.region===geography[k]:x.branch===k);
        return button(region?"local."+k:k,`<span>${html(region?geography[k]:names[k])}</span><small>${hint(part)}</small>${icon("next")}`,"child");
      }).join("");
      const more=region?`查看全部 ${areas.length} 个地区`:key==="national"?"全部计划与专项":"按实验室级别查看";
      const summary=count(set)?`<b>${count(set)} 份</b>未截止`:hint(set);
      const sub={national:"自然科学、社科、重点研发等",local:"按地区或项目类型查找",labs:"查开放基金与合作条件"}[key];
      return `<section class="directory ${key}"><h3 class="compactPath">
        <button type="button" data-go="${key}"><span class="symbol">${icon(tier.icon)}</span>
          <span class="compactIntro">${tier.label}<small>${sub}</small></span><span class="compactCount">${summary}</span>${icon("next")}</button>
        </h3><div class="head">
        <div class="symbol">${icon(tier.icon)}</div><div class="intro"><h3>${button(key,tier.label+" "+icon("next"))}</h3>
        <p>${tier.hint}</p></div></div>
        ${region?regionPick():""}
        <div class="children${region?' provinces':''}">${pairs||'<p class="fine">当前学科尚无对应通知。</p>'}</div>
        ${button(key,more+" "+icon("next"),"allAreas")}
      </section>`;
    }
    function sourceDetails(){
      const ok=nonempty(sources,s=>s.ok), failed=sources.length-ok;
      const reviewed=items.filter(x=>x.reviewed).length;
      return `<details class="checks"><summary>收录范围与核查时间 <span>${ok}/${sources.length} 个目录读取成功${failed?" · "+failed+" 个未更新":""}</span></summary>
        <p>目录核查于 ${html(stamp(checked))}（北京时间）。其中 ${reviewed} 份通知另行核对了原文，原文核对日为 ${html(data.calls.reviewed_on)}。截止时间不明确的通知会单列。教育部人文社科等部分计划目前只收录核过的单篇原文。</p>
        <p>按正式通知计数。同一通知可包含多个专项。一份转发不重复计数。未截止包括先登记、即将开放、预申请和常年受理，不代表每个人都符合申请条件。</p>
        <p>其中 ${nonempty(items,r=>Object.keys(r.schools||{}).length)} 份通知提供校内时间对照，涉及 ${unitList.size} 所学校，含往期记录。仅列已核对的公开校内通知，学院可能更早收件。学校和搜索词仅在本页保留。</p>
        <p>只检查下列公开目录展示的链接，另有人工核对的补充原文。各地和实验室覆盖仍有限，目录读取成功不代表所有通知均已收齐。学科是阅读索引，交叉项目可以从多个方向找到，申报须核对正式指南。</p>
        <div class="sourceGroups">${["nation","province","city","lab"].map((k,i)=>`<div><h4>${["国家主管部门","省级科技与社科机构","地市级科技部门","实验室与依托单位"][i]}</h4>
          ${sources.filter(s=>s.kind===k).map(s=>`<div>${link(s.url,s.name)}<small>${s.ok?"已读取":"本次未更新，上次成功 "+html(stamp(s.last_success))}</small></div>`).join("")}</div>`).join("")}</div></details>`;
    }

    function crumbs(){
      const names2={watch:"我的关注",calendar:"申报日历",week:"7 天内截止",past:"已截止通知",pending:"待核实"};
      const path=[["","申报目录"]];
      if(index.special)path.push([index.special,names2[index.special]]);
      if(index.level)path.push([index.level,levels[index.level].label]);
      if(index.area)path.push(["local."+index.area,geography[index.area]]);
      if(index.branch)path.push([selection,names[index.branch]]);
      return `<nav class="crumb" aria-label="申报位置">${path.map(([p,label],i)=>i===path.length-1?`<span aria-current="page">${html(label)}</span>`:button(p,html(label))+icon("next")).join("")}</nav>`;
    }
    function empty(str,reset=false){
      return `<div class="empty"><b>${html(str)}</b>${reset?'<button type="button" data-unquery>清除搜索</button>':button("","返回申报目录")}</div>`;
    }
    function home(){
      const soon=rows.filter(r=>r.soon).sort(compare);
      const priority=soon.slice(0,3);
      return `<div class="dirgrid">${Object.keys(levels).map(key=>directoryGroup(key,rows.filter(x=>x.level===key))).join("")}</div>
       <div class="planning"><section class="block upcoming"><header><h3>${icon("clock")}7 天内截止 <small>${soon.length} 份</small></h3>${button(soon.length>3?"week":"calendar",soon.length>3?"查看全部":"查看日历 "+icon("next"),"text")}</header>
       ${priority.map(r=>itemShortcut(r,shortDay(r.cutoff))).join("")||'<p class="muted">目前核实的通知中，未来 7 天没有临近的提交期限。</p>'}
       </section>${campusPanel()}</div>
       <div class="history"><span>未截止 ${count(rows)} 份　${nonempty(rows,x=>stageOf(x)==="current")} 份受理中 · ${nonempty(rows,x=>stageOf(x)==="upcoming")} 份即将开放${rows.some(x=>x.early)?" · "+nonempty(rows,x=>stageOf(x)==="register")+" 份先登记":""}</span>
       ${button("pending","待核实 "+nonempty(rows,x=>x.bucket==="pending")+" 份 "+icon("next"),"text")}
       ${button("past","已截止 "+nonempty(rows,x=>x.bucket==="past")+" 份 "+icon("next"),"text")}</div>`;
    }
    function groupHub(){
      const matchesArea=scoped(),key=index.level;
      const body=levels[key].paths.map(child=>{
        const set=matchesArea.filter(x=>x.branch===child);
        if(!set.length && (child==="otherlab"||index.area||field))return "";
        return button(child+locKey(),`<span><b>${names[child]}</b><small>${pathway[child]}</small></span><span class="num">${hint(set,true)}</span>${icon("next")}`,"hubPath")
      }).join("");
      const links=sources.filter(s=>index.area?geography[index.area]===s.region&&["province","city"].includes(s.kind):key==="national"?s.kind==="nation":key==="labs"?s.kind==="lab":s.kind==="province"||s.kind==="city");
      const switcher=key==="local"?regionGrid():"";
      const sourcesForArea=`<div class="links official">${links.map(s=>link(s.url,s.name)+(s.ok?"":'<small class="caution">本次未读到</small>')).join("")}</div>`;
      const directories=links.length>5?`<details class="officialBox"><summary>查看 ${links.length} 个官方目录</summary>${sourcesForArea}</details>`:
        `<div class="officialBox"><h4>官方目录</h4>${sourcesForArea}</div>`;
      return `<section class="block tree"><header><h3>${icon(levels[key].icon)}${key==="local"?"按地区找项目":levels[key].label}</h3>
        <span>${index.area?"当前地区 · "+geography[index.area]:levels[key].hint}</span></header>
        ${switcher}${!index.area&&key==="local"?'<h4>也可以按项目类型找</h4>':""}
        ${body||'<p class="muted">当前选择下还没有核实的申报通知，可打开下方官方目录查看。</p>'}
        ${directories}</section>`;
    }
    function compare(a,b){
      const key=x=>x.deadline||"9999";
      if(order==="latest")return (b.date||"").localeCompare(a.date||"");
      if(a.bucket==="past"&&b.bucket==="past")return key(b).localeCompare(key(a));
      if(order==="soon"&&a.campus&&!b.campus)return -1;
      if(order==="soon"&&b.campus&&!a.campus)return 1;
      return key(a).localeCompare(key(b));
    }
    function timePanel(r){
      const show=r.cutoff&&!r.needs_check,body=show?`<strong>${html(dateText(r.cutoff))}${r.cutoffBefore?" 前":""}${r.clock?`<small>${html(r.clock)}</small>`:""}</strong>`:"";
      const title=r.phase==="pending"?"请核实截止时间":r.early?registrationLabel(r.campus.registration)[1]:r.before?"校内收件截止":r.rolling?"常年受理":r.exclusive?"须提前提交":whenLabel(r.what);
      const small=r.phase==="pending"?(r.needs_check?"本次未核实":"请查原文与附件"):
         r.rolling?"未设统一截止日":r.phase==="past"?"仅供回看":r.phase==="consult"?"前期登记已过":
         r.cutoffBefore?"不含当日":r.phase==="later"?dayText(r.start)+"开放":!r.clock?"未列具体时刻":r.phase==="pre"?"已换算为北京时间":r.wait===0?"今天截止":r.wait===1?"明天截止":r.wait<=7?"还剩 "+r.wait+" 天":"北京时间";
      const contrast=r.before||r.early?`<button class="schoolCompare" data-cmp="${r.id}">${r.early?"校内收件 "+(r.campus.due?html(printed(r.campus,dateText)):"待查")+"<br>":""}${r.level==="local"?"省系统":"国家系统"} ${html(printed(r,dateText))} ${icon("next")}</button>`:
        `<button class="schoolCompare" data-cmp="${r.id}">${unit||!r.schools?"本校时间待查":"对照 "+Object.keys(r.schools).length+" 所学校的时间"} ${icon("next")}</button>`;
      return `<div class="deadline ${r.soon?"urgent":r.phase}"><span>${html(title)}</span>${body}<small>${html(small)}</small>${contrast}</div>`;
    }
    function noteFor(r){
      if(r.staleRolling)return "这份通知曾列为常年受理。跨年度后是否继续受理，还需向主管部门核实。";
      if(r.note)return r.note;
      if(!r.due||r.needs_check)return "已找到正式通知，截止时间还需看原文。请核对受理日期、申请资格和学校的收件要求。";
      return r.level==="labs"?"从实验室原文中提取了截止日。请核对合作人、材料份数和递交方式。":"从原文的网上申报时间段中提取了日期。请核对所属方向、人员资格和单位推荐要求。";
    }
    function details(r){
      const schools=Object.entries(r.schools||{}), dates=[...(r.steps||[])];
      const describe=v=>v.desc+(v.exclusive?"（不含当日）":v.time?"":"，未列时刻");
      if(r.campus){
        const c=r.campus;
        if(c.registration)dates.push([printed(c.registration),c.title+" · "+describe(c.registration)+(r.missed?" · 已过":"")]);
        if(c.due)dates.push([printed(c),c.title+" · "+describe(c)+(elapsed(c,now)?" · 已过":"")]);
      }
      dates.sort((a,b)=>a[0].localeCompare(b[0],"en"));
      const cmp=`<section id="compare-${r.id}" class="compare" tabindex="-1"><h4>校内时间对照</h4>
        ${!r.campus&&(unit||!schools.length)?'<p>本校时间待查。请先向学院核实最早收件日，不宜按主管部门截止日安排个人提交。</p>':""}
        ${schools.length?'<p>点校名可在列表和日历中对照。学院可能更早收件。</p>':""}
        ${schools.map(([k,v])=>`<div class="school${unit===k?' selected':''}"><button type="button" aria-pressed="${unit===k}" data-unit="${html(k)}" data-id="${r.id}">${html(v.title)}</button>
          <div>${v.registration?`<p class="caution"><b>${html(printed(v.registration))}${elapsed(v.registration,now)?" · 已过":""}</b>　${html(describe(v.registration))}</p>`:""}
          <p>${v.due?`<b>${html(printed(v))}${elapsed(v,now)?" · 已过":""}</b>　${html(describe(v))}`:html(v.desc)}</p></div>${link(v.url,"校内原文")}
          ${v.earlier?`<p class="caution">${html(v.earlier)}</p>`:""}</div>`).join("")}
        ${inquiry(r)}</section>`;
      const info=r.reviewed?`<section><h4>谁可以报</h4><p>${html(r.rule)}</p><h4>经费与期限</h4><p>${html(r.money)}</p></section>`:
        `<section><h4>先核对这几项</h4><p>${html(pathway[r.branch])} 本条来自公开目录，具体资格和金额请查原文。</p></section>`;
      const steps=dates.length&&!r.needs_check&&!r.staleRolling?`<ol>${dates.map(([dt,what])=>`<li><b>${html(dt)}</b>${html(what)}</li>`).join("")}</ol>`:"<p>尚未核实提交时间，未计入申报日历。</p>";
      return `<div class="detailBody"><div class="columns">${info}<section><h4>提交时间</h4>${steps}</section></div>
        ${cmp}${r.action?`<div class="advice"><h4>慢老师建议</h4><p>${html(r.action)}</p></div>`:""}
        <p class="fieldTrail">${r.reviewed?"相关方向":"按标题初筛"}　${fieldsOf(r).map(k=>html(disciplines[k])).join(" · ")}</p>
        <div class="links">${link(r.url,"查看正式通知")}${(r.other||[]).map(([label,url])=>link(url,label)).join("")}</div>
        <p class="fine">${r.reviewed?"整理于 "+html(r.reviewed):r.window_checked&&!r.needs_check?"时间由原文自动提取，核对日 "+html(stamp(r.window_checked).slice(0,10)):"目录收录，时间待核"}。具体资格、限项和材料以主管部门最新通知及本单位要求为准。</p></div>`;
    }
    function card(r){
      const opened=expanded.has(r.id),saved=bookmarks.has(r.id),label=html(r.title);
      const stampText=(r.date?html(r.date)+" 发布":"未列发布日期");
      const warn=firstNotice(r)||(r.phase==="past"&&r.before&&!elapsed(r,now)?"主管部门的系统可能仍开着，本校收件期已过。请先问科研处。":"");
      const source=sources.find(x=>x.id===r.source);
      const old=source&&!source.ok?`<p class="caution">该来源本次未更新。上次读取于 ${html(stamp(source.last_success))}。</p>`:"";
      return `<article class="notice" id="p-${r.id}" tabindex="-1">
        <div class="meta"><span class="state ${r.bucket}">${r.soon&&r.phase==="open"?"临近截止":html(r.status)}</span>
        <span class="year">${html([r.region,r.year].filter(Boolean).join(" · ")||names[r.branch])}</span>
        <button class="star" data-star="${r.id}" aria-pressed="${saved}" aria-label="${saved?"取消关注":"关注"}${label}" title="${saved?"取消关注":"关注项目"}">${icon("flag")}</button></div>
        <div class="upper"><div><h3><button data-show="${r.id}" aria-expanded="${opened}" aria-controls="extra-${r.id}">${label}</button></h3><p>${html(noteFor(r))}</p></div>${timePanel(r)}</div>
        ${warn?`<p class="warn">${html(warn)}</p>`:""}${old}
        <div class="bottom"><span>${html(r.org)} · ${stampText}</span><div class="actions">
        <button data-show="${r.id}" aria-expanded="${opened}" aria-controls="extra-${r.id}">${opened?"收起详情":"申报条件"} ${icon("down")}</button>
        ${link(r.url,"官方原文")}</div></div>
        <div id="extra-${r.id}"${opened?"":" hidden"}>${details(r)}</div></article>`;
    }
    function branchPage(){
      const s=scoped();
      const options=[["register","先登记"],["current","受理中"],["upcoming","即将开放"],["pending","待核实"],["past","已截止"]];
      const valid=options.filter(([status])=>s.some(x=>stageOf(x)===status));
      if(!valid.some(([status])=>status===phase))phase=valid[0]?.[0]||"current";
      const rows2=s.filter(x=>stageOf(x)===phase).sort(compare);
      const siblings=levels[index.level].paths.filter(b=>b===index.branch||rows.some(x=>x.branch===b&&(!index.area||x.region===geography[index.area])));
      return `<div class="sidegrid"><section class="listing"><div class="filter">
        <div class="siblings">${siblings.map(b=>button(b+locKey(),names[b],"sibling",index.branch===b)).join("")}</div>
        <div class="choose"><div class="states">${valid.map(([k,label])=>`<button type="button" data-phase="${k}" aria-pressed="${k===phase}">${label} <b>${nonempty(s,x=>stageOf(x)===k)}</b></button>`).join("")}</div>
          ${makeSelect("order","通知排序",[["soon",unit?"优先看本校":"临近截止优先"],...(unit?[["date","按截止时间"]]:[]),["latest","按发布日期"]],order)}</div>
        ${phase==="past"?'<p class="fine">已过相应截止时间，仅作往期参考。</p>':phase==="pending"?'<p class="fine">请先向发布方或本校核实，不计入未截止数量。</p>':""}
        </div>${rows2.map(card).join("")||empty("当前没有匹配的通知。",!!q)}</section>
        <aside>${campusPanel()}<section class="block tip"><h3>${icon("info")}先核对什么</h3><p>${html(pathway[index.branch])}</p>${button("calendar","查看申报日历 "+icon("next"),"text")}</section></aside></div>`;
    }
    function campusText(r){
      if(r.campus){
        const reg=r.campus.registration;
        const first=reg?" · "+printed(reg,dateText)+" "+registrationLabel(reg)[1]+(r.missed?"（已过）":""):"";
        return r.campus.title+first+" · 校内收件 "+(r.campus.due?printed(r.campus,dateText):"待查");
      }
      const n=Object.keys(r.schools||{}).length;
      return !unit&&n?"可对照 "+n+" 所学校的校内安排":"本校时间待查";
    }
    function resultRow(r){
      const why=r.hit?`<small class="hit">${html(r.hit.reason)}</small>`:"";
      const cutoff=r.cutoff&&!r.needs_check&&!r.campus?printed(r,dateText):"";
      return `<button type="button" class="linkRow" data-open="${r.id}">
        <span><b>${html(r.title)}</b>${why}
          <small class="${r.campus?"ownTime":"checkTime"}">${html(campusText(r))}</small></span>
        <span class="${r.bucket}"><b>${html(r.status)}</b>${cutoff?" · "+html(cutoff):""}</span>${icon("next")}</button>`;
    }
    function searchPage(set){
      const plan=planQuery(q);
      const split=plan.split&&!strict;
      const words=split?plan.terms:plan.words;
      const subject=words.length>1?"同时含“"+words.join("”和“")+"”":"“"+q.trim()+"”";
      const switcher=plan.split?`<button type="button" data-split>${strict?"分开搜 "+html(plan.terms.join(" + ")):"只搜连写原词"}</button>`:"";
      const stages=["open","register","pre","rolling","later","consult","pending","past"];
      const ordered=[...set].sort((a,b)=>stages.indexOf(a.phase)-stages.indexOf(b.phase));
      const summary=[...new Set(ordered.map(r=>r.status))].map(s=>nonempty(set,r=>r.status===s)+" 份"+s).join(" · ");
      const outside=field?searchRows(items,q,strict).length-set.length:0;
      const extra=outside?`<button class="text" type="button" data-field-reset>清除学科限制，另看 ${outside} 份</button>`:"";
      const prompt=`<div class="queryNote"><div><b>${field?"所选学科的项目":"全部科研项目"} · ${html(subject)}</b>
        <p>${summary||"未找到匹配的项目"}${split&&set.length?"。相关词仅供初筛，请核对申报条件。":""}</p></div>
        <div>${extra}${switcher}<button type="button" data-unquery>清除搜索</button></div></div>`;
      if(!set.length){
        return prompt+`<p class="searchTip">${outside?"可扩大搜索范围，关键词将保留。":
          strict&&plan.split?"可分开搜索上面的词，所有词都要匹配。":"可以试试项目简称，或用空格隔开多个关键词。"}</p>`;
      }
      const groups=[["current","未截止"],["pending","需先核实"],["past","已截止，仅供回看"]];
      return prompt+`<section class="block projectHits">${groups.map(([key,label])=>{
        const part=set.filter(r=>r.bucket===key).sort((a,b)=>Number(b.hit.exact)-Number(a.hit.exact)||compare(a,b));
        if(!part.length)return "";
        return `<section class="group ${key}"><h3>${label} <small>${part.length} 份</small></h3>${part.map(resultRow).join("")}</section>`;
      }).join("")}</section>`;
    }
    function grouped(set,desc=""){
      if(!set.length)return empty(q?"没有找到对应的项目、单位或方向。":index.special==="watch"?"还没有关注项目。点通知右上角的书签后，会在这里看到它。":"目前没有相应的通知。",!!q);
      return `<section class="block grouped"><p class="legend">${html(desc)}共 ${set.length} 份通知</p>
       ${Object.entries(levels).map(([k,tier])=>{
         const group=set.filter(x=>x.level===k);
         if(!group.length)return "";
         return `<section class="group"><h3>${icon(tier.icon)}${tier.label} <small>${group.length} 份</small></h3>
         ${tier.paths.map(branch=>{
           const part=group.filter(x=>x.branch===branch);
           return part.length?`<h4>${names[branch]}</h4>${part.sort((a,b)=>a.bucket.localeCompare(b.bucket,"en")||compare(a,b)).map(resultRow).join("")}`:"";
         }).join("")}</section>`
       }).join("")}</section>`;
    }

    function calendar(){
      const events=monthEvents(rows), first=new Date(today+"T00:00:00Z");
      first.setUTCDate(1);first.setUTCMonth(first.getUTCMonth()+monthDelta);
      const year=first.getUTCFullYear(),month=first.getUTCMonth()+1,ym=year+"-"+pad(month);
      const last=new Date(Date.UTC(year,month,0)).getUTCDate();
      const monthList=events.filter(e=>e.day.startsWith(ym));
      const canLimit=monthDelta===0&&monthList.some(e=>e.day<today);
      const listing=chosenDay?monthList.filter(e=>e.day===chosenDay):
        canLimit&&!whole?monthList.filter(e=>e.day>=today):monthList;
      const toggle=chosenDay||canLimit&&!whole?"查看整月":canLimit?"从今天看":"";
      let days="<i></i>".repeat((first.getUTCDay()+6)%7);
      for(let n=1;n<=last;n++){
        const d=ym+"-"+pad(n), hits=monthList.filter(x=>x.day===d);
        const cls=(d===today?" today":"")+(hits.every(x=>x.type==="start")?" start":hits.every(x=>x.type==="recommend")?" recommend":" due");
        const labels=hits.map(x=>x.short+" "+x.action).join("，");
        days+=hits.length?`<button class="${cls}" data-day="${d}" aria-label="${dayText(d)}，${html(labels)}" aria-pressed="${d===chosenDay}">${n}</button>`:`<i class="${d===today?"today":""}">${n}</i>`;
      }
      let previous="";
      const timeline=listing.map(e=>{
        const newTime=e.day!==previous;previous=e.day;
        const expired=elapsed({...e,due:e.day},now);
        return `${newTime?`<h4>${dayText(e.day)}</h4>`:""}<button class="event ${e.type}" data-open="${e.id}">
           <time>${html(e.exclusive?Number(e.day.slice(-2))+" 日前":e.time||"未列时刻")}</time><span><b>${html(e.short)}</b><small>${names[e.branch]} · ${html(e.action)}${expired?" · 已过":""}</small></span>${icon("next")}</button>`;
      }).join("");
      return `<section class="calendar"><div><section class="block month"><header>
        <button type="button" data-month="-1" aria-label="上一个月" ${monthDelta<=-12?"disabled":""}>${icon("next","flip")}</button>
        <h3>${year} 年 ${month} 月</h3>
        <button type="button" data-month="1" aria-label="下一个月" ${monthDelta>=12?"disabled":""}>${icon("next")}</button>
        </header><div class="week">${Array.from("一二三四五六日",x=>"<span>"+x+"</span>").join("")}</div>
        <div class="days">${days}</div>
        <p class="key"><span>提交</span><span>开始</span><span>推荐</span></p><button type="button" class="text" data-thismonth>回到本月</button></section>
        ${campusPanel(listing)}</div>
        <section class="block agenda"><header><h3>${chosenDay?"所选日期":canLimit&&!whole?"本月接下来":"当月安排"} <small>${listing.length} 项</small></h3>${toggle?`<button type="button" class="text" data-clearday>${toggle}</button>`:""}</header>
        <p class="fine">以下均为北京时间。请按学校或个人的截止日安排，别等到单位推荐的最后一天。</p>
        ${timeline||'<p class="muted">这段时间暂时没有已核实的安排。</p>'}</section></section>`
    }
    function fieldHelp(){
      const offer=field!=="general"&&field!=="unknown";
      return `<div><b>${html(disciplines[field])}</b> · 全站 ${rows.length} 份通知
        <span>按研究方向初筛，申请范围请查原文。</span></div>
        ${offer?`<label><input type="checkbox" id="broad"${broad?" checked":""}>同时看综合项目</label>`:""}
        <button type="button" class="text" data-field-reset>清除学科</button>`;
    }
    function resetField(k,include=false,focus="#field"){
      field=Object.hasOwn(disciplines,k)?k:"";broad=include;
      memory.field=field;memory.broad=broad;
      $("#field").value=field;
      phase="";chosenDay="";render();$(focus)?.focus({preventScroll:true});
      $("#announce").textContent=(disciplines[field]||"全部学科")+"，共 "+rows.length+" 份通知";
    }
    function render(){
      refreshTime();
      const deep=index.level||index.special;
      const search=q.trim();
      const found=search?searchRows(rows,q,strict):[];
      $("#school").value=unit;
      const schoolText=search&&!found.length&&unit!=="other"?"":schoolHint(search?found:rows);
      // Surface useful hits first when no project matches. Long lists get a compact switch above.
      const above=!!search&&(!found.length||found.length>5);
      $("#beforeResults").name=above?"other-results":"";
      $("#afterResults").name=above?"":"other-results";
      $("#schoolHelp").hidden=!schoolText;
      $("#schoolHelp").innerHTML=schoolText;
      const wasHeld=data.calls_held||!checked||!Number.isFinite(Date.parse(checked))||Date.parse(now.replace(" ","T")+":00+08:00")-Date.parse(checked)>86400000;
      const failures=sources.filter(s=>!s.ok);
      const failedNames=failures.slice(0,2).map(s=>s.name).join("、");
      const affected=failedNames+(failures.length>2?"等 "+failures.length+" 个目录":"");
      const note=wasHeld?"目录尚未完成最新核对，请以官网为准。":failures.length?affected+"本次未更新，请到页末查看来源与上次成功时间。":"";
      $("#alert").textContent=note;$("#alert").hidden=!note;
      $("#watchCount").textContent=nonempty(rows,x=>bookmarks.has(x.id));
      $("#fieldHelp").hidden=!field;
      $("#fieldHelp").innerHTML=field?fieldHelp():"";
      $("#watch").setAttribute("aria-pressed",String(index.special==="watch"&&!search));
      $("#cal").setAttribute("aria-pressed",String(index.special==="calendar"&&!search));
      $("#markInfo").hidden=persist;
      $("#markInfo").textContent=persist?"":"浏览器未允许保存关注记录。本次关闭页面后会失效。";
      $("#where").innerHTML=deep&&!search?crumbs():"";
      $("#where").hidden=!deep||!!search;
      if(memory.lastQuery&&!search&&index.branch)$("#where").insertAdjacentHTML("beforeend",`<button type="button" class="text backQuery" data-back-query>返回“${html(memory.lastQuery.slice(0,40))}”的搜索结果</button>`);
      $("#tagline").textContent=(settings.at?"固定样稿 · ":"目录核对 ")+stamp(checked)+"（北京时间）";
      let result;
      if(search){
        result=searchPage(found);
        $("#announce").textContent="项目申报找到 "+found.length+" 份通知";
      }else if(index.special==="calendar")result=calendar();
      else if(index.special==="week")result=grouped(rows.filter(x=>x.soon),"按校内或申报截止日计算，");
      else if(index.special==="watch")result=grouped(rows.filter(x=>bookmarks.has(x.id)),"关注只保存在当前浏览器，");
      else if(index.special)result=grouped(rows.filter(x=>x.bucket===index.special),index.special==="past"?"仅作往期参考，":"请先核对原文或学校通知，");
      else if(index.branch)result=branchPage();
      else if(index.level)result=groupHub();
      else result=home();
      $("#view").innerHTML=result;
      if(!$("#inventory").hasChildNodes())$("#inventory").innerHTML=sourceDetails();
      settings.onQuery?.(q,found.length);
      memory.views.set(selection,{monthDelta,chosenDay,whole,q,strict,phase,order,expanded});
      if(memory.views.size>50)memory.views.delete(memory.views.keys().next().value);
    }
    pane.innerHTML=`${symbols}<div class="container">
      <div class="mast"><div class="titleBlock"><h2 id="title" tabindex="-1">${button("","项目申报","homeButton")}</h2><p id="tagline"></p></div>
      <div class="tools"><label class="search">${icon("search")}<input type="search" id="q" placeholder="搜项目、方向或学校" aria-label="搜索项目、方向或学校" maxlength="80" autocomplete="off"></label>
        ${makeSelect("field","按研究方向筛选",fieldOptions,field,"fields")}
        ${schoolPicker()}
        <button type="button" class="tool" id="cal" data-go="calendar">${icon("calendar")}申报日历</button>
        <button type="button" class="tool" id="watch" data-go="watch">${icon("flag")}我的关注 <b id="watchCount"></b></button></div>
      </div>
      <p class="warn" id="alert" role="status" hidden></p>
      <p class="warn" id="markInfo" role="status" hidden></p>
      <div id="fieldHelp" class="fieldHelp" hidden></div>
      <slot id="beforeResults"></slot><div id="schoolHelp" hidden></div>
      <div id="where" hidden></div><div id="view"></div><slot id="afterResults" name="other-results"></slot><div id="inventory"></div>
      <span class="assist" id="announce" role="status"></span></div>`;
    function changeSchool(key,id){
      const fromOwn=unit&&q.trim()===unitList.get(unit);
      unit=unitList.has(key)||key==="other"?key:"";schoolFor.set(host,unit);if(!unit&&order==="date")order="soon";
      if(fromOwn)q=$("#q").value=unitList.get(unit)||"";
      refreshTime();
      const match=rows.find(r=>r.id===id)||scoped().find(r=>r.id===position&&expanded.has(r.id))||scoped().find(r=>expanded.has(r.id))||scoped().find(r=>r.campus&&r.branch===index.branch);
      if(id)position=id;
      if(match){phase=stageOf(match);expanded.add(match.id)}
      render();
      if(id)$("#p-"+id)?.scrollIntoView({block:"start"});
      else $("#school")?.focus({preventScroll:true});
    }
    $("#q").value=q;
    pane.oninput=e=>{
      if(e.target.id==="q"){
        q=e.target.value;strict=false;memory.lastQuery="";render();
        if(!q.trim())$("#announce").textContent="恢复列表";
      }
    };
    pane.onchange=e=>{
      if(e.target.id==="region")go("local"+(e.target.value?"."+e.target.value:""));
      if(e.target.id==="field")resetField(e.target.value);
      if(e.target.id==="broad")resetField(field,e.target.checked,"#broad");
      if(e.target.id==="school")changeSchool(e.target.value);
      if(e.target.id==="order"){order=e.target.value;render();$("#order")?.focus({preventScroll:true})}
    };
    pane.onclick=e=>{
      const b=e.target.closest("button");if(!b||b.disabled)return;
      const a=b.dataset;refreshTime();
      if(a.fieldReset!==undefined){resetField("");return}
      if(a.go!==undefined){go(a.go===selection&&["watch","calendar"].includes(a.go)?"":a.go);return}
      if(a.open){jump(a.open);return}
      if(a.backQuery!==undefined){q=$("#q").value=memory.lastQuery;strict=memory.lastStrict;memory.lastQuery="";render();$("#q").focus();return}
      if(a.split!==undefined){strict=!strict;render();$("[data-split]")?.focus({preventScroll:true});return}
      if(a.schoolFocus!==undefined){$("#school").focus();return}
      if(a.own!==undefined){q=$("#q").value=unitList.get(unit)||"";strict=false;memory.lastQuery="";render();$("#q").focus();return}
      if(a.copyQuestion!==undefined){
        const p=b.parentElement.querySelector("p"),label=b.nextElementSibling;
        const fallback=()=>{
          const range=document.createRange();range.selectNodeContents(p);
          const sel=window.getSelection();sel?.removeAllRanges();sel?.addRange(range);
          label.textContent="请手动复制上面的文字。";
        };
        try{navigator.clipboard.writeText(p.textContent).then(()=>{label.textContent="已复制，可以粘贴给科研秘书。"},fallback)}catch{fallback()}
        return;
      }
      if(a.unschool!==undefined){changeSchool("");return}
      if(a.unit){changeSchool(a.unit,a.id);return}
      if(a.unquery!==undefined){q=$("#q").value="";strict=false;memory.lastQuery="";render();$("#q").focus();return}
      if(a.phase){phase=a.phase;render();$('[data-phase="'+phase+'"]')?.focus({preventScroll:true});return}
      if(a.month||a.day||a.clearday!==undefined||a.thismonth!==undefined){
        if(a.month)monthDelta=Math.min(12,Math.max(-12,monthDelta+Number(a.month)));
        if(a.thismonth!==undefined)monthDelta=0;
        if(a.clearday!==undefined)whole=chosenDay?true:!whole;
        if(a.thismonth!==undefined||a.month)whole=false;
        chosenDay=a.day&&a.day!==chosenDay?a.day:"";
        render();
        const next=a.month?'[data-month="'+a.month+'"]':a.day?'[data-day="'+a.day+'"]':a.clearday!==undefined&&$('[data-clearday]')?'[data-clearday]':'[data-thismonth]';
        $(next)?.focus({preventScroll:true});
        if(a.day&&host.clientWidth<760)$(".agenda")?.scrollIntoView({block:"start"});
        return;
      }
      if(a.star){
        const id=a.star;
        if(bookmarks.has(id))bookmarks.delete(id);else bookmarks.add(id);
        try{localStorage.setItem(storeKey,JSON.stringify([...bookmarks]))}catch{persist=false}
        render();$('[data-star="'+id+'"]')?.focus({preventScroll:true});
        $("#announce").textContent=bookmarks.has(id)?"已关注这个项目":"已取消关注";
        return;
      }
      if(a.show||a.cmp){
        const id=a.show||a.cmp,open=!!a.cmp||!expanded.has(id);
        if(open)expanded.add(id);else expanded.delete(id);
        position=open?id:"";
        const panel=$(".unitBox");
        if(panel)panel.outerHTML=campusPanel();
        const block=$("#extra-"+id);block.hidden=!open;
        pane.querySelectorAll('[data-show="'+id+'"]').forEach(el=>{
          el.setAttribute("aria-expanded",String(open));
          if(el.closest(".actions"))el.innerHTML=(open?"收起详情":"申报条件")+" "+icon("down");
        });
        if(a.cmp){
          const target=$("#compare-"+id);target?.focus({preventScroll:true});target?.scrollIntoView({block:"center"});
        }else if(open && block.getBoundingClientRect().bottom>innerHeight){
          ($("#p-"+id))?.scrollIntoView({block:"start"});
        }
      }
    };
    render();
  }
  const api={draw,policyItems,levels,parent,approved,monthEvents,campusForPanel,routed,classify,stageOf,ymd,matches,searchRows,planQuery,fieldsOf,byField,geography,disciplines};
  if(typeof module!=="undefined"&&module.exports)module.exports=api;
  else global.RadarFunding=api;
})(globalThis);
