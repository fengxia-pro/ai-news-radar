'use strict';
const { test } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const root = path.join(__dirname, '..');
const read = file => fs.readFileSync(path.join(root, file), 'utf8');
const page = read('free-skills/index.html');
const catalog = JSON.parse(page.match(/<script id="catalog" type="application\/json">([\s\S]*?)<\/script>/)[1]);

test('both readers lead to 科研技能（skills） with matching styles and cache versions', () => {
  const desktop = read('index.html'), reader = read('app/index.html');
  const version = page.match(/skills\.css\?v=([\w-]+)/)[1];
  assert.ok(page.includes('skills.js?v=' + version));
  for (const [shell, url] of [[desktop, './free-skills/index.html?'], [reader, '../free-skills/index.html?view=mobile&amp;']]) {
    assert.equal((shell.match(/class="skillsHome"/g) || []).length, 1);
    assert.ok(shell.includes('href="' + url + 'v=' + version + '"'));
    assert.match(shell, /class="skillsHome"[^<]*<svg\b[^]*?<\/svg>科研技能（skills）<\/a>/);
  }
  const style = desktop.match(/assets\/resource-nav\.css\?v=[\w-]+/)[0];
  assert.ok(reader.includes(style) && read('app/sw.js').includes(style));
  assert.doesNotMatch(page, /<form\b|<input[^>]*type="file"|\sdownload\b/);
  assert.match(page, /id="downloads"[^>]*hidden/);
  assert.match(page, /<input id="query" type="search"/);
  assert.match(page, /<script id="catalog" type="application\/json">/);
  assert.doesNotMatch(read('free-skills/skills.js'), /\bfetch\(|\.innerHTML|localStorage|sendBeacon/);
});

const section = id => page.split('<section id="' + id + '"')[1].split('</section>')[0];
const links = html => Array.from(html.matchAll(/<a [^>]*href="([^"]+)"/g), m => new URL(m[1]));
test('paid skills only reference public WeChat pages and explain article access', () => {
  const paid = section('paidList');
  const names = [...paid.matchAll(/<h3>(.*?)<\/h3>/g)].map(m => m[1].replace(/<[^>]+>/g, ''));
  assert.deepEqual(names, [
    '国自然手册配套技能', '国合项目申报手册', '顶刊 SCI 论文构思与写作', '顶刊SCI大综述构思、写作和精修技能',
    '教改项目申报与结题', '教改论文技能', '硕博学位论文修改', '慢老师中文专利技能'
  ]);
  assert.ok(paid.includes('原文含付费内容') && paid.includes('看相关资料'));
  assert.doesNotMatch(paid, /[￥¥]|\bdownload\b|files\/|\.(zip|skill)\b/);
  for (const url of links(paid)) {
    assert.match(url.href, /^https:\/\/mp\.weixin\.qq\.com\/s\/[\w-]+$/);
  }
  assert.equal((paid.match(/class="action"/g) || []).length, (paid.match(/<article /g) || []).length);
});

test('teaching project, paper and patent entries point to three distinct public WeChat article URLs', () => {
  const entries = section('paidList').split('<article ').slice(1).map(s => s.split('</article>')[0]);
  const confirmed = [
    ['教改项目申报与结题', 'XgadaOQ2fVVc1wExZQnLfg'],
    ['教改论文技能', '-3j3aRsS1k4NBHqp0AvOng'],
    ['慢老师中文专利技能', 'qV_eeSjv21WWgGz8r5RYXw']
  ];
  for (const [name, slug] of confirmed) {
    const match = entries.filter(s => s.includes('<h3>' + name + '</h3>'));
    assert.equal(match.length, 1);
    assert.deepEqual(links(match[0]).map(u => u.href), ['https://mp.weixin.qq.com/s/' + slug]);
    assert.doesNotMatch(match[0], /购买|付款|下载|授权率/);
    assert.ok(!section('openList').includes(name));
  }
  assert.doesNotMatch(page, /tempkey=|[?&]token=|\/merchant\//i);
  assert.ok(entries.find(s => s.includes('慢老师中文专利技能')).includes('原文含付费内容'));
});

test('open skills distinguish usage from repository stars and only link to source sites', () => {
  const open = section('openList');
  assert.ok(open.includes('公开评分样本不足'));
  for (const url of links(open)) {
    assert.equal(url.protocol, 'https:');
    assert.ok(['github.com', 'clawhub.ai', 'www.skills.sh'].includes(url.host));
  }
  const entries = [...open.matchAll(/<article data-platform="(\w+)"[^>]*>([\s\S]*?)<\/article>/g)];
  assert.ok(entries.some(([,type]) => type === 'github') && entries.some(([,type]) => type === 'clawhub'));
  for (const [,type,body] of entries) {
    assert.match(body, /<h3>[^<]+<\/h3>/);
    assert.match(body, /<details>[\s\S]*<small>[^<]+<\/small>/);
    assert.match(body, /<span>MIT(?:-0)?<\/span>/);
    assert.doesNotMatch(body, /[★☆]|\bdownload\b|files\/|\.(zip|skill)\b/);
    if (type === 'github') {
      assert.match(body, /单项安装约[\s\S]*仓库收藏/);
      assert.match(body, /https:\/\/github\.com\/[\w.-]+\/[\w.-]+\/tree\/[0-9a-f]{40}\//);
      assert.match(body, /https:\/\/www\.skills\.sh\//);
      assert.doesNotMatch(body, /单项下载/);
    } else {
      assert.equal(type, 'clawhub');
      assert.match(body, /单项下载[\s\S]*单项收藏/);
      assert.match(body, /https:\/\/clawhub\.ai\/[\w.-]+\/skills\//);
      assert.doesNotMatch(body, /仓库收藏/);
    }
  }
  for (const link of page.matchAll(/<a [^>]*href="https:\/\/[^>]*>/g)) {
    assert.ok(link[0].includes('target="_blank" rel="noopener noreferrer"'));
  }
});

test('every free download has instructions, a local package and a unique filename', () => {
  const files = path.join(root, 'free-skills', 'files');
  const names = new Set();
  assert.ok(Array.isArray(catalog));
  for (const skill of catalog) {
    for (const field of ['name', 'purpose', 'tool', 'usage', 'date', 'version', 'file']) {
      assert.ok(typeof skill[field] === 'string' && skill[field].trim(), field);
    }
    assert.match(skill.file, /^[a-z0-9][a-z0-9._-]*\.(zip|skill)$/i);
    assert.match(skill.date, /^\d{4}-\d\d-\d\d$/);
    assert.ok(!names.has(skill.file.toLowerCase()));
    names.add(skill.file.toLowerCase());
    const file = fs.lstatSync(path.join(files, skill.file));
    assert.ok(file.isFile() && file.size > 0);
  }
  const present = fs.existsSync(files) ? fs.readdirSync(files) : [];
  assert.deepEqual(present.sort(), catalog.map(item => item.file).sort());
});

test('the research library groups projects and papers by track and keeps specialist work separate', () => {
  const paid = section('paidList');
  assert.equal(page.match(/<h1 id="title">(.*?)<\/h1>/)[1].replace(/<[^>]+>/g, ''), '科研技能库（实时更新）');
  const entries = [...paid.matchAll(/<article data-skill="([^"]+)" data-task="([^"]+)"/g)];
  assert.equal(new Set(entries.map(m => m[1])).size, entries.length);
  assert.equal(entries.length, (paid.match(/<article\b/g) || []).length);
  for (const [, id, task] of entries) assert.ok(['project', 'paper', 'patent'].includes(task), id);
  const groups = {
    research: [['nsfc','project'],['international','project'],['sci','paper'],['review','paper']],
    teaching: [['edu-project','project'],['edu-paper','paper']],
    specialties: [['thesis','paper'],['patent','patent']]
  };
  for (const [group, expected] of Object.entries(groups)) {
    const marker = group === 'specialties' ? 'class="track specialties"' : 'data-track="' + group + '"';
    const html = paid.split(marker)[1].split('<div class="track')[0];
    assert.deepEqual([...html.matchAll(/<article data-skill="([^"]+)" data-task="([^"]+)"/g)].map(m => m.slice(1)), expected);
  }
  for (const hash of ['paid','projects','papers','patents','free','open','github','clawhub']) {
    assert.ok(page.includes('href="#' + hash + '"'));
  }
  assert.equal((paid.match(/class="pitch"/g) || []).length, entries.length);
  assert.match(page, /<dialog id="skillDetail" aria-labelledby="detailTitle">/);
  assert.ok(page.includes('付费阅读文章不代表已获得技能'));
});

test('the paid international project manual leads to its public guide without charging for the article', () => {
  const url = 'https://mp.weixin.qq.com/s/SAYHPf99h9QWMV7GpPO-jQ';
  const card = section('paidList').split('data-skill="international"')[1].split('</article>')[0];
  assert.ok(card.includes('国际合作项目申报通关指南') && card.includes('国家重点研发计划'));
  assert.ok(card.includes('国合项目手册需付费') && card.includes('看申报指南'));
  assert.doesNotMatch(card, /原文含付费内容|付费阅读|下载|付款/);
  assert.deepEqual(links(card).map(link => link.href), [url]);
  assert.equal(page.split(url).length, 2);
  assert.equal((section('paidList').match(/data-task="project"/g) || []).length, 3);
});

test('research review keeps its own source and only the two designated project-paper pairs link to each other', () => {
  const paid = section('paidList');
  const related = Object.fromEntries([...paid.matchAll(/<article data-skill="([^"]+)"[^>]* data-counterpart="([^"]+)"/g)].map(m => m.slice(1)));
  assert.deepEqual(related, {nsfc:'sci', sci:'nsfc', 'edu-project':'edu-paper', 'edu-paper':'edu-project'});
  const review = paid.split('data-skill="review"')[1].split('</article>')[0];
  assert.ok(review.includes('<h3>顶刊SCI大综述<span class="title-phrase">构思、写作和精修技能</span></h3>'));
  assert.ok(review.includes('aria-label="看技能介绍，顶刊SCI大综述构思、写作和精修技能，新窗口打开"'));
  assert.deepEqual(links(review).map(url => url.href), ['https://mp.weixin.qq.com/s/ZD7otioWqTj5gCr-FyuABQ']);
  assert.equal((paid.match(/data-task="paper"/g) || []).length, 4);
});

test('the decorative library picture is local and has a reserved aspect ratio', () => {
  const art = page.match(/<img class="art" src="([a-z0-9.-]+)" width="(\d+)" height="(\d+)"[^>]*alt="">/);
  assert.ok(art && !art[1].includes('..'));
  assert.ok(fs.statSync(path.join(root, 'free-skills', art[1])).size > 0);
  assert.ok(Number(art[2]) > Number(art[3]) && Number(art[3]) > 0);
  assert.doesNotMatch(page, /<(?:script|img|link)\b[^>]+(?:src|href)="https?:/);
});
