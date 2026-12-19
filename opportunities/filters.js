'use strict';
(()=>{
const $=(s,r=document)=>r.querySelector(s);
const all=(s,r=document)=>[...r.querySelectorAll(s)];
const isJob=document.body.dataset.kind==='jobs';
const allRows=all('.record');
const metrics=isJob&&!!$('#journal-fields');
// An earlier job page can still be in the browser cache when this shared script refreshes.
if(isJob && !metrics && !$('#family') && $('#records .record') && /^https?:$/.test(location.protocol)){
  const next=new URL(location.href);
  const edition='dbf1baf';
  if(next.searchParams.get('v')!==edition){
    next.searchParams.set('v',edition);
    location.replace(next.href);
    return;
  }
  // Never loop or discard the readable list if a proxy still serves old HTML.
  const hint=document.createElement('p');
  hint.setAttribute('role','status');
  hint.textContent='当前仍是旧版。请刷新本页，查看期刊分区和影响因子。';
  $('#records').before(hint);
}
const fields=metrics?JSON.parse($('#journal-fields').textContent):null;
const metricInputs=metrics?['sciOnly','quartile','family']:[];
function setFilter(id,key){
  const input=$('#'+id);
  if([...input.options].some(o=>o.value===key)) input.value=key;
}
function readSelection(){
  const args=new URLSearchParams(location.search);
  setFilter('family',args.get('family'));
  setFilter('quartile',args.get('quartile'));
  $('#sciOnly').checked=args.get('sci')==='1';
  if(modes.some(b=>b.dataset.mode===args.get('mode')))mode=args.get('mode');
}
function rememberSelection(){
  if(!/^https?:$/.test(location.protocol))return;
  const url=new URL(location.href);
  for(const [name,value] of Object.entries({mode:mode==='active'?'':mode,family:$('#family').value,quartile:$('#quartile').value,sci:$('#sciOnly').checked?'1':''})){
    if(value)url.searchParams.set(name,value);else url.searchParams.delete(name);
  }
  if(url.href!==location.href)history.replaceState(history.state,'',url.href);
}
function jobTerm(term,c,words){
  if(/^(nature|science)(系列|旗下)?$/.test(term))return term.startsWith(c.family.toLowerCase())&&Boolean(c.family);
  if(term==='系列')return Boolean(c.family);
  if(term==='自然系列')return c.family==='Nature';
  if(term==='科学系列')return c.family==='Science';
  if(['sci','scie','esci','ssci','ahci'].includes(term)){
    return c.indexes.split(' ').includes(term==='sci'?'SCIE':term.toUpperCase());
  }
  if(/^q[1-4]$/.test(term))return c.quartiles.split(' ').includes(term.toUpperCase());
  if(/^\d{4}-?\d{3}[0-9x]$/.test(term))return c.issns.split(' ').includes(term.toUpperCase().replace('-',''));
  return words.includes(term);
}
const modes=all('button[data-mode]');
let mode=modes[0].dataset.mode;
const normalized=s=>s.toLowerCase().replace(/\s+/g,'');
const display=(el,flag)=>{el.hidden=!flag;};
let visible=[];
function changeMode(tag,clear=false) {
 mode=tag;
 for(const button of modes) button.setAttribute('aria-pressed',String(button.dataset.mode===tag));
 if(clear){$('#field').value='';$('#role').value='';$('#kw').value='';$('#kept').checked=false;}
 if(clear&&metrics){$('#family').value='';$('#quartile').value='';$('#sciOnly').checked=false;}
 if(!isJob&&['ministry','cooperation'].includes(tag)){$('#field').value='';$('#reg').value='';regions();}
 if(!isJob&&tag==='cooperation')$('#role').value='';
 if(!isJob){
    $('#field').disabled=tag==='ministry'||tag==='cooperation';$('#role').disabled=tag==='cooperation';
 }
 if(isJob&&!clear&&['staff','academic'].includes(mode)){
    const r=$('#role').value;
    if(r&&!allRows.some(x=>x.dataset.role===r&&x.dataset.kind===mode))$('#role').value='';
 }
 draw();
}
const kept=r=>$('.keep',r).getAttribute('aria-pressed')==='true';
function phase(el,now,archive=false){
 if(metrics&&el.dataset.review==='true'){
   $('.phase',el).textContent='日期冲突，需复核';
   return false;
 }
 const diff=Date.parse(el.dataset.cut)-now;
 const live=diff>0&&!archive;
 const day=new Date(now+28800000).toISOString().slice(0,10);
 const due=el.dataset.due,flag=el.dataset.precision;
 let hint='往期参考';
 if(live){
   const n=Math.round((Date.parse(due)-Date.parse(day))/86400000);
   hint=n===0?'今天有截止节点':(n===1?'临近截止':'距标注日'+n+'天');
 }else if(!archive&&due===day&&![ '12:00','16:00','17:00','night' ].includes(flag))hint='到期日，需复核';
 else if(!archive)hint='已过标注节点';
 const phase=$('.phase',el);phase.textContent=hint;
 phase.classList.toggle('soon',live&&diff<=7*86400000);
 return live;
}
function draw(){
 const q=$('#kw').value.toLowerCase().trim().split(/\s+/).filter(Boolean);
 const field=$('#field').value,role=$('#role').value,selected=$('#kept').checked;
 const now=Date.now();
 const sciOnly=metrics&&$('#sciOnly').checked;
 const quartile=metrics&&$('#quartile').value;
 const family=metrics&&$('#family').value;
 const groups=new Set();
 let amount=0;
 visible=[];
 for(const r of allRows){
   const c=r.dataset;
   let base=(!field||c.field===field)&&(!role||(isJob?c.role===role:c.role.includes(role)))&&(!selected||kept(r));
   if(isJob&&q.includes('主编')&&c.role!=='主编')base=false;
   if(metrics){
     if(sciOnly&&!c.indexes.split(' ').includes('SCIE'))base=false;
     if(quartile&&!c.quartiles.split(' ').includes(quartile))base=false;
     if(family&&c.family!==family)base=false;
   }
   const schools=all('.school',r);
   const headings=normalized([$('h2',r).textContent,c.alias||'',c.role,c.field,$('.itemtop',r).textContent].join(' '));
   const fits=el=>{
     if(!q.length)return true;
     const words=normalized(headings+el.textContent);
     return q.every(s=>metrics?jobTerm(s,c,words):words.includes(s));
   };
   let ok=false;
   if(isJob){
     const live=phase(r,now);
     ok=base&&fits(r)&&(mode==='past'?!live:(live&&(mode==='active'||mode===c.kind)));
   }else if(c.kind==='cooperation'){
     ok=base&&mode===c.kind&&fits(r);
   }else{
     let matches=0;
     for(const sch of schools){
       const live=phase(sch,now,c.kind==='archive');
       let match=base&&fits(sch);
       switch(mode){
         case 'live':match=match&&live&&c.kind==='live';break;
         case 'nominated':match=match&&live&&c.kind==='nominated';break;
         case 'archive':match=match&&!live;break;
         case 'ministry':match=match&&c.field==='全国';break;
         case 'province':match=match&&c.field!=='全国'&&$('.itemtop b',r).textContent.endsWith('省级');break;
         default:match=false;
       }
       display(sch,match);if(match)matches++;
     }
     amount+=matches;ok=matches>0;
   }
   display(r,ok);
   if(ok){visible.push(r);groups.add(c.group);}
 }
 const total=visible.length;
 $('#status').textContent=isJob?total+' 条'+(mode==='past'?'待复核或往期公告':'尚未到截止日的公告'):mode==='cooperation'?total+' 个合作入口':groups.size+' 个项目 · '+amount+' 条通知或节点';
 if(metrics){
  rememberSelection();
  $('#hint').textContent=mode==='past'?'这里单列日期冲突、到期或已过期的岗位，请先向招聘方确认。':'点击分区可查各学科和来源。只标日期的岗位于北京时间当天零时转入“截止复核”，请以招聘原文为准。';
 }
 display($('#empty'),!total);
 $('#export').disabled=total===0;
 const activeTab=modes.find(x=>x.dataset.mode===mode);
 activeTab.setAttribute('aria-label',activeTab.textContent+'，当前'+total+'条');
 modes.filter(x=>x!==activeTab).forEach(x=>x.removeAttribute('aria-label'));
 if(!isJob){
  const pick=$('#gotoRegion');
  pick.textContent=field?'查'+field+'的原文目录':'查31个地区的原文目录';
  const help={
    live:'同一批次按学校列出收件或报送时间。个人提交可能更早，请先问本院。时间按北京时间显示。',
    ministry:'这里收录教育部直接发布的专项和历史申报表，当前均为往期材料。校企合作另列，具体级别以学校认定为准。',
    province:'含当前与往期的省级项目。看清适用学校、申报阶段和时间。其他地区请查下方原文目录。',
    nominated:'只对已通过推荐的人员有用。这里的日期不能当成个人首次提交的截止日。',
    cooperation:'按具体企业指南查材料、期限与学校审核流程。不自动算作国家级立项。',
    archive:'此前申报材料供查阅。原文中提到的历史节点不能用于新一轮申请。'
  };$('#hint').textContent=help[mode];
 }
}
modes.forEach(b=>b.addEventListener('click',()=>changeMode(b.dataset.mode)));
for(const b of all('.keep'))b.addEventListener('click',()=>{
 const on=b.getAttribute('aria-pressed')==='true';
 b.setAttribute('aria-pressed',String(!on));b.textContent=on?'暂存':'已暂存';
 draw();
});
for(const b of [$('#clear'),$('#unfilter')])b.addEventListener('click',()=>{changeMode(modes[0].dataset.mode,true);if(!isJob){$('#reg').value='';regions();}$('#kw').focus();});
for(const id of ['kw','field','role','kept',...metricInputs])$('#'+id).addEventListener('input',()=>{
 if(isJob&&id==='role'&&['staff','academic'].includes(mode)&&$('#role').value&&!allRows.some(x=>x.dataset.kind===mode&&x.dataset.role===$('#role').value)){
   changeMode('active');return;
 }
 if(id==='field'&&!isJob){
   $('#reg').value=$('#field').value;regions();
 }
 draw();
});
function regions(){
 const s=normalized($('#reg').value.replace(/省|市|自治区/g,''));
 let found=0;
 for(const row of all('.dir')){
   const on=normalized(row.textContent).includes(s);
   display(row,on);if(on)found++;
 }
 $('#regcount').textContent=found?found+'个地区':'没有匹配项，试试省名简称';
}
if(!isJob){
 $('#reg').addEventListener('input',regions);regions();
 $('#gotoRegion').addEventListener('click',()=>{
   $('#reg').value=$('#field').value;regions();
   $('#reg').focus({preventScroll:true});
   requestAnimationFrame(()=>$('#directory').scrollIntoView({block:'start'}));
 });
}
function download(){
 draw();
 const rows=[['名称','类型与年度','地区或适用对象','标注截止','时点状态','条件和事项','来源','原文核对日']];
 if(metrics)rows[0]=['期刊或单位','岗位与领域','方向或地点','公告截止','时点状态','条件和职责','招募原文','原文核对日',...fields.head];
 for(const r of visible){
   const main=$('h2',r).textContent;
   const title=all('.itemtop b,.itemtop span',r).map(e=>e.textContent).join(' · ');
   const list=all('.school:not([hidden])',r);
   const group=list.length?list:[r];
   for(const item of group){
     const place=item.dataset.school||$('.location',item)?.textContent||'按具体合作指南';
     const url=$('a.ext',item).href;
     rows.push([main,title,place,$('time',item)?.textContent||'逐项核对',$('.phase',item)?.textContent||'仅作查找入口',all('p',item).map(p=>p.textContent).join(' '),url,'2026-12-19']);
     if(metrics)rows[rows.length-1].push(...fields.rows[r.dataset.uid]);
   }
 }
 const csv=rows.map(row=>row.map(v=>'"'+String(v).replace(/^[=+@-]/,"'$&").replace(/"/g,'""')+'"').join(',')).join('\r\n');
 const blob=new Blob(['\ufeff'+csv],{type:'text/csv;charset=utf-8'});
 const a=document.createElement('a');a.href=URL.createObjectURL(blob);a.download=(isJob?'期刊任职':'教改项目')+'_筛选结果.csv';document.body.append(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(a.href),1200);
}
$('#export').addEventListener('click',download);
if(metrics)readSelection();
changeMode(mode);
window.addEventListener('pageshow',draw);
document.addEventListener('visibilitychange',()=>{if(!document.hidden)draw()});
window.setInterval(draw,60000);
})();

;(function(){
 const mobile=(new URLSearchParams(location.search).get('view')==='mobile'||window.matchMedia('(max-width:720px)').matches);
 const target=location.protocol==='file:'?'../index.html':mobile?'../app/#projects':'../#projects';
 for(const el of document.querySelectorAll('#radar, .mast .quiet, .awardback'))el.setAttribute('href',target);
 if(mobile&&location.protocol!=='file:')for(const a of document.querySelectorAll('a[href^="../"]')){
    if(!/^\.\.\/(awards|careers|teaching)\/index\.html(?:[?#]|$)/.test(a.getAttribute('href')))continue;
    const url=new URL(a.href);
    url.searchParams.set('view','mobile');
    a.href=url.href;
 }
})();
