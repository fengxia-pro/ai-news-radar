'use strict';
(() => {
const $=(s,root=document)=>root.querySelector(s);
const all=(s,root=document)=>Array.from(root.querySelectorAll(s));
const show=(el,v)=>{el.hidden=!v};
const chapters=all('.chapter');
function change(focus=false) {
 const key=location.hash.slice(1);
 const page=chapters.find(c=>c.id===key)||(['regions','across'].includes(key)?$('#rules'):$('#start'));
 for(const el of chapters)show(el,el===page);
 for (const link of all('.rail nav a')){
   if(link.hash==='#'+page.id) {
     link.setAttribute('aria-current','page');
     const bar=link.closest('nav');
     if (bar.scrollWidth>bar.clientWidth && (link.offsetLeft<bar.scrollLeft||link.offsetLeft+link.offsetWidth>bar.scrollLeft+bar.clientWidth))bar.scrollLeft=link.offsetLeft;
   } else link.removeAttribute('aria-current');
 }
 document.title=page.getAttribute('aria-label')+' · 科技进步奖实操指南 · AI+科研雷达';
 const to=['regions','across'].includes(key)?document.getElementById(key):$('h1',page);
 if(focus)to.focus({preventScroll:true});
 if(['regions','across'].includes(key))to.scrollIntoView({block:'start'});else window.scrollTo(0,0);
}
for(const g of all('.switch')){
 const toggle=b=>{
   for(const e of all('button',g))e.setAttribute('aria-pressed',String(b===e));
   for(const el of all('.panel',g))show(el,el.id===b.dataset.panel);
 };
 for(const b of all('button',g))b.addEventListener('click',()=>toggle(b));
 toggle($('button',g));
}
const sum=(arr)=>arr.reduce((a,b)=>a+b,0);
const n=(v)=>Number(v.toFixed(4)).toLocaleString('zh-CN',{maximumFractionDigits:4});
const calc=$('#calc');
function calculate(){
 const d=Object.fromEntries(Array.from(new FormData(calc),([k,v])=>[k,Number(v)]));
 const ok=calc.checkValidity()&&Object.values(d).every(Number.isFinite);
 show($('#results'),ok);show($('#err'),!ok);
 $('#err').textContent=ok?'':'请填完整。对照电耗和水量须大于零，其余数值不能为负。请检查输入范围。';
 if(!ok)return;
 const da=(d.A0-d.A1)*d.A2, db=(d.B0-d.B1)*d.B2, diff=sum([da,db]), ref=d.A0*d.A2+d.B0*d.B2, cost=diff*d.price;
 $('#energy').textContent=n(diff)+' 万千瓦时';
 $('#rate').textContent=(100*diff/ref).toFixed(1)+'%';
 $('#line1').textContent='A点电量差为'+n(da)+'万千瓦时，B点为'+n(db)+'万千瓦时。';
 $('#line2').textContent='以新线的可比水量折算，对照用电量为'+n(ref)+'万千瓦时。'+(diff<0?'负节电率表示本次用电增加。':'');
 const fee=cost-d.added;
 $('#line3').textContent='电费差额为'+n(cost)+'万元。计入新增运行费用后，所列费用'+(Math.abs(fee)<1e-7?'持平。':(fee>0?'减少':'增加')+n(Math.abs(fee))+'万元。');
}
calc.addEventListener('submit',ev=>ev.preventDefault());
calc.addEventListener('input',calculate);
calc.addEventListener('reset',()=>requestAnimationFrame(calculate));
calculate();
const left=$('#left'),right=$('#right'),data=all('.comparedata'),contrast=$('#contrast');
function compare(){
 contrast.replaceChildren();
 const pair=[data[left.selectedIndex],data[right.selectedIndex]];
 const names=pair.map(el=>$('h3',el).textContent);
 for(let i=0;i<4;i++){
    const row=document.createElement('div');row.className='compareline';
    const title=$('h4',pair[0].children[i+1]).cloneNode(true); row.append(title);
    for(let j=0;j<2;j++){
     const x=document.createElement('div'),b=document.createElement('b');b.textContent=names[j];
     x.append(b,$('p',pair[j].children[i+1]).cloneNode(true));
     if(i===3)x.append($('.refs',pair[j]).cloneNode(true));
     row.append(x);
    }
    contrast.append(row);
 }
}
$('.allProvs').hidden=true;
for(const x of [left,right])x.addEventListener('change',()=>{
 if(left.value===right.value){(x===left?right:left).selectedIndex=left.selectedIndex===0?1:0;}
 compare();
});
$('#flip').addEventListener('click',()=>{const a=left.selectedIndex;left.selectedIndex=right.selectedIndex;right.selectedIndex=a;compare()});
compare();
$('#provinceFilter').addEventListener('input',e=>{
 const s=e.target.value.trim().replace(/省|市|自治区|年度/g,'');
 let hits=0;
 for(const el of all('.province')){
   const on=el.textContent.includes(s);show(el,on);if(on)hits++;
 }
 $('#provinceCount').textContent=hits?'共'+hits+'个地区':'没找到相符地区。可以试试省名简称，如“湖北”。';
});
for(const b of all('[data-open-all]')){
 const group=document.getElementById(b.dataset.openAll);
 b.addEventListener('click',()=>{const ds=all('details',group);const state=!ds.every(el=>el.open);ds.forEach(el=>el.open=state);b.textContent=state?'收起全部栏目':'展开全部栏目'});
}
const qs=all('[data-qa]');
function redraw(draw){
 const pool=qs.filter(q=>!$('#qfilter').value||q.dataset.qa===$('#qfilter').value);
 const choices=pool.length>1?pool.filter(x=>!x.classList.contains('chosen')):pool;
 const selected=draw?choices[Math.floor(Math.random()*choices.length)]:null;
 for(const el of qs){
   el.classList.toggle('chosen',el===selected);el.open=false;
   show(el,pool.includes(el));
 }
 $('#qtotal').textContent=draw?'已抽题。试着先讲，再展开答案。':pool.length+'题';
 if(selected){const link=$('summary',selected);link.focus({preventScroll:true});selected.scrollIntoView({block:'center'});}
}
$('#qfilter').addEventListener('change',()=>redraw(false));
$('#draw').addEventListener('click',()=>redraw(true));
const todo=all('#todo input');
const undone=()=>todo.filter(item=>!item.checked).map(box=>{const row=box.closest('label');return [$('small',row).textContent,$('b',row).textContent,$('em',row).textContent]});
function progress(){
 const checked=todo.filter(i=>i.checked).length;
 $('progress').value=checked;
 $('#progressText').textContent='已核对 '+checked+' / '+todo.length+' 项';
 $('#unchecked').disabled=checked===todo.length;
 $('#next').textContent=checked===todo.length?'这份准备清单已核完。正式提交仍须复核当年通知。':'建议先做　'+undone()[0][2];
}
todo.forEach(i=>i.addEventListener('change',progress));progress();
$('#unchecked').addEventListener('click',()=>{
 const rows=[['阶段与建议责任人','准备事项','具体行动'],...undone()];
 const csv=rows.map(r=>r.map(v=>'"'+v.replace(/"/g,'""')+'"').join(',')).join('\r\n');
 const file=new Blob(['\uFEFF'+csv],{type:'text/csv;charset=utf-8'});
 const a=document.createElement('a');a.href=URL.createObjectURL(file);a.download='科技进步奖_待核事项.csv';
 document.body.append(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(a.href),1000);
});
let closed=[];
addEventListener('beforeprint',()=>{closed=all('.chapter:not([hidden]) details:not([open]):not([hidden])');closed.forEach(el=>el.open=true)});
addEventListener('afterprint',()=>{closed.forEach(el=>el.open=false);closed=[]});
$('#print').addEventListener('click',()=>window.print());
window.addEventListener('hashchange',()=>change(true));
change();
})();

;(function(){
 const mobile=(new URLSearchParams(location.search).get('view')==='mobile'||window.matchMedia('(max-width:720px)').matches);
 const target=location.protocol==='file:'?'../index.html':mobile?'../app/#projects':'../#projects';
 for(const el of document.querySelectorAll('#radar, .mast .quiet, .awardback'))el.setAttribute('href',target);
 if(mobile&&location.protocol!=='file:')for(const a of document.querySelectorAll('a[href^="../"]')){
    if(/^\.\.\/(awards|careers|teaching)\/index\.html$/.test(a.getAttribute('href')))a.setAttribute('href',a.getAttribute('href')+'?view=mobile');
 }
})();
