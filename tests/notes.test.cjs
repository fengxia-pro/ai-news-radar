const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const read = name => fs.readFileSync(path.join(__dirname, "..", name), "utf8");
const page = read("notes/index.html");

test("notes keep the six chapters, reading tabs, attribution and working public assets", () => {
  assert.doesNotMatch(page, /本地样页|未上线|file:\/\/|localhost/);
  assert.ok(page.includes("化用自罗振宇"));
  assert.ok(page.includes("你在建设网站，网站也在建设你。"));
  assert.ok(page.replace(/<[^>]+>/g, "").includes("你在建设网页，网页也在建设你。"));
  const links = [...page.matchAll(/<a href="#(\w+)"[^>]*>([^<]+)/g)];
  assert.deepEqual(links.slice(0, 6).map(m => m[2]), [
    "慢老师读过的书", "我一直在追问的问题", "组会里的故事",
    "我改变过的判断", "我和AI一起做的事", "科研之外的慢老师"
  ]);
  assert.ok(links.length >= 9);
  for (const [,key] of links) assert.ok(page.includes('<article id="note-' + key + '"'));
  for (const name of ["notes.js", "notes.css"]) {
    assert.ok(page.includes(name + "?v="));
    assert.ok(read("notes/" + name).length);
  }
});

test("notes only link to indexed WeChat articles without paid or pending labels", () => {
  const articles = JSON.parse(read("data/latest-slow-professor-7d.json")).items;
  const links = new Set([...page.matchAll(/href="(https:\/\/mp\.weixin\.qq\.com\/s\/[^"]+)"/g)].map(m => m[1]));
  assert.ok(links.size >= 19);
  for (const url of links) {
    const item = articles.find(x => x.url === url);
    assert.ok(item && item.title, url);
    assert.doesNotMatch(item.title + item.summary, /微信付费阅读|标题待核实/);
  }
});

test("desktop and mobile link to notes and the offline reader uses the current entry files", () => {
  assert.ok(read("assets/app.js").includes('notes.href = "./notes/"'));
  assert.ok(read("app/mobile.js").includes("../notes/?view=mobile"));
  const shell = read("app/index.html");
  const worker = read("app/sw.js");
  const assets = shell.match(/mobile\.(?:js|css)\?v=[\w-]+/g);
  assert.equal(assets.length, 2);
  for (const asset of assets) assert.ok(worker.includes(asset));
});
