"use strict";
const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const vm = require("node:vm");
const {build} = require("../study/daily.js");

// Artificial snapshots keep time-window tests independent of a cloud refresh.
const generated_at="2026-05-12T18:00:00Z";
const now=Date.parse(generated_at)+3600000;
const day=86400000;
const item=(id,title,fields={})=>({
  id,title,source:"样例来源",url:"https://example.org/articles/"+id,published_at:generated_at,...fields
});
const news=(...items)=>({generated_at,window_hours:24,items});
const weeklyItem=(id,task,date,props={})=>({
  id,task,published_date:date,reviewed:true,journal:"Nature Methods",
  title:"Original "+id,title_zh:"标题 "+id,url:"https://www.nature.com/articles/"+id,
  summary:"核读后写的导读",application:"本站应用建议",boundary:"证据范围",evidence_level:"公开摘要",...props
});
const weekly=(...items)=>({items,reviewed_at:"2026-05-12"});
const issue={volume:"600",issue:"101",date:"2026-05-08",count:1,checked_at:generated_at,
  url:"https://www.nature.com/nature/volumes/600/issues/101"};
const paper={id:"abc",journal:"Nature",volume:"600",issue:"101",published_date:"2026-03-22",
  type:"评论",doi:"10.1038/abc",title:"AI and research",title_zh:"用 AI 怎样核查论文？",
  url:"https://www.nature.com/articles/abc",summary:"评论导读",reader_note:"给审稿人的建议",basis:"依据评论的公开段落"};
const journals=(overrides={},row={})=>({issues:{Nature:{...issue,...overrides}},items:[{...paper,...row}]});

test("A digest selects varied research tasks, retains sources and treats unreviewed headlines as leads",()=>{
  const input={now,news:news(
    item("price","新模型降价 99%！"),item("celebrity","AI 研究员发布融资消息"),
    item("1","AI citations",{title_zh:"参考文献如何核实？",summary:"未经核验的原始描述"}),
    item("2","研究经费申请"),item("3","科研编程与统计检验"),item("4","同行评议新规"),
    item("5","智能体成本预算"),item("6","文献综述和资料管理"))};
  const before=JSON.stringify(input),digest=build(input);
  assert.equal(digest.status,"ok");
  assert.equal(digest.date,"2026-05-13","Beijing calendar date of collection");
  assert.equal(digest.generatedAt,generated_at);
  assert.match(digest.summary,/8 条.*4 条/);
  assert.equal(digest.items.length,4);
  assert.equal(new Set(digest.items.map(x=>x.tag)).size,4);
  const lead=digest.items[0];
  assert.equal(lead.title,"参考文献如何核实？");
  assert.equal(lead.original,"AI citations");
  assert.equal(lead.source,"样例来源");
  assert.match(lead.basis,/标题/);
  assert.match(lead.summary,/？$/);
  assert.match(lead.action,/原文/);
  assert.doesNotMatch(JSON.stringify(digest),/未经核验的原始描述|融资消息|模型降价/);
  assert.deepEqual(build(input),digest);
  assert.equal(JSON.stringify(input),before);
});

test("Only a matching brief may prioritize a current headline, never add an unrelated item",()=>{
  const input={now,news:news(item("x","文献检索"),item("y","文献去重"))};
  const brief={generated_at,items:[{primary_url:"https://example.org/articles/y?utm_medium=daily"},item("z","论文润色")]};
  const fresh=build({...input,brief});
  assert.deepEqual(fresh.items.map(x=>x.title),["文献去重"]);
  const mixed=build({...input,brief:{...brief,generated_at:"2026-05-11T18:00:00Z"}});
  assert.deepEqual(mixed.items.map(x=>x.title),["文献检索"]);
  assert.match(mixed.notices.join(""),/批次/);
});

test("Changing the cloud snapshot changes the digest without carrying forward earlier results",()=>{
  const tomorrow=new Date(now+day).toISOString();
  const changed=build({now:now+day,news:{...news(
    item("old","文献检索"),
    item("a","论文数据异常如何核实",{published_at:tomorrow}),
    item("b","How scientists use AI in the lab",{published_at:tomorrow}),
    item("c","检索增强生成",{published_at:tomorrow}),
    item("d","智能体预算管理",{published_at:tomorrow,url:"https://example.org/articles/c?from=rss"})
  ),generated_at:tomorrow}});
  assert.deepEqual(changed.items.map(x=>x.tag),["论文数据核查","科研分工","资料溯源"]);
  assert.equal(changed.date,"2026-05-14");
  for (const row of changed.items) assert.ok(Object.values(row).every(v=>typeof v==="string"));
});

test("No current lead for invalid, stale, future, retained, archived or discovery-only rows",()=>{
  const rows=[
    null,{},{published_at:"2026-05-10T10:00:00Z"},{published_at:null,first_seen_at:generated_at},
    {published_at:"2026-05-12T18:00:01Z"},{published_at:"2026-05-12"},{published_at:"2026-04-31T20:00:00Z"},
    {retained_at:generated_at},{ai_is_related:false},{url:"https://example.org/releases/2025/03/report.html"},
    {url:"javascript:alert('unsafe')"},{url:"https://person@example.org/posts"},
    {url:"https://example.org/private?token=value"},{url:"https://www.techmeme.com/topic/1"}
  ];
  const filtered=build({now,news:news(null,{},...rows.slice(2).map((row,i)=>item(String(i),"文献检索",row)))});
  assert.equal(filtered.status,"empty");
  assert.deepEqual(filtered.items,[]);
  assert.equal(build({now,news:news()}).status,"empty");
  assert.equal(build({now}).status,"unavailable");
  assert.equal(build({now,news:{...news(),generated_at:"2026-05-13T20:00:00Z"}}).status,"unavailable");
  assert.equal(build({now,news:{...news(),window_hours:168}}).status,"unavailable");
  assert.equal(build({now,news:{...news(),items:{}}}).status,"unavailable");
  const stale=build({now:now+day,news:news(item("1","实验设计"))});
  assert.equal(stale.status,"stale");
  assert.equal(stale.items.length,0);
  assert.match(stale.summary,/超过 24 小时/);
});

test("Seven New York dates, reviewed material only, with URL and task deduplication",()=>{
  const data=weekly(
    weeklyItem("old","旧文","2026-05-05"),weeklyItem("edge","审稿","2026-05-06"),
    weeklyItem("new","写作","2026-05-12"),weeklyItem("same","写作","2026-05-12"),
    weeklyItem("tomorrow","绘图","2026-05-13"),weeklyItem("na","投稿","2026-05-12",{reviewed:false}),
    weeklyItem("wrong","综述","2026-05-12",{url:"https://www.nature.com.example.com/articles/wrong"}),
    weeklyItem("missing","查新","2026-05-12",{evidence_level:""}),
    weeklyItem("alias","别名","2026-05-12",{url:"https://nature.com/articles/new?utm_campaign=test"})
  );
  const d=build({now,weekly:data,news:news(item("new","参考文献",{url:"https://www.nature.com/articles/new"}))});
  assert.deepEqual(d.weekly.map(x=>x.tag),["写作","审稿"]);
  assert.equal(d.weekly[0].summary,"核读后写的导读");
  assert.equal(d.weekly[0].action,"本站应用建议");
  assert.equal(d.weekly[0].boundary,"证据范围");
  assert.equal(d.weekly[0].basis,"公开摘要");
  assert.equal(d.items.length,0);
  assert.equal(build({now:now+7*day,weekly:data}).weekly.length,0);
});

test("Journal cards keep the issue date separate from original publication and require a verified issue",()=>{
  const d=build({now,journals:journals()});
  assert.equal(d.status,"unavailable","no daily feed");
  assert.equal(d.journals.length,1);
  assert.equal(d.journals[0].date,paper.published_date);
  assert.match(d.journals[0].tag,/600 卷 101 期/);
  assert.match(d.journals[0].boundary,/2026-05-08/);
  for (const source of [
    journals({checked_at:"2026-05-11T06:59:59Z"}),journals({count:2}),journals({url:"https://example.com/"}),
    journals({},{type:"更正"}),journals({},{summary:null}),journals({},{doi:"10.1038/not-this-article"}),
    journals({},{url:"https://example.com/articles/abc"}),journals({},{published_date:"2026-05-19"}),
    journals({},{title:"Paper",title_zh:"材料实验方法"}),{items:[null],issues:{}},{}
  ]) assert.deepEqual(build({now,journals:source}).journals,[]);
});

test("Browser entry has no network requirement and a missing optional journal helper fails closed",()=>{
  const env=vm.createContext({URL});
  vm.runInContext(fs.readFileSync(require.resolve("../study/daily.js"),"utf8"),env);
  const result=env.RadarDaily.build({now,news:news(item("a","同行评议")),journals:journals()});
  assert.equal(result.items.length,1);
  assert.equal(result.journals.length,0);
  assert.match(result.notices.join(""),/正刊/);
});

test("The standalone browser uses the existing journal eligibility checks for both titles",()=>{
  const context=vm.createContext({URL});
  for (const source of ["../assets/related-search.js","../study/daily.js"]) {
    vm.runInContext(fs.readFileSync(require.resolve(source),"utf8"),context);
  }
  const data=journals();
  data.issues.Science={...issue,url:"https://www.science.org/toc/science/600/101"};
  data.items.push({...paper,journal:"Science",doi:"10.1126/science.demo",url:"https://www.science.org/doi/10.1126/science.demo",id:"science.demo"});
  const result=context.RadarDaily.build({now,journals:data});
  assert.deepEqual(Array.from(result.journals,x=>x.source),["Nature","Science"]);
  assert.ok(result.journals.every(row=>row.date===paper.published_date));
});
