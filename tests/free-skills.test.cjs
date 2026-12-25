'use strict';
const { test } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const { createHash } = require('node:crypto');
const path = require('node:path');
const root = path.join(__dirname, '..');
const read = file => fs.readFileSync(path.join(root, file), 'utf8');
const page = read('free-skills/index.html');
const script = read('free-skills/skills.js');
const catalog = JSON.parse(page.match(/<script id="catalog" type="application\/json">([\s\S]*?)<\/script>/)[1]);
const courses = JSON.parse(page.match(/<script id="courseData" type="application\/json">([\s\S]*?)<\/script>/)[1]);

test('both readers lead to 科研技能与课程 with matching styles and cache versions', () => {
  const desktop = read('index.html'), reader = read('app/index.html');
  const version = page.match(/skills\.css\?v=([\w-]+)/)[1];
  assert.ok(page.includes('skills.js?v=' + version));
  for (const [shell, url] of [[desktop, './free-skills/index.html?'], [reader, '../free-skills/index.html?view=mobile&amp;']]) {
    assert.equal((shell.match(/class="skillsHome"/g) || []).length, 1);
    assert.ok(shell.includes('href="' + url + 'v=' + version + '"'));
    assert.match(shell, /class="skillsHome"[^<]*<svg\b[^]*?<\/svg>科研技能与课程<\/a>/);
  }
  const style = desktop.match(/assets\/resource-nav\.css\?v=[\w-]+/)[0];
  assert.ok(reader.includes(style) && read('app/sw.js').includes(style));
  assert.doesNotMatch(page, /<form\b|<input[^>]*type="file"|\bunsafe-inline\b|<style\b|\son\w+=/);
  assert.match(page, /Content-Security-Policy/);
  assert.match(page, /default-src 'self'/);
  assert.match(page, /id="downloads"[^>]*hidden/);
  assert.match(page, /<input id="query" type="search"/);
  assert.match(page, /<script id="catalog" type="application\/json">/);
  assert.doesNotMatch(script, /\bfetch\(|\.innerHTML|localStorage|sendBeacon/);
});

const section = id => page.split('<section id="' + id + '"')[1].split('</section>')[0];
const links = html => Array.from(html.matchAll(/<a [^>]*href="([^"]+)"/g), m => new URL(m[1]));

test('the original six-module course links to four distinct articles and the matching paid resources', () => {
  assert.equal((page.match(/<section id="lesson"/g) || []).length, 1);
  const lesson = section('lesson');
  assert.match(lesson, /<h2 id="lessonName">智能体助力科研<\/h2>/);
  assert.match(lesson, /6\s*个模块[\s\S]*18\.5\s*小时[\s\S]*106\s*个学习单元/);
  assert.match(lesson, /112\s*个视频/);
  const expected = [
    ['完整课表', 'NxMwFPWGczG2Paj-6xafMg'],
    ['课程卡片', 'CFY_am3Fl0GaJizfDr60wg'],
    ['学习方法', '0eUdK5RsvDAUrcc2q11-YQ'],
    ['开课缘起', 'Ef-6FVsDsNJMxY76yQ8ClQ']
  ];
  const readings = [...lesson.matchAll(/<a [^>]*href="(https:[^"]+)"[^>]*>([\s\S]*?)<\/a>/g)];
  assert.equal(readings.length, expected.length);
  for (const [label, slug] of expected) {
    const url = 'https://mp.weixin.qq.com/s/' + slug;
    const matches = readings.filter(([, href]) => href === url);
    assert.equal(matches.length, 1, label);
    assert.ok(matches[0][2].includes(label));
  }
  const modules = [...lesson.matchAll(/<li\b[^>]*>([\s\S]*?)<\/li>/g)];
  assert.equal(modules.length, 6);
  assert.match(modules[3][1], /href="#open"/);
  const paired = {};
  for (const [tag, id] of section('paidList').matchAll(/<article data-skill="([^"]+)"[^>]*>/g)) {
    const number = tag.match(/data-module="(\d+)"/)?.[1];
    if (number) paired[id] = Number(number);
  }
  assert.deepEqual(paired, {sci: 6, review: 5});
  for (const [id, number] of Object.entries(paired)) {
    assert.ok(modules[number - 1][1].includes('data-preview="' + id + '"'));
  }
});

test('CS193T keeps its playlist, course site and assignments under one university course', () => {
  for (const name of ['courses', 'manslow', 'university']) {
    assert.ok(page.includes('href="#' + name + '"'));
  }
  for (const source of ['course', 'manslow', 'university']) {
    assert.ok(page.includes('data-count="' + source + '"'));
  }
  const university = section('universityCourses');
  assert.equal((university.match(/class="public-course"/g) || []).length, 1);
  assert.match(university, /高校公开课[\s\S]*斯坦福大学[\s\S]*Thinking with AI[\s\S]*CS193T[\s\S]*Cynthia Bailey/);
  assert.match(university, /视频和作业公开，修学分需付费/);
  assert.doesNotMatch(university, /<article\b|<iframe\b|微信|咨询|wechat|data-skill|download\b/);
  const urls = [
    'https://www.youtube.com/playlist?list=PLDrJO3v_iAZY',
    'https://web.stanford.edu/class/cs193t/',
    'https://web.stanford.edu/class/cs193t/assignments/'
  ];
  for (const url of urls) assert.equal(page.split('href="' + url + '"').length - 1, 1);
  for (const key of ['lesson', 'paidList', 'openList']) assert.doesNotMatch(section(key), /CS193T|I7zvCSGMkoc/i);
});

test('the nine Stanford recordings stay paired with their dated slides and original lecture pages', () => {
  const course=section('universityCourses');
  const items=[...course.matchAll(/<li id="cs193t-(\d+)"[^>]*>([\s\S]*?)<\/li>/g)];
  const videos=["I7zvCSGMkoc","Qhf1mp74tbk","8Ok6ZYILp2Q","PeRJkvzIEts","ho00IesajkY","0Uk4uLjuEeY","l07K2cdLofM","RMt6D0oxBDg","QCv-HMzsJ9U"];
  const slugs=["01-welcome","02-prompting","03-context","04-research-guests","05-agents","06-control-ai","07-budget","08-learning","09-copyright"];
  const dates=['09-22','09-29','10-06','10-13','10-20','10-27','11-10','11-17','12-01'];
  const archive='https://web.stanford.edu/class/archive/cs/cs193t/cs193t.1272/';
  assert.equal(items.length,9);
  const decks=new Set();
  for (const [i,[,number,body]] of items.entries()) {
    assert.equal(Number(number),i+1);
    assert.ok(body.includes('datetime="2026-'+dates[i]+'"'));
    assert.ok(body.includes('href="#cs193t-'+number+'"'));
    assert.match(body,/<h3>[^<]+<\/h3>\s*<p>[^<]+<\/p>/);
    const external=links(body.split('class="lecture-links"')[1]);
    assert.equal(external.length,3);
    assert.equal(external[0].href,'https://www.youtube.com/watch?v='+videos[i]);
    assert.match(external[1].href,/^https:\/\/docs\.google\.com\/presentation\/d\/[\w-]+\/edit\?usp=sharing$/);
    decks.add(external[1].href);
    assert.equal(external[2].href,archive+'lectures/'+slugs[i]+'/');
  }
  assert.equal(decks.size,9);
  const work=course.split('<details id="csWork">')[1];
  const groups=[...work.matchAll(/<li>([\s\S]*?)<\/li>/g)];
  assert.equal(groups.length,9);
  for (const [i,[,group]] of groups.entries()){
    const optional=i===3||i===4;
    assert.equal(group.includes('二选一'),optional);
    const tasks=links(group);
    assert.equal(tasks.length,optional?2:1);
    tasks.forEach((u,j)=>assert.ok(u.href.startsWith(archive+'assignments/'+(i+1)+(optional?'ab'[j]:'')+'-')));
  }
  for(const path of ['rubric','posters','early_advice','important_dates']){
    assert.ok(work.includes(archive+'final_project/'+path+'/'));
  }
});

test('the public directory keeps course sources, paired videos, Chinese guides and original numbering', () => {
  assert.equal(courses.length, 20);
  assert.equal(new Set(courses.map(c => c.id)).size, courses.length);
  const groups = {};
  const videos = new Set(), guides = new Set();
  for (const c of courses) {
    assert.match(c.id, /^[a-z0-9-]+$/);
    assert.equal(c.url, 'https://digest.hustwj.com/course/' + c.id);
    assert.ok(c.title && c.intro && c.lessons.length && c.term);
    const group = groups[c.source] ??= [0,0];
    group[0]++;
    group[1] += c.lessons.length;
    for (const item of c.lessons) {
      assert.match(item.youtube, /^https:\/\/www\.youtube\.com\/watch\?v=[\w-]{11}$/);
      assert.match(item.url, /^https:\/\/digest\.hustwj\.com\/youtube\/.+/);
      assert.ok(item.title && /^(\d\d|＋)$/.test(item.label));
      videos.add(item.youtube);
      guides.add(item.url);
    }
  }
  assert.deepEqual(groups, {Stanford:[14,148], CMU:[1,21], Princeton:[1,23], HKU:[1,15],
    'Sebastian Raschka':[2,15], 'Nathan Lambert':[1,21]});
  assert.equal(videos.size, 243);
  assert.equal(guides.size, 243);
  const lectures = code => courses.find(c => c.code === code).lessons;
  assert.deepEqual(lectures('CS230').map(l => l.label), ['08']);
  assert.deepEqual(lectures('DATA8014').slice(0,2).map(l => l.label), ['01','01']);
  assert.deepEqual(lectures('CS193T').map(l => l.youtube),
    [...section('universityCourses').matchAll(/class="play" href="([^"]+)"/g)].map(m => m[1]));
  assert.match(section('universityCourses'), /href="https:\/\/digest.hustwj.com\/courses"/);
});

test('every public course has a starting point and every recording has one short reading', () => {
  const local = [], summaries = new Set(), starts = new Map();
  for (const course of courses) {
    const {audience, first, reason} = course.guide;
    assert.ok(audience.trim() && reason.trim(), course.id);
    assert.ok(Number.isInteger(first) && first > 0 && first <= course.lessons.length, course.id);
    starts.set(course.code, course.lessons[first-1]);
    for (const [index, item] of course.lessons.entries()) {
      const route = course.id + '-' + (index+1);
      assert.notEqual(Boolean(item.summary), Boolean(item.takeaway), route);
      if (item.summary) {
        const article = new URL(item.url);
        assert.equal(item.summary, article.origin + '/summary' + article.pathname, route);
        summaries.add(item.summary);
      } else {
        assert.ok(item.takeaway.trim() && !item.takeaway.includes('http'), route);
        local.push(route);
      }
    }
  }
  assert.equal(summaries.size, 239);
  assert.deepEqual(local, ['stanford-cs153-11', 'stanford-cs153-12', 'stanford-engr319-1', 'lambert-post-training-10']);
  assert.equal(starts.get('CS193T').youtube,'https://www.youtube.com/watch?v=PeRJkvzIEts');
  assert.equal(starts.get('CS230').label,'08');
  assert.equal(starts.get('CS329Z').label,'12');
});

test('course search has a handoff to the research site and skill links have unambiguous destinations', () => {
  const version = page.match(/skills\.css\?v=([\w-]+)/)[1];
  assert.ok(page.includes('../assets/study-links.js?v=' + version));
  const navigation = page.match(/<nav class="study-nav"[^>]*>([\s\S]*?)<\/nav>/)[1];
  for (const [route, text] of [['search','全站搜索'], ['topics','科研专题库'], ['daily','AI 科研日报']]) {
    assert.ok(navigation.includes('href="../study/index.html?v=' + version + '#' + route + '"'));
    assert.ok(navigation.includes(text));
  }
  assert.match(navigation, /#search" data-study-search="query"/);
  const paid = [...section('paidList').matchAll(/<article data-skill="([^"]+)"[^>]*? id="([^"]+)"/g)];
  assert.equal(paid.length,10);
  for (const [,skill,id] of paid) assert.equal(id,'tool-'+skill);
  const selected = [...section('openList').matchAll(/<article data-platform="[^"]+" id="([^"]+)"/g)];
  assert.deepEqual(selected.map(m=>m[1]),['skill-loop','obsidian-markdown','scientific-critical-thinking','word','excel','powerpoint']);
  const ids = [...page.matchAll(/\sid="([^"]+)"/g)].map(m=>m[1]);
  const destinations = ids.concat(courses.flatMap(c=>[c.id, ...c.lessons.map((_,i)=>c.id+'-'+(i+1))]));
  assert.equal(new Set(destinations).size,destinations.length);
});

test('course and skills share the approved WeChat friend card as the only static download', () => {
  for (const id of ['consult', 'askSkills']) {
    const tag = page.match(new RegExp('<button [^>]*id="' + id + '"[^>]*>'))[0];
    assert.match(tag, /aria-controls="wechatDialog"/);
    assert.match(tag, /aria-haspopup="dialog"/);
  }
  assert.match(page, /<dialog id="wechatDialog"[^>]*aria-labelledby="wechatTitle"/);
  assert.match(page, /添加慢老师微信/);
  assert.match(script, /微信咨询/);
  assert.match(script, /手册需单独购买/);
  assert.doesNotMatch(page + script, /公众号咨询|关注公众号|公众号二维码|manslow-wechat-258\.jpg/);
  const photo = '../assets/images/manslow-wechat-contact-v08.jpg';
  const images = page.match(/<img [^>]*id="friendCode"[^>]*>/g);
  assert.equal(images.length, 1);
  assert.ok(images[0].includes('src="' + photo + '"'));
  const downloads = page.match(/<[^>]*\sdownload\b[^>]*>/g);
  assert.equal(downloads.length, 1);
  assert.match(downloads[0], /^<a [^>]*id="saveWechat"/);
  assert.ok(downloads[0].includes('href="' + photo + '"'));
  // Guard against accidentally restoring the public-account QR or re-encoding the card.
  const jpg = fs.readFileSync(path.join(root, 'free-skills', photo));
  assert.equal(createHash('sha256').update(jpg).digest('hex'), 'ed57a24d1539b7637466b21a1d0e72ede583a20db2b0ae7570ccc67fd403b9e2');
});

test('paid skills only reference public WeChat pages and explain article access', () => {
  const paid = section('paidList');
  const names = [...paid.matchAll(/<h3>(.*?)<\/h3>/g)].map(m => m[1].replace(/<[^>]+>/g, ''));
  assert.deepEqual(names, [
    '国自然面上、青年与地区项目', '人才类项目申报手册', '国合项目申报手册', '国家重点研发计划（国内）',
    '教改项目申报与结题', '顶刊 SCI 论文构思与写作', '顶刊SCI大综述构思、写作和精修技能',
    '教改论文技能', '慢老师中文专利技能', '硕博学位论文修改'
  ]);
  assert.ok(paid.includes('原文含付费内容') && paid.includes('看相关资料'));
  assert.doesNotMatch(paid, /[￥¥]|\bdownload\b|files\/|\.(zip|skill)\b/);
  for (const url of links(paid)) {
    assert.match(url.href, /^https:\/\/mp\.weixin\.qq\.com\/s\/[\w-]+$/);
  }
  for (const [card, id] of paid.matchAll(/<article data-skill="([^"]+)"[^>]*>[\s\S]*?<\/article>/g)) {
    const contactOnly = ['talent', 'domestic'].includes(id);
    assert.equal((card.match(/class="action"/g) || []).length, contactOnly ? 0 : 1, id);
    if (contactOnly) {
      assert.match(card, /微信/);
      assert.deepEqual(links(card), []);
    }
  }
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
    assert.ok(['github.com', 'clawhub.ai', 'www.skills.sh', 'www.youtube.com', 'www.skool.com'].includes(url.host));
  }
  const entries = [...open.matchAll(/<article data-platform="(\w+)"[^>]*>([\s\S]*?)<\/article>/g)];
  assert.equal(entries.length, 6);
  assert.equal(entries.filter(([,type]) => type === 'skool').length, 1);
  assert.equal(entries.filter(([,type]) => type === 'github').length, 2);
  assert.equal(entries.filter(([,type]) => type === 'clawhub').length, 3);
  for (const [,type,body] of entries) {
    assert.match(body, /<h3>[^<]+<\/h3>/);
    if (type === 'skool') {
      assert.match(body, /Skill Loop/);
      assert.doesNotMatch(body, /MIT|单项安装|单项下载|仓库收藏/);
      continue;
    }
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
    assert.match(link[0], /\btarget="_blank"/);
    assert.match(link[0], /\brel="noopener noreferrer"/);
  }
});

test('Skill Loop appears once under 开源精选 with Skool filters and the original demonstration and classroom', () => {
  const open = section('openList');
  const card = open.match(/<article data-platform="skool" id="skill-loop"[^>]*>([\s\S]*?)<\/article>/)[1];
  assert.equal((page.match(/id="skill-loop"/g) || []).length, 1);
  assert.equal((page.match(/href="#skool"/g) || []).length, 2);
  assert.ok(open.indexOf('id="skill-loop"') < open.indexOf('data-platform="github"'));
  assert.doesNotMatch(page, /Skill Loop 等免费技能/);
  for (const word of ['Skill Loop', 'Nate Herk', 'Claude Code', '副本', '对照组', 'YouTube', '登录', '社区']) {
    assert.ok(card.includes(word), word);
  }
  assert.deepEqual(links(card).map(url => url.href), [
    'https://www.youtube.com/watch?v=79WJ0YNDY6E',
    'https://www.skool.com/ai-automation-society/classroom/2f7c4aea?md=e2f9e894d2254400984e45b145ddfdad'
  ]);
  for (const [a] of card.matchAll(/<a [^>]*>/g)) {
    assert.match(a, /target="_blank"/);
    assert.match(a, /rel="noopener noreferrer"/);
  }
  assert.doesNotMatch(card, /开源|\bdownload\b|files\/|\.zip\b|<iframe\b/);
  assert.doesNotMatch(section('freeList') + section('paidList'), /Skill Loop|79WJ0YNDY6E/);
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

test('the research library separates project, publication, patent and degree tasks', () => {
  const paid = section('paidList');
  assert.equal(page.match(/<h1 id="title">(.*?)<\/h1>/)[1].replace(/<[^>]+>/g, ''), '科研技能与课程');
  const entries = [...paid.matchAll(/<article data-skill="([^"]+)" data-task="([^"]+)"/g)];
  assert.equal(new Set(entries.map(m => m[1])).size, entries.length);
  assert.equal(entries.length, (paid.match(/<article\b/g) || []).length);
  assert.equal(entries.length, 10);
  for (const [, id, task] of entries) assert.ok(['project', 'paper', 'patent', 'degree'].includes(task), id);
  const groups = {
    projects: [['nsfc','project'],['talent','project'],['international','project'],['domestic','project'],['edu-project','project']],
    papers: [['sci','paper'],['review','paper'],['edu-paper','paper']],
    patents: [['patent','patent']],
    degrees: [['thesis','degree']]
  };
  for (const [group, expected] of Object.entries(groups)) {
    const marker = 'data-track="' + group + '"';
    const html = paid.split(marker)[1].split('<div class="track')[0];
    assert.deepEqual([...html.matchAll(/<article data-skill="([^"]+)" data-task="([^"]+)"/g)].map(m => m.slice(1)), expected);
  }
  for (const hash of ['all','courses','paid','projects','papers','patents','degrees','free','open','github','clawhub']) {
    assert.ok(page.includes('href="#' + hash + '"'));
  }
  assert.equal((paid.match(/class="pitch"/g) || []).length, entries.length);
  assert.match(page, /<dialog id="skillDetail" aria-labelledby="detailTitle">/);
  assert.match(page, /付费阅读文章不代表已获得技能|文章、手册和技能包的获取方式可能不同/);
});

test('the paid international project manual leads to its public guide without charging for the article', () => {
  const url = 'https://mp.weixin.qq.com/s/SAYHPf99h9QWMV7GpPO-jQ';
  const card = section('paidList').split('data-skill="international"')[1].split('</article>')[0];
  assert.ok(card.includes('国际合作项目申报通关指南') && card.includes('国家重点研发计划'));
  assert.ok(card.includes('国合项目手册需付费') && card.includes('看申报指南'));
  assert.doesNotMatch(card, /原文含付费内容|付费阅读|下载|付款/);
  assert.deepEqual(links(card).map(link => link.href), [url]);
  assert.equal(page.split(url).length, 2);
  assert.equal((section('paidList').match(/data-task="project"/g) || []).length, 5);
});

test('research review keeps its own source and only the two designated project-paper pairs link to each other', () => {
  const paid = section('paidList');
  const related = Object.fromEntries([...paid.matchAll(/<article data-skill="([^"]+)"[^>]* data-counterpart="([^"]+)"/g)].map(m => m.slice(1)));
  assert.deepEqual(related, {nsfc:'sci', sci:'nsfc', 'edu-project':'edu-paper', 'edu-paper':'edu-project'});
  const review = paid.split('data-skill="review"')[1].split('</article>')[0];
  assert.ok(review.includes('<h3>顶刊SCI大综述<span class="title-phrase">构思、写作和精修技能</span></h3>'));
  assert.ok(review.includes('aria-label="看技能介绍，顶刊SCI大综述构思、写作和精修技能，新窗口打开"'));
  assert.deepEqual(links(review).map(url => url.href), ['https://mp.weixin.qq.com/s/ZD7otioWqTj5gCr-FyuABQ']);
  assert.equal((paid.match(/data-task="paper"/g) || []).length, 3);
});

test('the decorative library picture is local and has a reserved aspect ratio', () => {
  const art = page.match(/<img class="art" src="([a-z0-9.-]+)" width="(\d+)" height="(\d+)"[^>]*alt="">/);
  assert.ok(art && !art[1].includes('..'));
  assert.ok(fs.statSync(path.join(root, 'free-skills', art[1])).size > 0);
  assert.ok(Number(art[2]) > Number(art[3]) && Number(art[3]) > 0);
  assert.doesNotMatch(page, /<(?:script|img|link)\b[^>]+(?:src|href)="https?:/);
});
