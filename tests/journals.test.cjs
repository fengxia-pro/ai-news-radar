const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");
const {groups,currentIssues} = require("../assets/related-search.js");
const guides = require("../journals/articles.json");
const {items} = guides;
const file = p => fs.readFileSync(path.join(__dirname, "..", p), "utf8");

test("Each uploaded issue is complete at its own verification time",()=>{
  const types=["论文","新闻","社论","评论","其他","更正"];
  const journals=["Science","Nature"];
  assert.ok(items.length);
  for(const key of ["id","doi","url"])assert.equal(new Set(items.map(r=>r[key])).size, items.length);
  for(const journal of new Set(items.map(x=>x.journal))){
    const issue=guides.issues[journal];
    const now=Date.parse(issue.checked_at);
    const view=currentIssues(guides,now);
    assert.equal(view.issues[journal],issue);
    const expected=items.filter(x=>x.journal===journal);
    assert.equal(expected.length,issue.count);
    assert.deepEqual(view.items.filter(x=>x.journal===journal),expected);
    assert.ok(issue.coverage.trim());
    for(const x of expected){
      const hit=groups("journals",{journals:guides},x.doi,now)[0];
      assert.ok(hit?.facet.split(",").includes(x.id),x.doi);
    }
  }
  for(const x of items){
    assert.ok(journals.includes(x.journal)&&types.includes(x.type));
    assert.match(x.id,/^[a-z0-9.-]+$/);
    assert.equal(new Date(x.published_date).toISOString().slice(0,10),x.published_date);
    const brief=!!x.summary?.trim();
    assert.equal(brief,!!x.reader_note?.trim(),x.doi);
    for(const name of ["title_zh","title","author","basis","article_type","field",
        ...(brief?["summary","reader_note"]:[]),...["pages","topic"].filter(k=>x[k])]){
      assert.ok(x[name].trim().length>0);
      assert.doesNotMatch(x[name],/[<>]|本地预览|待补充/);
    }
    if(x.journal==="Science"){
      assert.match(x.doi,/^10\.1126\/science\.[a-z0-9]+$/);
      assert.equal(x.url,"https://www.science.org/doi/"+x.doi);
    }else{
      assert.match(x.doi,/^10\.1038\/[a-z0-9.-]+$/);
      assert.equal(x.url,"https://www.nature.com/articles/"+x.doi.split("/")[1]);
    }
  }
});

test("Shared entries keep the stable ID and direct reader routes even after weekly turnover",()=>{
  const other=["research-ai-weekly","research-ai-practice","research-craft"]
    .flatMap(f=>require("../data/"+f+".json").items);
  for(const x of items){
    const old=other.find(e=>e.url===x.url);
    if(old)assert.equal(x.id,old.id);
    if(x.craft)assert.ok(x.craft===old.id && x.title===old.title && old.reader);
  }
});

// Synthetic issues deliberately use different dates and only one article type.
const minute=60_000, hour=60*minute;
const checked="2025-02-27T12:00:00+08:00", clock=Date.parse(checked);
function sample(){
  const issue={volume:"88",issue:"123",date:"2025-02-27",count:1,checked_at:checked,coverage:"期刊目录"};
  const row={volume:"88",issue:"123",type:"论文",article_type:"Article",field:"天文学",
    published_date:"2024-01-01",author:"Li",basis:"仅有题录",pages:"55–60"};
  return {issues:{
    Nature:{...issue,url:"https://www.nature.com/nature/volumes/88/issues/123"},
    Science:{...issue,date:"2025-02-20",url:"https://www.science.org/toc/science/88/123"}
  },items:[
    {...row,journal:"Science",id:"s1",doi:"10.1126/science.s1",title:"Star",title_zh:"星光"},
    {...row,journal:"Nature",id:"n1",doi:"10.1038/n1",title:"Galaxy",title_zh:"星系",topic:"星系动力学"}
  ]};
}
test("Current issue membership follows the print issue, independently of the first online date",()=>{
  const d=sample(),stale={...d.items[1],id:"n0",issue:"122",title_zh:"上一期"};
  d.items.unshift(stale);
  const original=JSON.stringify(d);
  const query=q=>groups("journals",{journals:d},q,clock);
  assert.deepEqual(currentIssues(d,clock).items,d.items.slice(1));
  assert.deepEqual(query("上一期"),[]);
  for(const term of ["天文学","55–60","2024-01-01","123","Article"]){
    assert.equal(query(term)[0].facet,"s1,n1");
  }
  assert.equal(query("10.1038/n1")[0].facet,"n1");
  assert.equal(query("星系动力学")[0].facet,"n1");
  assert.equal(query("2025-02-20")[0].facet,"s1");
  assert.equal(JSON.stringify(d),original);
  d.issues.Nature.issue="124";
  d.issues.Nature.url=d.issues.Nature.url.replace("123","124");
  assert.deepEqual(query("星系"),[]);
  d.items.push({...d.items[2],id:"n2",issue:"124",title_zh:"新星系"});
  assert.equal(query("星系")[0].facet,"n2");
});
test("Only the affected journal is withheld at the verification and clock-skew boundaries",()=>{
  for(const [age,allowed] of [[36*hour,true],[36*hour+1,false],[-10*minute,true],[-10*minute-1,false]]){
    const d=sample();
    d.issues.Nature.checked_at=new Date(clock-age).toISOString();
    assert.equal(!!currentIssues(d,clock).issues.Nature,allowed);
    assert.equal(groups("journals",{journals:d},"星",clock)[0].facet,allowed?"s1,n1":"s1");
  }
  assert.deepEqual(currentIssues(sample(),clock+37*hour),{issues:{},items:[]});
});
test("Bad dates, wrong source, missing issue fields or incomplete counts cannot leak through search",()=>{
  for(const invalid of [{date:"2025-02-29"},{date:""},{checked_at:"2025-02-30T00:00:00Z"},
      {checked_at:"2025-02-27"},{checked_at:"2025-02-27T04:00:00"},{checked_at:null},
      {count:0},{count:2},{count:undefined},{volume:""},{issue:""},{url:"https://example.org/"}]){
    const d=sample();
    Object.assign(d.issues.Nature,invalid);
    assert.deepEqual(Object.keys(currentIssues(d,clock).issues),["Science"]);
    assert.equal(groups("journals",{journals:d},"星",clock)[0].facet,"s1");
  }
  for(const bad of [{published_date:"2025-02-31"},{volume:undefined},{issue:null},null]){
    const d=sample();
    d.items[0]=bad&&{...d.items[0],...bad};
    assert.deepEqual(Object.keys(currentIssues(d,clock).issues),["Nature"]);
  }
  for(const d of [null,{}, {...sample(),items:[]}, {...sample(),issues:null}]){
    assert.deepEqual(currentIssues(d,clock),{issues:{},items:[]});
  }
});
test("The same search reloads after ten minutes or earlier when a verified issue expires",async()=>{
  let time=clock,loads=0,flush;
  const node=()=>({children:[],append(...more){this.children.push(...more)},
    replaceChildren(...children){this.children=children},setAttribute(){},removeAttribute(){},
    contains(){return false},insertBefore(){},
    get words(){return [this.textContent,...this.children.map(x=>x.words)].join(" ")}});
  const box=node(),host=node();
  box.parentNode=host;
  const app=vm.createContext({
    Date:class extends Date{static now(){return time}},
    document:{getElementById:id=>id==="relatedSearch"?box:host,createElement:node},
    setTimeout:fn=>{flush=fn},clearTimeout:()=>{flush=null}
  });
  vm.runInContext(file("assets/related-search.js"),app);
  const api=app.RadarRelated.create({load:()=>null,journals:{load:()=>{
    const d=sample();
    if(++loads===2)d.issues.Nature.checked_at=new Date(time-36*hour+minute).toISOString();
    if(loads===3)d.items[1].title_zh="新一期星系";
    return d;
  }}});
  async function search(q){
    api.run("projects",q);
    const cb=flush;flush=null;cb?.();
    await new Promise(resolve=>setImmediate(resolve));
  }
  await search("Galaxy");
  assert.match(box.words,/星系/);
  time+=10*minute-1;
  await search("星系");
  assert.equal(loads,1);
  time++;
  await search("星系");
  assert.equal(loads,2);
  time+=minute+1;
  await search("星系");
  assert.equal(loads,3);
  assert.match(box.words,/新一期星系/);
});

test("Idle searches refresh just the journal matches, even after a background tab wakes",async()=>{
  let time=clock,loads=0,others=0,id=0;
  const events={},timers=new Map();
  const node=()=>({children:[],append(...more){this.children.push(...more)},
    replaceChildren(...children){this.children=children},setAttribute(){},removeAttribute(){},
    contains(){return false},insertBefore(){},
    get words(){return [this.textContent,...this.children.map(x=>x.words)].join(" ")}});
  const box=node(),host=node();box.parentNode=host;
  const listen=(key,fn)=>{events[key]=fn};
  const env=vm.createContext({
    Date:class extends Date{static now(){return time}},
    document:{hidden:false,addEventListener:listen,getElementById:key=>key==="relatedSearch"?box:host,createElement:node},
    addEventListener:listen,
    setTimeout(fn,delay){timers.set(++id,{fn,at:time+delay});return id},
    clearTimeout(key){timers.delete(key)}
  });
  const advance=async ms=>{
    time+=ms;
    for(const [key,timer] of [...timers])if(timer.at<=time){timers.delete(key);timer.fn()}
    await new Promise(resolve=>setImmediate(resolve));
  };
  vm.runInContext(file("assets/related-search.js"),env);
  const data=sample();
  data.issues.Nature.checked_at=new Date(time-36*hour+minute).toISOString();
  const api=env.RadarRelated.create({load:()=>{others++;return null},journals:{load:()=>{loads++;return data}}});
  api.run("projects","星");
  await advance(230);
  const siblings=others;
  assert.match(box.words,/正刊选读 · 2/);
  await advance(minute-230);
  assert.equal(loads,1);
  await advance(1);
  assert.equal(loads,2);
  assert.match(box.words,/正刊选读 · 1/);
  env.document.hidden=true;
  data.issues.Science.issue=data.items[0].issue="124";
  data.issues.Science.url="https://www.science.org/toc/science/88/124";
  data.items[0].title_zh="星光新期";
  await advance(10*minute);
  assert.equal(loads,2);
  env.document.hidden=false;events.visibilitychange();events.pageshow();await advance(0);
  assert.equal(loads,3);
  assert.match(box.words,/星光新期/);
  assert.equal(others,siblings);
  api.stop();
  await advance(10*minute);
  assert.equal(loads,3);
  assert.equal(box.hidden,true);
});

test("Both journal search surfaces share the same versioned refresh code",()=>{
  const rev=file("study/index.html").match(/related-search\.js\?v=[\w-]+/)[0];
  for(const page of ["index.html","app/index.html","app/sw.js","journals/index.html"])
    assert.ok(file(page).includes(rev),page);
  assert.match(file("study/study.js"),/watchJournals/);
});

test("The non-AI journal section can be reached from both readers",()=>{
  const desktop=file("assets/app.js"),mobile=file("app/index.html");
  for(const source of [desktop,mobile])assert.match(source,/journalsHome/);
  const version=file("journals/index.html").match(/guide\.js\?v=([\w-]+)/)[1];
  for(const source of [desktop,mobile,file("app/mobile.js"),file("journals/guide.js")])assert.ok(source.includes(version));
  assert.ok(file("journals/index.html").includes("guide.css?v="+version));
  assert.match(file("journals/guide.js"),/RadarSaved\.portable/);
});
