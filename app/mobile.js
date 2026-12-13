const $=s=>document.querySelector(s), paths={
home:'M3 10l9-7 9 7v11h-6v-7H9v7H3z',book:'M12 6Q8 3 2 5v15q6-2 10 1 4-3 10-1V5q-6-2-10 1v15',grant:'M2 9l10-6 10 6H2zm3 3v6m5-6v6m4-6v6m5-6v6M2 21h20',save:'M5 3h14v18l-7-5-7 5z',grid:'M3 3h7v7H3zM14 3h7v7h-7zM3 14h7v7H3zM14 14h7v7h-7z',refresh:'M20 11a8 8 0 1 0-2 7M20 4v7h-7',help:'M12 3v12m-5-5 5 5 5-5M3 15v6h18v-6',search:'M17 10a7 7 0 1 1-14 0 7 7 0 0 1 14 0m-2 5 6 6'};
const icon=k=>'<svg aria-hidden="true" viewBox="0 0 24 24"><path d="'+paths[k]+'"/></svg>';
for(const k of ['refresh','help','glass'])$('#'+k).innerHTML=icon(k==='glass'?'search':k);
const titles=['今日资讯','科研人员如何用AI','国自然与科研政策','模型评分','慢教授的科研江湖','GitHub 项目','我的收藏'],files=['latest-24h','research-ai-weekly','latest-grants-24h','model-scores','latest-slow-professor-7d','github-projects'];
const esc=x=>String(x??'').replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;');
const link=x=>/^https?:\/\//i.test(x.url)?'<a target="_blank" rel="noopener noreferrer" href="'+esc(x.url)+'">':'<a>';
const date=x=>x?new Date(x).toLocaleString('zh-CN',{month:'numeric',day:'numeric',hour:'2-digit',minute:'2-digit',hour12:false}):'';
const title=x=>x.title_zh||x.title,source=x=>x.journal||x.source||x.site_name;
let tab=0,limit=15,version=0,items=[],filtered=[],saved=[],promptEvent;
try{saved=JSON.parse(localStorage.getItem('radarSaved')||'[]')}catch{}
const key=x=>x.id||x.url;
let category='';
const cats={'':'全部',research_paper:'研究',model_release:'模型',agent_workflow:'智能体',developer_tool:'开发'};
function draw(){
 const q=$('#query').value.trim().toLowerCase();
 const hero=$('.hero');if(hero){hero.hidden=!!(q||category);const on=saved.some(y=>key(y)===key(items[0]));hero.querySelector('.save').classList.toggle('on',on);hero.querySelector('.save').setAttribute('aria-pressed',String(on));hero.querySelector('.save').setAttribute('aria-label',on?'取消收藏':'收藏')}
 filtered=items.filter(x=>(!category||category===x.ai_label)&&[x.title,title(x),source(x),x.summary,x.task].join(' ').toLowerCase().includes(q));
 $('#count').textContent=filtered.length+(tab===1?' 篇':' 条');
 $('#list').innerHTML=filtered.slice(0,limit).map((x,i)=>{
 if(!tab&&!category&&!q&&!i&&items.length>1)return '';
 const on=saved.some(y=>key(y)===key(x));
 return '<article><div class="row"><span>'+esc(source(x))+'</span><button class="save '+(on?'on':'')+'" aria-label="'+(on?'取消收藏':'收藏')+'" aria-pressed="'+on+'" data-i="'+i+'">'+icon('save')+'</button></div>'+link(x)+'<h3>'+esc(title(x))+'</h3></a><small>'+esc([x.article_type,x.published_date||date(x.published_at)].filter(Boolean).join(' · '))+'</small>'+
 (x.summary&&x.summary.trim()!==title(x)?.trim()?'<p>'+esc(x.summary)+'</p>':'')+(x.application?'<details><summary>科研用法与证据限制</summary><p>'+esc(x.application)+'</p><p>'+esc(x.boundary)+'</p></details>':'')+
 (/^https?:\/\//i.test(x.url)?link(x)+'<small>阅读原文 ↗</small></a>':'')+'</article>'}).join('');
 $('#more').hidden=filtered.length<=limit;$('#empty').hidden=!!filtered.length;
 $('#empty').textContent=q?'没有匹配内容，试试其他关键词':tab===6?'点文章右上角的书签，就能在这里找到它。':'暂无可显示的内容';
}
async function load(t,reset=true){
 category='';const v=++version;tab=t;limit=15;if(reset){$('#query').value='';scrollTo(0,0)}
 $('nav').innerHTML=['今日','科研 AI','国自然','更多','收藏'].map((n,i)=>'<button data-t="'+[0,1,2,3,6][i]+'" class="'+((t===6?4:Math.min(t,3))===i?'on':'')+'">'+icon(['home','book','grant','grid','save'][i])+n+'</button>').join('');
 $('#chips').innerHTML=t>=3&&t<=5?[3,4,5].map((j,i)=>'<button data-t="'+j+'" class="'+(t===j?'on':'')+'">'+['模型评分','公号文章','GitHub'][i]+'</button>').join(''):'';
 if(!t)$('#chips').innerHTML=Object.entries(cats).map(([k,n])=>'<button data-cat="'+k+'" class="'+(k?'':'on')+'">'+n+'</button>').join('');
 $('#heading').textContent=titles[t];$('#notice').textContent='';$('#feature').innerHTML='';items=[];draw();$('#empty').textContent='正在加载…';
 if(t===6){items=saved;draw();return}
 try{
 const r=await fetch('../data/'+files[t]+'.json',{cache:'no-store',signal:AbortSignal.timeout?.(20000)});
 if(!r.ok)throw Error();const d=await r.json();if(v!==version)return;
 items=d.items;if(!Array.isArray(items))throw Error();
 let stamp='更新于 '+date(d.generated_at)+' · 本地时间';
 if(t===1){
 const day=new Intl.DateTimeFormat('sv-SE',{timeZone:'America/New_York'}).format(new Date());
 items=items.filter(x=>x.reviewed&&x.published_date<=day&&Date.parse(day)-Date.parse(x.published_date)<7*86400000).sort((a,b)=>b.published_date.localeCompare(a.published_date));
 stamp='近七天精选 · 最近检索 '+d.reviewed_at}
 if(t===3)stamp='榜单标注 '+d.updated_label+' · 采集于 '+date(d.generated_at);
 if(t===4)stamp='慢老师文章存档';
 if(r.headers.has('X-Radar-Cache'))$('#notice').textContent='暂时无法联网，当前显示上次保存的内容。';
 if(!t&&Date.now()-Date.parse(d.generated_at)>86400000)$('#notice').textContent+=' 新闻已超过24小时未更新。';
 if(!t&&items.length){const x=items[0];$('#feature').innerHTML='<section class="hero"><div class="row"><b>今日关注　/　24 H</b><button class="save" data-i="0">'+icon('save')+'</button></div>'+link(x)+'<h2>'+esc(title(x))+'</h2></a><div class="row"><span>'+esc(source(x))+'</span>'+link(x)+'<strong>↗</strong></a></div></section>'}
 $('#feature').insertAdjacentHTML('beforeend','<div class="muted stamp">'+esc(stamp)+'</div>');draw()
 }catch{if(v===version){$('#empty').hidden=false;$('#empty').textContent='栏目暂时无法加载，请联网后点右上角刷新。'}}
}
document.addEventListener('click',e=>{
 const b=e.target.closest('button');if(!b)return;
 if(b.dataset.cat!==undefined){category=b.dataset.cat;document.querySelectorAll('[data-cat]').forEach(el=>el.classList.toggle('on',el===b));limit=15;draw()}
 if(b.dataset.t!==undefined)load(+b.dataset.t);
 if(b.dataset.i!==undefined){
 const x=filtered[+b.dataset.i],on=b.classList.contains('on'),next=on?saved.filter(y=>key(y)!==key(x)):[x,...saved];
 try{localStorage.setItem('radarSaved',JSON.stringify(next));saved=next}catch{$('#notice').textContent='设备无法保存收藏，请检查浏览器存储空间。';return}
 if(tab===6){items=saved;draw()}else{b.classList.toggle('on');b.setAttribute('aria-pressed',String(!on));b.setAttribute('aria-label',on?'收藏':'取消收藏')}
 }
});
$('#query').oninput=()=>{limit=15;draw()};$('#more').onclick=()=>{limit+=15;draw()};
$('#refresh').onclick=()=>load(tab,false);$('#help').onclick=()=>$('dialog').showModal();$('.close').onclick=()=>$('dialog').close();
window.addEventListener('beforeinstallprompt',e=>{e.preventDefault();promptEvent=e;$('#install').hidden=false});
$('#install').onclick=async()=>{await promptEvent.prompt();$('#install').hidden=true};
if('serviceWorker'in navigator)navigator.serviceWorker.register('./sw.js').catch(()=>{$('#notice').textContent='离线功能暂不可用。'});
let hiddenAt=0;document.addEventListener('visibilitychange',()=>{if(document.hidden)hiddenAt=Date.now();else if(Date.now()-hiddenAt>1800000)load(tab,false)});
load(0);
