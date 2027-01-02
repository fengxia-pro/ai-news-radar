const $=s=>document.querySelector(s), paths={
home:'M3 10l9-7 9 7v11h-6v-7H9v7H3z',book:'M12 6Q8 3 2 5v15q6-2 10 1 4-3 10-1V5q-6-2-10 1v15',grant:'M2 9l10-6 10 6H2zm3 3v6m5-6v6m4-6v6m5-6v6M2 21h20',save:'M5 3h14v18l-7-5-7 5z',grid:'M3 3h7v7H3zM14 3h7v7h-7zM3 14h7v7H3zM14 14h7v7h-7z',refresh:'M20 11a8 8 0 1 0-2 7M20 4v7h-7',help:'M12 3v12m-5-5 5 5 5-5M3 15v6h18v-6',search:'M17 10a7 7 0 1 1-14 0 7 7 0 0 1 14 0m-2 5 6 6'};
const icon=k=>'<svg aria-hidden="true" viewBox="0 0 24 24"><path d="'+paths[k]+'"/></svg>';
for(const k of ['refresh','help','glass'])$('#'+k).innerHTML=icon(k==='glass'?'search':k);
const titles=['今日资讯','全球学者的 AI 科研实践','选题与政策','模型评分','慢教授的科研江湖','GitHub 项目','我的收藏','高校教师书架','科研基本功','项目申报'],files=['latest-24h','research-ai-weekly','latest-grants-24h','model-scores','latest-slow-professor-7d','github-projects',null,null,null,'latest-grants-24h'];
const esc=x=>String(x??'').replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;');
const link=x=>RadarReader.link(x.url)?'<a target="_blank" rel="noopener noreferrer" href="'+esc(x.url)+'">':'<a>';
const date=x=>x?new Date(x).toLocaleString('zh-CN',{month:'numeric',day:'numeric',hour:'2-digit',minute:'2-digit',hour12:false}):'';
const title=x=>x.title_zh||x.title,source=x=>RadarReader.source(x.journal||x.source||x.site_name);
let generatedAt="",cachedView=false;
function original(x){
 const text=x.title_en||"";
 if(!text||!x.title_zh||text===x.title_zh)return "";
 return '<details class="original-title"><summary>英文原题</summary><p lang="en">'+esc(text)+'</p></details>';
}
function mobileTime(x){
 if(x.site_id==='wechat_slow_professor'&&x.published_at&&Number.isFinite(Date.parse(x.published_at))){
  return new Intl.DateTimeFormat('zh-CN',{timeZone:'Asia/Shanghai',month:'2-digit',day:'2-digit',hour:'2-digit',minute:'2-digit',hourCycle:'h23'}).format(new Date(x.published_at))
 }
 if(x.retained_at)return "上次收录 "+date(x.retained_at);
 if(tab===2&&RadarMeetings.isMeeting(x))return RadarMeetings.localDate(x);
 if(tab===0)return RadarReader.when(x,generatedAt,date);
 return x.published_date||x.date_label||x.grant_date_label&&!x.published_at&&x.grant_date_label||date(x.published_at)
}
function showOfflineTime(response,v,rows){
 const place=$('#feature .stamp');if(!place)return;
 const info=document.createElement("span");
 info.textContent=RadarReader.timeSummary(rows,generatedAt);
 place.append(info);
 const when=response.headers.get("X-Radar-Saved");
 const label=document.createElement("span");
 place.append(label);
 shellReady.then(ok=>{
   if(v!==version)return;
   const done=!!(ok&&when);
   label.className=done?"storage-ready":"storage-error";
   label.textContent=done?"本机保存于 "+date(when)+" · 离线可读":navigator.onLine?"离线保存暂不可用，请保持联网。":"正在阅读本机旧版。";
 });
}
const routes=['hot','research_ai','grant_policy','model_scores','slow_professor','github_projects','saved','grant_books','craft','projects'];
const startTab=routes.indexOf('projects');
let tab=startTab,limit=15,version=0,items=[],filtered=[],saved=[],promptEvent;
// The reader may return from another section via the back/forward cache.
// Always read current storage, not a potentially superseded storage event value.
function syncSaved(redraw=true){
 let rows;
 try{rows=JSON.parse(localStorage.getItem('radarSaved')??'[]')}catch{return false}
 if(!Array.isArray(rows))return false;
 const valid=rows.filter(x=>x&&typeof x==="object"&&(x.title||x.title_zh||x.issue));
 if(JSON.stringify(valid)!==JSON.stringify(saved)){
  saved=valid;
  if(redraw&&!pending){
   if(tab===6){items=savedItems();draw()}
   else for(const b of document.querySelectorAll('.save[data-i]')){
    const x=filtered[+b.dataset.i];
    if(x)setSavedState(b,saved.some(y=>key(y)===key(x)));
   }
  }
 }
 // Keep readable entries available, but never silently drop unrecognized records on write.
 return valid.length===rows.length;
}
function setSavedState(b,on){
 b.classList.toggle('on',on);b.setAttribute('aria-pressed',String(on));b.setAttribute('aria-label',on?'取消收藏':'收藏');
}
function savedReady(){
 if(syncSaved())return true;
 $('#notice').textContent='无法完整读取本机收藏，本次未改动。';
 return false;
}
syncSaved(false);
let periodicals={items:[]};
function key(x){
 const n=globalThis.RadarWeekly?.isIssue(x)&&RadarWeekly.number(x);
 return n?'bestblogs-'+n:x.id||x.url;
}
let category='';
const cats={'':'全部',research_paper:'研究',model_release:'模型',agent_workflow:'智能体',developer_tool:'开发'};
let projectPath='';
let meetingsOnly=false,meetingSources=[];
let practiceId='weekly',shelfId='douban',shelfTopic='featured',craftFacet='',craftData,week,archive,ratings,notes,scores,pending=false;
const relatedFiles={craft:"research-craft",essays:files[4],grants:files[9],practice:files[1],
 archive:"research-ai-practice",shelf:"book-ratings",books:"grant-books"};
const relatedFeeds=new Map();
let compactResults=false;
const relatedSearch=globalThis.RadarRelated?.create({
 journals:{
  path:"../journals/index.html?view=mobile&v=journals-20261221b",
  async load(){
   // The independent journal shelf lives outside the offline reader's data allowlist.
   const response=await fetch("../journals/articles.json?v=journals-20261221b",{cache:"no-cache",signal:AbortSignal.timeout?.(10000)});
   if(!response.ok)throw Error("Journal selection unavailable");
   const data=await response.json();
   if(!Array.isArray(data?.items))throw Error("Invalid journal selection");
   return data;
  }
 },
 load(key,retry){
  if(retry)relatedFeeds.delete(key);
  if(!relatedFeeds.has(key)){
   const url="../data/"+relatedFiles[key]+".json";
   const request=key==="shelf"?TeacherShelf.load(url):RadarPractice.fetchData(url);
   relatedFeeds.set(key,request);
   request.catch(()=>{if(relatedFeeds.get(key)===request)relatedFeeds.delete(key)});
  }
  return relatedFeeds.get(key);
 },
 open(section,facet,q){
  const hash="#"+section+(facet?"/"+facet:"");
  relatedSearch.remember(hash,q);history.pushState(null,"",hash);
  openRoute(true);
 },
 clear(){
  $("#query").value="";$("#query").dispatchEvent(new Event("input"));$("#query").focus();
 }
});
function currentRoute(push=false) {
 const facet=tab===9?projectPath:tab===2&&meetingsOnly?'conference':tab===1&&practiceId!=='weekly'?practiceId:tab===7?TeacherShelf.facet(shelfId,shelfTopic):tab===8?craftFacet:'';
 const hash='#'+routes[tab]+(facet?'/'+facet:'');
 if(hash!==location.hash)history[push?'pushState':'replaceState'](null,'',hash);
 desktopLink();
}
function desktopLink(){
 const link=$('dialog a');
 const section=[7,8,9].includes(tab)||tab===2&&meetingsOnly?location.hash:'';
 if(link)link.setAttribute('href','../?desktop=1'+section);
}
function openRoute(jump=false){
 const [section,facet]=location.hash.slice(1).split('/');
 const selected=routes.indexOf(section);
 const t=selected<0?startTab:selected;
 projectPath=t===9&&/^[a-z.]+$/.test(facet||'')?facet:'';
 meetingsOnly=t===2&&facet==='conference';
 practiceId=['notes','reports'].includes(facet)?facet:'weekly';
 const shelf=globalThis.TeacherShelf?.route?.(t===7?facet:'');
 shelfId=shelf?.view||'douban';shelfTopic=shelf?.topic||'';
 craftFacet=t===8&&/^[a-z.]+$/.test(facet||'')?facet:'';
 compactResults=jump;
 const query=relatedSearch?.recall(location.hash);
 load(t,true,null,0,query||undefined).then(()=>{
  if(jump&&tab===t){
   const node=t===9?$("#projectHub"):$(".tools");
   node.scrollIntoView({block:"start"});
  }
 });
 if(selected<0)currentRoute();else desktopLink();
}
function saveButton(x,i){
 const btn=document.createElement('button'),on=saved.some(y=>key(y)===key(x));
 btn.className='save'+(on?' on':'');btn.type='button';btn.setAttribute('aria-pressed',String(on));
 btn.setAttribute('aria-label',on?'取消收藏':'收藏');btn.dataset.i=i;btn.innerHTML=icon('save');
 return btn;
}
function visual(path,alt) {
 const a=document.createElement('a');a.className='mobile-funding-visual';
 a.href=path;a.target='_blank';a.rel='noopener noreferrer';
 const img=document.createElement('img');img.src=path;img.alt=alt;img.decoding='auto';img.fetchPriority='high';
 const label=document.createElement('span');label.textContent='查看完整原图 ↗';a.append(img,label);return a;
}
function fundingVisual(){
 const original='../assets/images/grant-policy-research-path-light-20260701.png',pine='../assets/images/grant-policy-research-path-pine-20261216.png';
 const box=document.createElement('figure');box.className='mobile-funding-visual';box.style.marginInline='0';
 const zoom=visual(pine,'如何找寻科学问题？要明白国家研究方向从哪儿来。从顶层设计、酝酿阶段、指南公开发布到成果发布。');
 zoom.className='funding-zoom';zoom.querySelector('span').remove();
 const img=zoom.querySelector('img');img.width=1678;img.height=937;
 const caption=document.createElement('figcaption');caption.className='funding-caption';
 for(const [file,cls,label] of [[pine,'funding-enlarge','放大看图 ↗'],[original,'funding-original','查看完整原图 ↗']]){
  const a=document.createElement('a');a.className=cls;a.href=file;a.rel='noopener noreferrer';a.target='_blank';a.textContent=label;caption.append(a);
 }
 box.append(zoom,caption);return box;
}
function meetingFilters(){
 const bar=$('#chips');bar.replaceChildren();
 for(const [id,label,n] of [['all','全部',items.length],['conference',RadarMeetings.name,items.filter(RadarMeetings.isMeeting).length]]){
  const b=document.createElement('button');b.type='button';b.dataset.meetings=id;b.textContent=label+' '+n;bar.append(b);
 }
 selectMeetings(meetingsOnly);
}
function selectMeetings(enabled){
 meetingsOnly=enabled;
 document.querySelectorAll('[data-meetings]').forEach(b=>{
  const active=(b.dataset.meetings==='conference')===enabled;
  b.classList.toggle('on',active);b.setAttribute('aria-pressed',String(active));
 });
 RadarMeetings.render($('#meetingMobile'),enabled,items,meetingSources);
}
function mobileNote(x){
 const card=document.createElement('article');card.className='grant-book-card';
 const fields=[x.gate_decision,x.authors,x.publisher,x.published_date,x.isbn?'ISBN '+x.isbn:''].filter(Boolean);
 card.innerHTML='<div class="grant-book-card-head">'+esc(fields.join(' · '))+'</div><h3>'+esc(x.title)+'</h3><p class="grant-book-conclusion">'+esc((x.one_sentence_conclusion||'').replace(/^建议(?:先读局部|继续深读|暂不深读)[：:]\s*/,''))+'</p>';
 const details=document.createElement('details');details.className='shelf-fold';
 details.innerHTML='<summary>展开阅读建议</summary>';
 for(const [label,value] of [['适合谁',x.fit],['先读什么',x.first_reading_route],['阅读依据',x.evidence_boundary]]){
  if(value)details.insertAdjacentHTML('beforeend','<p><b>'+label+'</b>　'+esc(value)+'</p>');
 }
 if(x.deep_read_available&&x.deep_read_framework){
  for(const [k,label] of Object.entries({plain_logic:'核心逻辑',core_claim:'核心论点',logic_chain:'逻辑链',chapter_function_map:'章节安排',key_mechanisms:'关键机制',original_evidence:'原书证据',method_translation:'方法建议',inference_advice:'推断建议',reading_questions:'阅读问题'})){
   const v=x.deep_read_framework[k];
   if(v)details.insertAdjacentHTML('beforeend','<p><b>'+label+'</b>　'+esc(Array.isArray(v)?v.join('　'):v)+'</p>');
  }
 }
 if(x.source_url)details.insertAdjacentHTML('beforeend',link({url:x.source_url})+'查看书目来源 ↗</a>');
 card.append(details);return card;
}
function drawScores(q){
 const shown=(scores?.research_metrics||[]).filter(m=>[m.title,m.label,m.why,...m.items.map(x=>x.model)].join(' ').toLowerCase().includes(q));
 const list=$('#list');list.replaceChildren();filtered=[];
 $('#count').textContent=shown.length+' 个指标';
 $('#empty').hidden=!!shown.length;$('#empty').textContent=q?'没有匹配的模型或指标。':'指标暂不可用。';
 $('#readingVisual').hidden=!!q;
 for(const m of shown){
  const node=document.createElement('article');node.className='mobile-score-card';
  const day=stamp=>new Intl.DateTimeFormat('sv-SE',{timeZone:'Asia/Shanghai'}).format(new Date(stamp));
  const old=m.refresh_status?.ok===false;
  const failed=scores.refresh_status?.ok===false || Date.now()-Date.parse(m.generated_at)>36*3600000;
  const when=m.generated_at?day(m.generated_at):'日期待核';
  const note=old?'历史数据 · '+when+'（北京） · '+(m.refresh_status?.error||'原榜暂无同版成绩'):(failed?'上次采集 ':'采集于 ')+when+' · 北京时间';
  node.innerHTML='<small>'+esc(m.label)+'</small><h3>'+esc(m.title)+'</h3><p>'+esc(m.why)+'</p><p class="score-date'+(old||failed?' retained':'')+'">'+esc(note)+'</p>';
  for(const [index,item] of m.items.entries()){
   const record=scores.items.find(r=>r.id==='vellum-'+m.id+'-'+(index+1));
   const pos=m.items.findIndex(other=>other.score===item.score)+1;
   const row=document.createElement('div');row.className='m-score-row';
   row.innerHTML=link({url:item.source_url||m.source_url||scores.source_url})+pos+'. '+esc(item.model)+'</a><strong>'+esc(item.score)+'%</strong>';
   if(record)row.append(saveButton(record,filtered.push(record)-1));
   node.append(row);
  }
  list.append(node);
 }
}
function drawReader(q) {
 const list=$('#list');
 $('#more').hidden=true;$('#empty').hidden=true;
 if(tab===3){drawScores(q);return}
 if(tab===8){
  filtered=RadarCraft.draw(list,$('#count'),craftData,ratings,craftFacet,q,(facet,part)=>{
   craftFacet=facet;currentRoute(true);draw();RadarCraft.focus(list,part);
  },saveButton);
  return;
 }
 if(tab===7){
  TeacherShelf.draw(list,$('#count'),ratings,notes,shelfId,shelfTopic,q,mobileNote,(id,topic,focus)=>{
   shelfId=id;shelfTopic=topic;currentRoute(true);draw();list.querySelector(focus)?.focus({preventScroll:true});
  });return;
 }
 const rp=RadarPractice, series=rp.groups(week,archive,q);
 const active=series[practiceId];
 filtered=active||[];
 const note=document.createElement('p');note.className='practice-caption';note.textContent=rp.intro(practiceId,week,archive);
 list.replaceChildren(rp.navigation(series,practiceId,id=>{
  practiceId=id;currentRoute(true);draw();list.querySelector('[data-practice][aria-pressed=true]')?.focus({preventScroll:true});
 }),note);
 $('#count').textContent=active?active.length+' 篇':'暂不可用';
 if(!filtered.length){$('#empty').hidden=false;$('#empty').textContent=rp.emptyMessage(series,practiceId,q)}
 filtered.forEach((x,i)=>list.append(rp.card(x,archive,saveButton(x,i))));
}

function draw(){
 const q=$('#query').value.trim().toLowerCase();
 if(pending||tab===9)return;
 relatedSearch?.run(routes[tab],$('#query').value,compactResults);
 if(tab===6)RadarSaved.display(true);
 if([1,3,7,8].includes(tab)){drawReader(q);return}
 const hero=$('.hero');if(hero){hero.hidden=!!(q||category);const on=saved.some(y=>key(y)===key(items[0]));hero.querySelector('.save').classList.toggle('on',on);hero.querySelector('.save').setAttribute('aria-pressed',String(on));hero.querySelector('.save').setAttribute('aria-label',on?'取消收藏':'收藏')}
 filtered=items.filter(x=>(tab!==2||!meetingsOnly||RadarMeetings.isMeeting(x))&&(!category||category===x.ai_label)&&(globalThis.RadarWeekly?.isIssue(x)?RadarWeekly.matches(x,q):[x.title,x.title_en,x.source,x.site_name,title(x),source(x),x.summary,x.task,...(tab===4?[x.article_theme,x.article_type]:[]),RadarMeetings.kind(x)==='grant_xssc'?'香山会议':'',...(x.reader?[x.reader,x.scene,x.application]:[])].join(' ').toLowerCase().includes(q)));
 const issues=!tab&&!category?periodicals.items.filter(x=>RadarWeekly.matches(x,q)):[];
 if(!tab)$('#heading').textContent=q?'搜索结果':titles[0];
 $('#count').textContent=filtered.length||!issues.length?filtered.length+(tab===4?' 篇':' 条'):'';
 if(issues.length&&filtered.length)$('#count').append(' · ',RadarWeekly.jump(issues.length));
 $('#more').textContent=!tab?'加载更多资讯':'加载更多';
 $('#list').innerHTML=filtered.slice(0,limit).map((x,i)=>{
 if(!tab&&!category&&!q&&!i&&items.length>1)return '';
 const on=saved.some(y=>key(y)===key(x));
 return '<article><div class="row"><span>'+esc(source(x))+'</span><button class="save '+(on?'on':'')+'" aria-label="'+(on?'取消收藏':'收藏')+'" aria-pressed="'+on+'" data-i="'+i+'">'+icon('save')+'</button></div>'+link(x)+'<h3>'+esc(title(x))+'</h3></a>'+original(x)+'<small>'+esc([x.site_id==='bestblogs'?'第 '+x.issue+' 期':x.article_type,mobileTime(x)].filter(Boolean).join(' · '))+'</small>'+
 (x.summary&&x.summary.trim()!==title(x)?.trim()?'<p>'+esc(x.summary)+'</p>':'')+
 (x.reader&&/^[a-z]+$/.test(x.id)?'<p><strong>适合谁读</strong>　'+esc(x.reader)+'</p><a class="saved-craft" href="#craft/'+encodeURIComponent(x.id)+'">查看完整导读</a>':
  (x.application?'<details><summary>科研用法与证据限制</summary><p>'+esc(x.application)+'</p><p>'+esc(x.boundary)+'</p></details>':''))+
 (/^https?:\/\//i.test(x.url)?link(x)+'<small>阅读原文 ↗</small></a>':'')+'</article>'}).join('');
 $('#more').hidden=filtered.length<=limit;$('#empty').hidden=!!(filtered.length||issues.length);
 // Keep issue buttons out of daily pagination. A saved issue holds only its short reading note.
 if(issues.length)$('#list').append(RadarWeekly.panel(issues,periodicals,x=>saveButton(x,filtered.push(x)-1)));
 $('#empty').textContent=q?'当前栏目没有匹配内容，可以换个关键词。':tab===6?'点文章右上角的书签，就能在这里找到它。':'暂无可显示的内容';
}
// Publish the current visual context without changing routes, sourcing or saved data.
function reflectSelection(){
 const current=$('nav .on');
 if(current)current.setAttribute('aria-current','page');
 document.querySelectorAll('#chips button').forEach(b=>b.setAttribute('aria-pressed',String(b.classList.contains('on'))));
}
// Resolve today's exact article in memory. Never send a reader's saved items to a translator.
let resolveNewsTitle;
async function savedHeadlines(v) {
 if(resolveNewsTitle || !saved.some(x=>x.id && x.site_id && x.title))return;
 try {
  const url=new URL('../data/latest-24h.json',location.href);
  const response=await globalThis.caches?.match(url.href,{cacheName:RadarCache.cacheName});
  if(!response)return;
  const data=await response.json();
  if(v!==version || resolveNewsTitle || !RadarCache.valid(url.pathname,data))return;
  resolveNewsTitle=RadarSaved.headlines(data.items);
  const updated=savedItems();
  if(updated.some((x,i)=>title(x)!==title(items[i]||{}))){items=updated;draw()}
 }catch{ /* Saved articles always work without network or cache access. */ }
}
// Resolve editorial updates for the same paper without rewriting existing bookmarks.
function savedItems() {
 const guides=Array.isArray(craftData?.items)?craftData.items:[];
 return saved.map(entry=>{
  if(globalThis.RadarWeekly?.isIssue(entry))return RadarWeekly.resolveSaved(entry,periodicals);
  const g=entry.doi && guides.find(a=>a.reader && a.id===entry.id && a.doi===entry.doi && a.title===entry.title);
  return g?{...entry,...g,title_zh:g.question}:resolveNewsTitle?.(entry)??entry;
 });
}
// The browser's online event can fire before the service worker has network access.
// Keep the current list on screen until an uncached response is available.
let retryTimer, recovering=false;
function scheduleRecovery(attempt=0){
 clearTimeout(retryTimer);
 const waits=[500,1700,4000];
 if(tab===6||!cachedView||attempt>=waits.length)return;
 const screen=version,t=tab;
 retryTimer=setTimeout(async()=>{
  const same=()=>version===screen&&tab===t&&cachedView;
  if(!same()||document.hidden||recovering)return;
  if(!navigator.onLine){scheduleRecovery(attempt+1);return}
  recovering=true;
  try{
   const file=t===7?'book-ratings':t===8?'research-craft':files[t];
   const r=await RadarCache.get('../data/'+file+'.json',5500);
   if(!r.ok||r.headers.has('X-Radar-Cache'))throw Error('Waiting for live data');
   if(same())await load(t,false,r,attempt+1);
  }catch{if(same())scheduleRecovery(attempt+1)}
  finally{recovering=false}
 },waits[attempt]);
}
async function load(t,reset=true,recovered=null,attempt=0,query){
 clearTimeout(retryTimer);
 relatedSearch?.stop();
 if(!reset)relatedFeeds.clear();
 document.body.dataset.section=['news','practice','funding','practice','library','practice','saved','library','funding','funding'][t];
 document.body.classList.toggle('projects-mode',t===9);
 $('#projectHub').hidden=true;
 $('#fundingNav').hidden=![2,8,9].includes(t);
 for (const b of document.querySelectorAll('#fundingNav button')) {
  b.setAttribute('aria-pressed',String(+b.dataset.t===t));
 }
 cachedView=false;RadarSaved.display(t===6);
 const focusGroup=document.activeElement?.closest('nav,#chips');
 $('#list').setAttribute('aria-busy','true');
 $('#empty').classList.remove('load-error');
 if(reset||t!==tab){category='';limit=15}
 const v=++version;tab=t;if(reset){$('#query').value=query||'';scrollTo(0,0)}
 $('nav').innerHTML=['今日','AI 科研实践','基金与科研','更多','收藏'].map((n,i)=>'<button data-t="'+[0,1,9,3,6][i]+'" class="'+((t===6?4:t===8||t===9?2:Math.min(t,3))===i?'on':'')+'">'+icon(['home','book','grant','grid','save'][i])+n+'</button>').join('');
 const more = (t>=3&&t<=5)||t===7;
 $('#chips').innerHTML=more?[3,4,5,8,7].map((j,i)=>'<button data-t="'+j+'" class="'+(t===j?'on':'')+'">'+['模型评分','公号文章','GitHub','科研基本功','教师书架'][i]+'</button>').join(''):'';
 if(more){
  const notes=document.createElement('a');
  notes.className='notesHome';
  notes.href='../notes/?view=mobile';
  notes.textContent='慢老师手记';
  $('#chips').append(notes);
 }
 if(!t)$('#chips').innerHTML=Object.entries(cats).map(([k,n])=>'<button data-cat="'+k+'" class="'+(k===category?'on':'')+'">'+n+'</button>').join('');
 const jobLink=document.createElement('a');
 jobLink.href='../careers/index.html?v=dbf1baf&view=mobile';jobLink.className='careerHome';
 jobLink.setAttribute('aria-label','科研职业，期刊任职与招聘');
 jobLink.innerHTML='<svg aria-hidden="true" viewBox="0 0 24 24"><path d="M3 7h18v13H3zM8 7V4h8v3M3 12h18M11 12v2h2v-2"/></svg>科研职业';
 $('nav [data-t="9"]').after(jobLink);
 reflectSelection();
 if(focusGroup)focusGroup.querySelector('.on')?.focus({preventScroll:true});
 $('#heading').textContent=titles[t];$('#notice').textContent='';$('#feature').innerHTML='';$('#readingVisual').replaceChildren();$('#readingVisual').hidden=false;items=[];filtered=[];pending=true;$('#list').replaceChildren();$('#count').textContent='';$('#more').hidden=true;$('#empty').hidden=false;$('#empty').textContent='正在加载…';
 $('#query').placeholder=t===8?'搜索科研问题、文章或期刊':t===7?'搜索书名、作者、导读':t===1?'搜索作者、任务、出处':t===3?'搜索模型或测试指标':'搜索当前栏目';
 $('#meetingMobile').hidden=true;
 if(t===2)$('#readingVisual').append(fundingVisual());else meetingsOnly=false;
 if(t===3)$('#readingVisual').append(visual('../assets/screenshots/research-first-principles-20260701.png','研究生14大学科科研的第一性原理'));
 if(t===6){
  syncSaved(false);
  items=savedItems();pending=false;draw();$('#list').setAttribute('aria-busy','false');
  void savedHeadlines(v);
  if(globalThis.RadarWeekly&&saved.some(RadarWeekly.isIssue)&&(!periodicals.items.length||!reset)){
   const index=await RadarWeekly.load('../data/bestblogs-weekly.json');
   if(v!==version)return;
   if(index){periodicals=RadarWeekly.collection(index);items=savedItems();draw()}
  }
  if((!craftData || !reset) && saved.some(x=>x.doi && x.question && x.basis)){
   try{
    const latest=await RadarPractice.fetchData('../data/research-craft.json');
    if(v!==version || !latest?.items)return;
    craftData=latest;
    const updated=savedItems();
    if(updated.some((x,i)=>x.summary!==items[i]?.summary || x.reader!==items[i]?.reader || (items[i] && title(x)!==title(items[i])))) {
     items=updated;draw();
    }
   }catch{ /* Local bookmarks remain usable without a connection. */ }
  }
  return;
 }
 try{
 if(t===1||t===7||t===8) {
  const [a,b]=await Promise.allSettled(t===1?
   [RadarPractice.fetchData('../data/research-ai-weekly.json'),RadarPractice.fetchData('../data/research-ai-practice.json')]:
   t===8?[RadarPractice.fetchData('../data/research-craft.json'),TeacherShelf.load('../data/book-ratings.json')]:
   [TeacherShelf.load('../data/book-ratings.json'),RadarPractice.fetchData('../data/grant-books.json')]);
  if(v!==version)return;
  if(t===1){week=a.value;archive=b.value}else if(t===8){craftData=a.value;ratings=b.value}else{ratings=a.value;notes=b.value}
  const keys=t===1?["practice","archive"]:t===8?["craft","shelf"]:["shelf","books"];
  [a,b].forEach((r,i)=>{if(r.value)relatedFeeds.set(keys[i],r.value)});
  const missing=a.status==='rejected'||b.status==='rejected'||ratings?.mainError&&t===7;
  cachedView=!!(a.value?.cached||b.value?.cached||missing);
  if(cachedView)$('#notice').textContent=missing?'部分内容暂时无法读取，请联网后刷新。':'当前使用了离线保存的内容，请留意各栏核验日期。';
  pending=false;draw();return;
 }
 const [r,index]=await Promise.all([
  recovered||RadarCache.get('../data/'+files[t]+'.json'),
  !t?RadarCache.get('../data/bestblogs-weekly.json',5000).then(async response=>{
    if(!response.ok)return null;
    return {...await response.json(),cached:response.headers.has('X-Radar-Cache')};
  }).catch(()=>null):null
 ]);
 if(!r.ok)throw Error();const d=await r.json();if(v!==version)return;
 items=d.items;if(!Array.isArray(items))throw Error();
 if(t===2||t===9||t===4)relatedFeeds.set(t===4?"essays":"grants",{...d,cached:r.headers.has("X-Radar-Cache")});
 if(!t){
  generatedAt=d.generated_at;
  resolveNewsTitle=RadarSaved.headlines(items);
  if(globalThis.RadarWeekly)periodicals=RadarWeekly.collection(index,items);
  items=items.filter(x=>!(globalThis.RadarWeekly?.isIssue(x)??(x.site_id==='bestblogs')));
 }
 if(t===9){
  cachedView=r.headers.has('X-Radar-Cache');
  if(cachedView)$('#notice').textContent='当前显示上次保存的项目目录，请联网核实最新通知。';
  if(!globalThis.RadarFunding)throw Error('Missing project reader');
  $('#projectHub').hidden=false;
  RadarFunding.draw($('#projectHub'),d,{route:projectPath,query,navigate(path){projectPath=path;currentRoute(true)},
    onQuery(q,count){
     $('#query').value=q;relatedSearch?.remember(location.hash,q);
     relatedSearch?.run('projects',q,compactResults||count>5);compactResults=false;
    }});
  $('#empty').hidden=true;$('#readingVisual').hidden=true;pending=false;return;
 }
 if(t===2){items=globalThis.RadarFunding?.policyItems(d)||items;$('#query').placeholder='搜索香山会议、双清论坛或政策';const known=new Set();items=items.filter(x=>{if(!x.url)return true;if(known.has(x.url))return false;known.add(x.url);return true});meetingSources=d.sources||[];meetingFilters()}
 let stamp=(t===2?'选题与政策更新于 ':'更新于 ')+date(d.generated_at)+' · 本地时间';
 if(t===3){scores=d;stamp='原榜标注 '+(d.updated_label||'暂无日期')+' · 同版比较 · 历史成绩单独标明'}
 if(t===4){
  $('#query').placeholder='搜索标题、主题、导语';
  const latest=items.find(x=>x.published_at&&!/标题待核实/.test(title(x)));
  stamp=latest?'最新发布 '+mobileTime(latest)+'（北京时间）':'慢老师文章存档';
 }
 cachedView=r.headers.has('X-Radar-Cache');
 const alerts=[];
 if(cachedView)alerts.push("暂时无法获取新数据，正在显示本机上次保存的内容。");
 if(!t){
  alerts.push(RadarReader.freshness(d.generated_at,d.critical_failures));
  if(!index)alerts.push("周刊目录暂不可用，其他资讯可正常阅读。");
 }
 if(t===2&&d.sources?.some(x=>!x.ok&&/^grant_(nsfc|xssc|shuangqing)/.test(x.site_id)))alerts.push("部分基金或会议来源本次未更新，请以官网通知为准。");
 $('#notice').textContent=alerts.filter(Boolean).join(" ");
 if(!t&&items.length){const x=items[0];$('#feature').innerHTML='<section class="hero"><svg class="signal-art" aria-hidden="true" focusable="false" viewBox="0 0 360 272"><use href="../assets/signal-sweep.svg?v=journal-20261216#radar"/></svg><div class="row"><b>今日关注　/　24 H</b><button class="save" data-i="0">'+icon('save')+'</button></div>'+link(x)+'<h2>'+esc(title(x))+'</h2></a>'+original(x)+'<div class="row"><span>'+esc(source(x))+'</span>'+link(x)+'<strong aria-hidden="true">↗</strong><span class="sr-only">阅读原文</span></a></div></section>'}
 (t===2||t===3?$('#readingVisual'):$('#feature')).insertAdjacentHTML('beforeend','<div class="muted stamp">'+esc(stamp)+'</div>');
 if(!t)showOfflineTime(r,v,items);
 pending=false;draw()
 }catch{if(v===version){cachedView=true;$('#empty').classList.add('load-error');$('#empty').hidden=false;$('#empty').textContent='栏目暂时无法加载，请联网后点右上角刷新。'}}
 finally{if(v===version){$('#list').setAttribute('aria-busy','false');if(cachedView)scheduleRecovery(attempt)}}
}
document.addEventListener('click',e=>{
 const b=e.target.closest('button');if(!b)return;
 if(tab===2&&b.dataset.meetings!==undefined){limit=15;selectMeetings(b.dataset.meetings==='conference');currentRoute(true);draw();return}
 if(b.dataset.cat!==undefined){category=b.dataset.cat;document.querySelectorAll('[data-cat]').forEach(el=>el.classList.toggle('on',el===b));reflectSelection();limit=15;draw()}
 if(b.dataset.t!==undefined){
  const term=tab===6||+b.dataset.t===6?"":$('#query').value;
  if(tab!==6)relatedSearch?.remember(location.hash,$('#query').value);
  compactResults=false;
  if(+b.dataset.t!==tab){practiceId='weekly';shelfId='douban';shelfTopic='featured';craftFacet=''}
  if(+b.dataset.t===9)projectPath='';
   load(+b.dataset.t,true,null,0,term);currentRoute(true);
   if(tab!==6)relatedSearch?.remember(location.hash,term);
 }
 if(b.dataset.i!==undefined){
 const x=filtered[+b.dataset.i];if(!x)return;
 const wasSaved=saved.some(y=>key(y)===key(x));
 if(!savedReady())return;
 const on=saved.some(y=>key(y)===key(x));
 // A different tab may have completed this exact action before the event reached us.
 if(on!==wasSaved)return;
 const next=on?saved.filter(y=>key(y)!==key(x)):[x,...saved];
 try{localStorage.setItem('radarSaved',JSON.stringify(next));saved=next}catch{$('#notice').textContent='设备无法保存收藏，请检查浏览器存储空间。';return}
 if(tab===6){items=savedItems();draw()}else setSavedState(b,!on);
 }
});
$('#query').oninput=()=>{
 compactResults=false;
 if(tab!==6)relatedSearch?.remember(location.hash,$('#query').value);
 limit=15;draw();
};$('#more').onclick=()=>{limit+=15;draw()};
$('#refresh').onclick=()=>load(tab,false);$('#help').onclick=()=>$('dialog').showModal();$('.close').onclick=()=>$('dialog').close();
window.addEventListener('beforeinstallprompt',e=>{e.preventDefault();promptEvent=e;$('#install').hidden=false});
$('#install').onclick=async()=>{await promptEvent.prompt();$('#install').hidden=true};
RadarSaved.setup();
// Recheck after the file picker closes, before the existing import handler merges.
$('#savedFile').addEventListener('change',e=>{if(!savedReady()){e.target.value='';e.stopImmediatePropagation()}},true);
$('#saveExport').addEventListener('click',e=>{if(!savedReady())e.stopImmediatePropagation()},true);
window.addEventListener('storage',e=>{if(e.key===null||e.key==='radarSaved')syncSaved()});
window.addEventListener('pageshow',()=>syncSaved());
const shellReady='serviceWorker'in navigator
 ? navigator.serviceWorker.register('./sw.js',{updateViaCache:'none'}).then(()=>navigator.serviceWorker.ready).then(()=>true).catch(()=>false)
 : Promise.resolve(false);
window.addEventListener('online',()=>scheduleRecovery());
window.addEventListener('focus',()=>{if(cachedView&&navigator.onLine)scheduleRecovery()});
let hiddenAt=0;document.addEventListener('visibilitychange',()=>{if(document.hidden)hiddenAt=Date.now();else if(Date.now()-hiddenAt>1800000)load(tab,false)});
window.addEventListener('popstate',()=>openRoute());
openRoute();
