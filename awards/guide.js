'use strict';
(() => {
  const $ = s => document.querySelector(s);
  // A cached guide may load this script after the notice page is deployed.
  if (!$('.notice-page')) {
    if ($('.rail') && $('#pack') && /^https?:$/.test(location.protocol)) {
      const url=new URL(location.href);
      const version='notices-20261219a';
      const retry=url.searchParams.get('v')!==version;
      url.hash='';
      url.searchParams.set('v',version);
      document.title='科技进步奖申报通知 · AI+科研雷达';
      const prompt=document.createElement('main');
      prompt.className='wrap';
      const a=document.createElement('a');
      a.href=url.href;
      a.textContent='查看科技进步奖申报通知';
      prompt.append(a);
      document.body.replaceChildren(prompt);
      if(retry)location.replace(url.href);
    }
    return;
  }
  const rows = Array.from(document.querySelectorAll('.notice'));
  const tabs = Array.from(document.querySelectorAll('[data-tab]'));
  const area = $('#area'), search = $('#search'), results = $('#notices');
  const phaseNames = {project: '项目提交', nomination: '提名提交', material: '后续报送'};
  const norm = value => value.toLowerCase().replace(/\s+/g, '');
  const phrases = new Map();
  const rowId = new Map(rows.map((row,i)=>[row,i]));
  for (const row of rows) {
    const tag = row.dataset.place === '国家' ? '国家级国家奖' : '省级省奖';
    phrases.set(row, norm(tag + ' 科学技术进步奖 科技进步奖 ' + row.textContent));
    if (row.querySelectorAll('.all-dates li').length === 1 && !row.querySelector('.more-refs')) row.querySelector('.all-dates').hidden = true;
  }
  let active = 'recent', orderKey = '';
  function draw(){
    const now = Date.now();
    const terms = search.value.toLowerCase().trim().split(/\s+/).filter(Boolean);
    let latest = [], past = [];
    for (const row of rows) {
      const steps = [...row.querySelectorAll('.all-dates li')];
      for (const step of steps) {
        step.classList.toggle('done', Date.parse(step.querySelector('time').dateTime) <= now);
      }
      for (const d of row.querySelectorAll('.ref-date')) d.classList.toggle('done', Date.parse(d.querySelector('time').dateTime) <= now);
      const next = steps.find(s => !s.classList.contains('done') && !['start','past'].includes(s.dataset.phase));
      const entry = next || steps.at(-1);
      const time = entry.querySelector('time');
      const isNat = row.dataset.place === '国家';
      const matches = (!area.value || row.dataset.place === area.value)
         && terms.every(t => phrases.get(row).includes(t))
         && (active !== 'national' || isNat) && (active !== 'province' || !isNat)
         && (active !== 'past' || !next) && (active !== 'recent' || Boolean(next));
      row.hidden = !matches;
      row.classList.toggle('archive', !next);
      if (!matches) continue;
      const caption = row.querySelector('.phase-label');
      caption.textContent = next ? phaseNames[next.dataset.phase] : '已截止';
      const current = row.querySelector('.due-now');
      if (current.dataset.time !== time.dateTime) {
        current.replaceChildren(time.cloneNode(true), entry.querySelector('div').cloneNode(true));
        current.dataset.time = time.dateTime;
      }
      for (const step of steps) step.classList.toggle('current', step === entry);
      (next ? latest : past).push({row, at: Date.parse(time.dateTime)});
    }
    latest.sort((a,b) => a.at - b.at);
    past.sort((a,b) => b.at - a.at);
    const count = latest.length + past.length;
    const key = latest.map(x=>rowId.get(x.row)).join(',')+'|'+past.map(x=>rowId.get(x.row)).join(',');
    if (orderKey !== key) {
      for (const x of latest) results.append(x.row);
      results.append($('#archive-label'));
      for (const x of past) results.append(x.row);
      orderKey = key;
    }
    $('#archive-label').hidden = !past.length || active === 'past';
    $('#count').textContent = active === 'recent' ? latest.length+' 条近期通知'
        : !latest.length ? past.length+' 条往期通知' : !past.length ? latest.length+' 条近期通知' : latest.length+' 条近期通知，'+past.length+' 条往期通知';
    $('#order').textContent = latest.length ? '按下一截止时间排序' : (past.length ? '按最后截止时间倒序' : '');
    $('#no-match').hidden = count !== 0;
    $('#show-past').hidden = active !== 'recent';
    $('#no-match strong').textContent=active==='recent'?'暂无符合条件的近期通知':'当前条件下没有收录的通知';
    const hasNational=rows.some(row=>row.dataset.place==='国家'&&!row.classList.contains('archive'));
    $('#national-state').hidden = active !== 'national' || hasNational;
    document.querySelector('.national-card p').hidden=hasNational;
    document.querySelector('.national-card').hidden = active!=='recent' || Boolean(area.value);
    for (const b of tabs) b.setAttribute('aria-pressed',String(b.dataset.tab===active));
    area.disabled = active==='national';
    if (/^https?:$/.test(location.protocol)) {
      const url = new URL(location.href);
      if(active==='recent')url.searchParams.delete('tab');else url.searchParams.set('tab',active);
      if(area.value)url.searchParams.set('area',area.value);else url.searchParams.delete('area');
      if(url.href!==location.href)history.replaceState(history.state,'',url.href);
    }
  }
  function switchTo(tab) {
    active=tab;
    if (active==='national') area.value='';
    draw();
  }
  tabs.forEach(b=>b.addEventListener('click',()=>switchTo(b.dataset.tab)));
  area.addEventListener('change',()=>{
    if (area.value && active==='recent') active='province';
    draw();
  });
  search.addEventListener('input',draw);
  function reset() {
    area.value=''; search.value='';
    switchTo('recent');
  }
  $('#reset').addEventListener('click',reset);
  $('#show-past').addEventListener('click',()=>switchTo('past'));
  $('#all-regions').addEventListener('click',()=>{reset(); search.focus();});
  const args=new URLSearchParams(location.search);
  const mobile=args.get('view')==='mobile'||matchMedia('(max-width:720px)').matches;
  const dest=location.protocol==='file:'?'../index.html':mobile?'../app/#projects':'../#projects';
  for (const a of document.querySelectorAll('#radar,.mast .quiet')) a.setAttribute('href',dest);
  if (mobile && location.protocol!=='file:') {
    for (const a of document.querySelectorAll('footer a[href^="../"]')) {
      const target = new URL(a.href);
      target.searchParams.set('view','mobile');
      a.href = target.href;
    }
  }
  if (tabs.some(t=>t.dataset.tab===args.get('tab'))) active=args.get('tab');
  if (args.has('area') && [...area.options].some(o=>o.value===args.get('area')) && args.get('area')) {
    if(active!=='past')active='province';
    area.value=args.get('area');
  }
  draw();
  window.addEventListener('pageshow',draw);
  document.addEventListener('visibilitychange',()=>{if(!document.hidden)draw();});
  setInterval(draw,30000);
})();
