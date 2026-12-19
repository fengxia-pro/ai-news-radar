// No network, no service credentials. Exercise the public reader code, including request races.
const test=require("node:test");
const assert=require("node:assert/strict");
const fs=require("node:fs");
const path=require("node:path");
const vm=require("node:vm");
const read=file=>fs.readFileSync(path.join(__dirname,"..",file),"utf8");

function reader(extra={}){
  const app=vm.createContext({URL,...extra});
  app.window=app;
  for(const name of ["research-craft","research-practice","teacher-shelf","funding-meetings","funding-browser","related-search"]){
    vm.runInContext(read("assets/"+name+".js"),app,{filename:name+".js"});
  }
  return app;
}
const craft={items:[{title:"A discussion",question:"组会上，怎么总是汇报的人在讲？",group:"组会与指导",date:"2026-08-01"}]};
const essays={items:[{title:"组会之我的探案过程",article_theme:"培养学生"}]};
const grants={items:[],calls:{items:require("../scripts/funding-reviewed.json").items.filter(x=>["cycle","water","battery"].includes(x.id))}};
const data={craft,essays,grants,practice:{items:[]},archive:{items:[]},
  shelf:{topics:[],guides:new Map()},books:{items:[{title:"学生指导",real_problem:"如何准备组会"}]}};

test("Real visible sections share their filters with related results; guides and public essays first",()=>{
  const {groups,ranked}=reader().RadarRelated;
  const guides=groups("craft",data,"组会");
  const articles=groups("slow_professor",data,"组会");
  const books=groups("grant_books",data,"组会");
  assert.equal(guides[0].label,"科研基本功 · 导读");
  assert.equal(guides[0].title,craft.items[0].question);
  assert.equal(articles[0].title,essays.items[0].title);
  assert.equal(books[0].facet,"notes");
  const second={...guides[0],facet:"latest",title:"其他相关题录"};
  const ordered=ranked([...guides,second,...books,...articles],"组会");
  assert.deepEqual(Array.from(ordered,x=>x.section),["craft","slow_professor","grant_books","craft"]);
  assert.equal(groups("projects",data,"环境电化学")[0].count,3);
  assert.equal(groups("projects",data,"不存在的任意词").length,0);
  assert.equal(groups("research_ai",data,"组会").length,0);
});

test("Do not double count a reprint or a campus URL under policy",()=>{
  const {groups}=reader().RadarRelated;
  const same={title:"课题讨论",url:"https://www.nsfc.gov.cn/p1/3381/"};
  const testData={grants:{...grants,items:[same,same,{...same,url:grants.calls.items[0].schools.ustb.url}]}};
  assert.equal(groups("grant_policy",testData,"课题")[0].count,1);
});

function component(load){
  const node=()=>({
    children:[],append(...children){this.children.push(...children)},replaceChildren(...children){this.children=children},
    setAttribute(){},removeAttribute(){},contains(){return false},insertBefore(){},
    get text(){return [this.textContent,...this.children.map(n=>n.text)].join(" ")}
  });
  const box=node(),host=node();box.parentNode=node();
  const doc={getElementById:id=>id==="relatedSearch"?box:host,createElement:node};
  let flush;
  const app=reader({document:doc,setTimeout:cb=>{flush=cb},clearTimeout:()=>{flush=null}});
  const api=app.RadarRelated.create({load});
  return {box,api,run:async(active,q)=>{
    api.run(active,q);flush?.();await new Promise(resolve=>setImmediate(resolve));
  }};
}

test("A failed feed is explicit; the other guides can still be read",async()=>{
  const requested=[];
  const {box,run}=component(async k=>{
    requested.push(k);
    if(k==="essays")throw Error("offline");
    return data[k];
  });
  await run("projects","组会");
  assert.match(box.text,/组会上，怎么/);
  assert.match(box.text,/慢老师文章部分数据未能读取/);
  assert.match(box.text,/重新查找/);
  assert.doesNotMatch(box.text,/组会之我的探案过程/);
  assert.equal(requested.some(k=>k.includes("组会")),false);
  await run("saved","收藏中的私人词");
  assert.equal(box.hidden,true);
  assert.equal(requested.length,7);
});

test("Fast edits, clearing and returning never display stale results or store a query in the URL",async()=>{
  let release;
  const delayed=new Promise(resolve=>{release=resolve});
  const {box,api,run}=component(k=>k==="essays"?delayed:data[k]);
  await run("projects","组会");
  assert.match(box.text,/还在查找/);
  await run("grant_policy","环境电化学");
  release(essays);
  await new Promise(resolve=>setImmediate(resolve));
  assert.doesNotMatch(box.text,/组会/);
  assert.match(box.text,/项目申报 · 全部学科 · 3 份/);
  api.remember("#projects","环境电化学");
  assert.equal(api.recall("#projects"),"环境电化学");
  api.remember("#projects","");
  assert.equal(api.recall("#projects"),"");
  await run("grant_policy","");
  assert.equal(box.hidden,true);
  assert.equal(box.children.length,0);
  assert.doesNotMatch(read("assets/related-search.js"),/localStorage|sessionStorage|location\.hash\s*=|fetch\(/);
});

test("Desktop, mobile and offline reader refer to the same versioned search files",()=>{
  const sw=read("app/sw.js");
  for(const file of ["teacher-shelf.js","research-craft.js","related-search.js","related-search.css","funding-browser.js"]){
    const url=read("index.html").split('"').find(x=>x.startsWith("./assets/"+file+"?v="));
    assert.ok(url,file);
    assert.ok(read("app/index.html").includes("."+url),file);
    assert.ok(sw.includes("."+url),file);
  }
  const css=read("assets/funding-browser.js").match(/funding-browser\.css\?v=[\w-]+/)[0];
  assert.ok(sw.includes(css));
  const mobile=read("app/index.html").match(/mobile\.js\?v=[\w-]+/)[0];
  assert.ok(sw.includes(mobile));
});
