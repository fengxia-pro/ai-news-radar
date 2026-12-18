// Dependency-free regression checks: node --test tests/frontend.test.cjs
const {test} = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const source = fs.readFileSync(path.join(__dirname, '../assets/app.js'), 'utf8');
function extract(start, end) {
  return source.slice(source.indexOf(start), source.indexOf(end, source.indexOf(start)));
}
function element() {
  return {children: [], style: {}, append(...nodes) {this.children.push(...nodes);},
    appendChild(node) {this.children.push(node);}, set innerHTML(_) {this.children = [];}};
}
function context(extra = {}) {
  return vm.createContext({state: {query: '', activeSection: 'hot', creatorItemsAll: []},
    document: {createElement: element, dispatchEvent() {}}, CustomEvent: class {},
    signalPart: element, AbortSignal, setTimeout, clearTimeout, fetch: async () => ({ok: false}),
    resultCountEl: element(), newsListEl: element(), fmtNumber: String,
    renderSectionSummary() {}, renderListSortTools() {}, ...extra});
}

for (const section of ['model_scores', 'grant_books', 'craft']) {
  test(`pending news frame cannot overwrite ${section}`, () => {
    const frames = [];
    let displayed = '';
    const ctx = context({requestAnimationFrame: fn => frames.push(fn), getFilteredItems: () => [{}],
      currentFilterLabel: () => '', renderLoadingNotice() {}, sortItemsForList: x => x,
      renderSiteGroups() {displayed = 'news';}, renderModelScoreEmbed() {displayed = 'model_scores';},
      renderGrantBookList() {displayed = 'grant_books';},
      renderCraftList() {vm.runInContext('++_renderListToken',ctx);displayed = 'craft';}});
    vm.runInContext('let _renderListToken=0;\n' + extract('function renderList()', 'function rerenderCurrentView()'), ctx);
    vm.runInContext('renderList()', ctx);
    ctx.state.activeSection = section;
    vm.runInContext('renderList()', ctx);
    frames.forEach(fn => fn());
    assert.equal(displayed, section);
  });
}

test('model search filters charts by model or benchmark and handles no match', () => {
  const charts = [];
  const ctx = context({MODEL_SCORE_LEADERBOARD_URL: 'https://example.com', MODEL_SCORE_RESEARCH_IMAGE: '',
    modelScoreTimeText: () => '', renderModelScoreChart: metric => {charts.push(metric.id); return element();}});
  ctx.state.modelScoreData = {research_metrics: [
    {id: 'gpqa', label: 'GPQA', items: [{model: 'Model A'}]},
    {id: 'aime', label: 'AIME 2025', items: [{model: 'Model B'}]},
  ]};
  ctx.URL = URL;
  vm.runInContext(fs.readFileSync(path.join(__dirname, '../assets/reader-utils.js'), 'utf8'), ctx);
  vm.runInContext(extract('function renderModelScoreEmbed()', 'function renderModelScoreChart('), ctx);
  for (const [query, expected] of [['model a', ['gpqa']], ['aime', ['aime']], ['missing', []], ['', ['gpqa', 'aime']]]) {
    charts.length = 0;
    ctx.state.query = query;
    vm.runInContext('renderModelScoreEmbed()', ctx);
    assert.deepEqual(charts, expected);
    assert.equal(ctx.resultCountEl.textContent, `${expected.length} 个科研指标`);
  }
});

test('failed main news request still initializes independent topic views', async () => {
  let rendered = false;
  const ctx = context({updatedAtEl: element(), waytoagiUpdatedAtEl: element(), waytoagiListEl: element(),
    waytoagiWrapEl: element(), renderSourceHealth() {}, renderCoverageStrip() {}, setStats() {},
    renderWaytoagi() {}, rerenderCurrentView() {rendered = true;}});
  for (const name of ['loadNewsData', 'loadWaytoagiData', 'loadSourceStatusData', 'loadDailyBriefData',
    'loadStoriesData', 'loadGrantPolicyData', 'loadGrantBookData', 'loadSlowProfessorData',
    'loadGithubProjectData', 'loadModelScoreData']) ctx[name] = async () => ({items: [{id: 'available'}]});
  ctx.loadNewsData = async () => {throw new Error('HTTP 503');};
  ctx.deskFor = id => ({id: id === 'grant_policy' ? 'funding' : 'library'});
  ctx.displayFreshness = () => {};
  ctx.state.activeSection = 'grant_policy';
  vm.runInContext(extract('const sectionLoads =', 'searchInputEl.addEventListener'), ctx);
  await vm.runInContext('init()', ctx);
  assert.equal(rendered, true);
  assert.equal(ctx.state.newsLoadError, true);
  assert.equal(ctx.state.grantPolicyItems[0].id, 'available');
  assert.equal(ctx.state.slowProfessorItems, undefined);
  await vm.runInContext('Promise.all(sectionParts("slow_professor").map(loadPart))', ctx);
  assert.equal(ctx.state.slowProfessorItems[0].id, 'available');
});

test('a new or renamed edition must not inherit a previous reading guide', () => {
  const text = fs.readFileSync(path.join(__dirname, '../assets/teacher-shelf.js'), 'utf8');
  const match = vm.runInNewContext(text.slice(text.indexOf('function matchedGuide('),
    text.indexOf('function button(')) + '; matchedGuide');
  const guide = {id:'jd-2', title:'文献综述（第二版）', content:'简介', reason:'理由'};
  const ratings = {guides:new Map([[guide.id,guide]])};
  assert.equal(match(ratings, {id:'jd-2',title:guide.title}), guide);
  assert.equal(match(ratings, {id:'jd-3',title:guide.title}), null);
  assert.equal(match(ratings, {id:'jd-2',title:'文献综述（第三版）'}), null);
  assert.equal(match(null, guide), null);
  const version = {...guide, isbn:'9781234567897'};
  assert.equal(match({guides:new Map([[version.id,version]])},{...version,isbn:'9781234567880'}), null);
});

test('shelf topic and edition deep links round-trip without evaluating user input', () => {
  const source = fs.readFileSync(path.join(__dirname, '../assets/teacher-shelf.js'),'utf8');
  const api = vm.runInNewContext(source+'; window.TeacherShelf',{window:{}});
  for(const tag of ['', 'story', 'marketing', 'self', 'students','methods','all','jd','notes','daily','book-26701760']) {
    const {view,topic}=api.route(tag);
    assert.equal(api.facet(view,topic),tag);
  }
  assert.equal(api.route('book-javascript:').topic,'featured');
});

test('invalid scores and duplicate discovery entries never inflate the edition count', () => {
  const source = fs.readFileSync(path.join(__dirname, '../assets/teacher-shelf.js'),'utf8');
  const api = vm.runInNewContext(source+'; window.TeacherShelf',{window:{}});
  const b = {id:'douban-123',title:'教材',count:100,score:8.5};
  const t = {topic:'研究方法',platform:'douban',ok:true,books:[b],checked_at:'2026-12-16T01:00:00Z'};
  const data = {thresholds:{douban:8.5,daily:8.5,jd:98}, min_count:100,topics:[
    {...t,platform:'daily'},t,{...t,books:[b,{...b,id:'x',count:99},{...b,id:'y',score:8.4}]}]};
  assert.equal(api.counts(data).douban,1);
  assert.equal(api.featured(data)[0].id,b.id);
});

test('meeting tab includes the two official series and excludes unrelated events', () => {
  const js=fs.readFileSync(path.join(__dirname,'../assets/funding-meetings.js'),'utf8');
  const meetings=vm.runInNewContext(js+'; window.RadarMeetings',{window:{}});
  assert.equal(meetings.name,'香山会议和双清论坛');
  assert.equal(meetings.kind({site_id:'grant_xssc_news'}),'grant_xssc');
  assert.equal(meetings.localDate({site_id:'grant_xssc_news',grant_topic:'会后报道',published_at:'2026-10-19T16:20:00Z'}),'2026-10-20 发布');
  assert.equal(meetings.kind({site_id:'grant_xssc'}),'grant_xssc');
  assert.equal(meetings.kind({site_id:'grant_shuangqing'}),'grant_shuangqing');
  assert.equal(meetings.kind({site_id:'grant_nsfc',title:'第483期双清论坛召开'}),'grant_shuangqing');
  assert.equal(meetings.kind({grant_source_type:'conference',title:'学术年会'}),'');
  assert.equal(meetings.kind({site_id:'grant_nsfc',title:'国家基金项目指南'}),'');
  assert.equal(meetings.localDate({published_at:'2026-12-14T16:00:00Z'}),'2026-12-15 发布');
  assert.equal(meetings.localDate({site_id:'grant_xssc',grant_topic:'会议动态',published_at:'2026-12-14T16:00:00Z'}),'2026-12-15 开会');
  assert.equal(meetings.localDate({grant_date_status:'unknown'}),'日期待核');
});