const test=require("node:test");
const assert=require("node:assert/strict");
const fs=require("node:fs"),path=require("node:path");
const topics=require("../study/topics.js");
const {curated,index,lookup,destinations}=require("../study/search.js");
const read=p=>fs.readFileSync(path.join(__dirname,"..",p),"utf8");

test("Every curated route has a destination, an exercise and a check",()=>{
  const craft=new Set(JSON.parse(read("data/research-craft.json")).items.map(x=>x.id));
  const catalog=read("free-skills/index.html");
  const ids=new Set(JSON.parse(catalog.match(/<script id="courseData"[^>]*>([\s\S]+?)<\/script>/)[1]).map(c=>c.id));
  assert.equal(new Set(topics.map(t=>t.id)).size,8);
  for(const t of topics){
    assert.ok(t.task&&t.check&&t.example&&t.title&&t.intro);
    assert.ok(t.columns.length&&t.rows.length&&t.links.length>=5);
    assert.equal(new Set(t.links.map(l=>l[3])).size,t.links.length);
    for(const [type,name,note,to] of t.links){
      assert.ok(type&&name&&note&&destinations(to),to);
      const id=to.split("#")[1];
      if(id?.startsWith("craft/"))assert.ok(craft.has(id.slice(6)),id);
      if(to.includes("../free-skills/")){
        assert.ok(ids.has(id)||/^module[1-6]$/.test(id)||catalog.includes('id="'+id+'"'),id);
      }
    }
  }
});
test("Queries combine words across fields, normalize width and rank title hits",()=>{
  const row={title:"CS193T",group:"AI 公开课",source:"斯坦福",url:"#topics/agents"};
  const other={...row,title:"入口",keywords:"CS-193T"};
  const table=index([other,row,row]);
  assert.deepEqual(lookup(table,"ＣＳ１９３Ｔ 斯坦福"),[row,other]);
  assert.deepEqual(lookup(table,"CS193T 缺失"),[]);
  assert.deepEqual(lookup(table," "),[]);
  assert.equal(lookup(index(curated(topics)),"Skill Loop")[0].url,"#topics/agents");
  assert.equal(lookup(index(curated(topics)),"Nature Science")[0].url,"#topics/journals");
});
test("Flagship journal records come first without treating longer words as the journal",()=>{
  for(const name of ["Nature","Science"]){
    const paper={group:"正刊选读",title:"组会怎么读论文",source:name+" 第 12 期",url:"../journals/index.html#pick=a"};
    const guide={group:"科研基本功",title:"A guide to "+name,url:"#topics/writing"};
    const other={...guide,title:name==="Nature"?"signature":"Neuroscience"};
    const table=index([other,guide,paper]);
    assert.deepEqual(lookup(table,name.toUpperCase()),[paper,guide]);
    assert.deepEqual(lookup(table,name+" 组会"),[paper]);
  }
});
test("Search rejects executable, cross-protocol and invalid targets",()=>{
  for(const to of ["javascript:alert(1)","//a.org/","http://a.org","https://x@y.org","../study/../../file","../data/private","file:///foo","https:\\evil.org"]){
    assert.equal(destinations(to),false,to);
  }
  const cards=curated([],{items:[{title:"读一篇文章",date:"2026-12-24"}]});
  assert.equal(cards[0].url,"#daily/items-0");
});
test("On HTTPS, switching topics or reading a daily pick stays in the same tab",()=>{
  const base="https://ai.manslow.com/study/index.html#topics";
  const source=read("study/study.js").match(/  function link\(parent,text,path,css\)\{[\s\S]*?\n  \}/)[0];
  function anchor(){
    let url;
    return {target:"",set href(value){url=new URL(value,base).href},get href(){return url}};
  }
  const context={search:{destinations},el:anchor,readerURL:path=>path,embedded:false};
  const link=require("node:vm").runInNewContext("("+source+")",context);
  for(const path of ["#topics/journals","#daily/items-0","../free-skills/index.html#cs193t-1"]){
    const a=link(null,"",path);
    assert.equal(a.href,new URL(path,base).href);
    assert.equal(a.target,"",path);
  }
  const external=link(null,"","https://www.nature.com/");
  assert.equal(external.target,"_blank");
  assert.match(external.rel,/noopener/);
  context.embedded=true;
  assert.equal(link(null,"","#topics/agents","match").target,"_top");
});
test("All entry points carry versioned links and maintain mobile view",()=>{
  for(const page of ["index.html","app/index.html","free-skills/index.html","journals/index.html"]){
    const html=read(page);
    assert.equal((html.match(/data-study-search=/g)||[]).length,1);
    for(const tab of ["topics","daily","search"]){
      const suffix=(page==="app/index.html"?"view=mobile&amp;":"")+"v=20261225d#"+tab;
      assert.ok(html.includes("/study/index.html?"+suffix),page+tab);
    }
    assert.ok(html.includes("study-links.js?v=20261225d"));
  }
  for(const file of ["study-links.css","study-links.js"])assert.ok(read("app/sw.js").includes(file+"?v=20261225d"));
});
