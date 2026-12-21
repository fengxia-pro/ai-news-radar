const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const {groups} = require("../assets/related-search.js");
const guides = require("../journals/articles.json");
const {items} = guides;
const file = p => fs.readFileSync(path.join(__dirname, "..", p), "utf8");

test("The journal shelf uses verified original URLs, dates and four separate categories",()=>{
  const types=["论文","新闻","社论","评论"];
  const journals=["Science","Nature"];
  for(const key of ["id","doi","url"])assert.equal(new Set(items.map(r=>r[key])).size, items.length);
  for(const journal of journals)for(const type of types){
    assert.ok(items.some(x=>x.journal===journal && x.type===type));
  }
  for(const x of items){
    assert.ok(journals.includes(x.journal)&&types.includes(x.type));
    assert.match(x.id,/^[a-z0-9.-]+$/);
    assert.equal(new Date(x.published_date).toISOString().slice(0,10),x.published_date);
    assert.ok(x.published_date<=guides.reviewed_at);
    for(const name of ["summary","reader_note","title_zh","title","author","basis","article_type"]){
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
  const hit=groups("journals",{journals:guides},"碱湖");
  assert.equal(hit[0].facet,"science.adx0332");
  assert.equal(groups("journals",{journals:guides},"10.1126/science.adg8487")[0].count,1);
  assert.equal(groups("journals",{journals:guides},"no-such-paper-827").length,0);
});

test("The non-AI journal section can be reached from both readers",()=>{
  const desktop=file("assets/app.js"),mobile=file("app/index.html");
  for(const source of [desktop,mobile])assert.match(source,/journalsHome/);
  const version=file("journals/index.html").match(/guide\.js\?v=([\w-]+)/)[1];
  for(const source of [desktop,mobile,file("app/mobile.js"),file("journals/guide.js")])assert.ok(source.includes(version));
  assert.ok(file("journals/index.html").includes("guide.css?v="+version));
  assert.match(file("journals/guide.js"),/RadarSaved\.portable/);
});
