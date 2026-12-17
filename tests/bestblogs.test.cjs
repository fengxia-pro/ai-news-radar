// node --test tests/bestblogs.test.cjs
const test = require("node:test");
const assert = require("node:assert/strict");
require("../assets/bestblogs.js");
const weekly = globalThis.RadarWeekly;
const old = {
  site_id:"bestblogs", source:"Weekly Newsletter", id:"old-bookmark",
  url:"https://www.bestblogs.dev/en/newsletter/issue117",
  title:"Issue 117 10-16 BestBlogs.dev Issue #117: Into the Real World BestBlogs .dev · Newsletter " + "body ".repeat(1000),
  title_zh:"问题 117 10-16 BestBlogs.dev 问题 #117：走进现实世界 BestBlogs .dev · Newsletter " + "整期原文".repeat(500)
};
const current = {issue:117,title:"走进现实",title_en:"Into the Real World",guide:"怎样核对程序结果？",date_label:"10-16"};

test("legacy daily snapshot and merged story never leak the entire newsletter", () => {
  assert.ok(weekly.isIssue(old));
  assert.ok(weekly.isIssue({primary_item:old}));
  assert.ok(!weekly.isIssue({site_id:"news",url:"https://www.bestblogs.dev/article/117"}));
  const feed = weekly.collection(null,[old,old,{site_id:"elsewhere"}]);
  assert.equal(feed.items.length,1);
  const item = feed.items[0];
  assert.equal(item.title,"走进现实世界");
  assert.equal(item.date_label,"10-16");
  assert.equal(item.summary,"");
  assert.ok(!JSON.stringify(item).includes("Newsletter"));
  assert.ok(!JSON.stringify(item).includes("整期原文"));
});

test("resolve old bookmarks by issue, with no mutation or double counting", () => {
  const snapshot = JSON.stringify(old);
  const feed = weekly.collection({items:[current,current]},[old]);
  const item = weekly.resolveSaved(old,feed);
  assert.equal(feed.items.length,1);
  assert.equal(item.title,"走进现实");
  assert.equal(item.summary,current.guide);
  assert.equal(item.url,"https://www.bestblogs.dev/zh/newsletter/issue117");
  assert.equal(JSON.stringify(old),snapshot);
  assert.equal(weekly.number(old),weekly.number(item));
  for(const q of ["走进现实","117","第 117 期","核对程序","Weekly Newsletter","Into the real world","BestBlogs","10-16"]) {
    assert.ok(weekly.matches(item,q),q);
  }
  assert.ok(!weekly.matches(item,"整期原文"));
  assert.ok(!weekly.matches(item,"机器学习入门"));
});

test("corrupt fields fail closed, links are canonical and there is no made-up date", () => {
  const feed=weekly.collection({items:[
    {issue:118,title:"界".repeat(6000),guide:"https://example.invalid",date_label:"02-30",url:"javascript:alert(1)"},
    {issue:119,title:"Short English title",lang:"en",summary:"长".repeat(9999)},
    null, {issue:-2}, {issue:"118x",url:"https://bad.bestblogs.dev/newsletter/issue118"}
  ]});
  assert.deepEqual(feed.items.map(r=>r.issue),[119,118]);
  assert.equal(feed.items[1].title,"查看本期内容");
  assert.equal(feed.items[1].url,"https://www.bestblogs.dev/zh/newsletter/issue118");
  assert.equal(feed.items[0].url,"https://www.bestblogs.dev/en/newsletter/issue119");
  assert.ok(feed.items.every(r=>!r.date_label&&!r.summary));
});

test("a new edition enters at the top, keeping a ten-issue reading window", () => {
  const items=Array.from({length:11},(_,i)=>({issue:116+i,title:"模拟期号"+i}));
  const feed=weekly.collection({items,status:"retained",last_success:"2026-12-11T00:00:00Z"});
  assert.equal(feed.items.length,10);
  assert.equal(feed.items[0].issue,126);
  assert.equal(feed.items.at(-1).issue,117);
  assert.ok(feed.retained);
  assert.equal(feed.lastSuccess,"2026-12-11T00:00:00Z");
});
