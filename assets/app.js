const state = {
  itemsAi: [],
  periodicals: {items: []},
  itemsAll: [],
  itemsAllRaw: [],
  creatorItemsAi: [],
  creatorItemsAll: [],
  creatorWindowDays: 7,
  grantPolicyData: null,
  grantPolicyItems: [],
  grantPolicySources: [],
  grantPolicyReferenceSources: [],
  grantBookData: null,
  grantBookItems: [],
  slowProfessorData: null,
  slowProfessorItems: [],
  slowProfessorConfirmedEntries: [],
  slowProfessorSources: [],
  githubProjectData: null,
  githubProjectItems: [],
  githubProjectSources: [],
  researchAiData: null,
  practiceArchive: null,
  practiceView: "weekly",
  shelfData: null,
  shelfView: "douban",
  shelfTopic: "featured",
  craftFacet: "",
  craftData: null,
  modelScoreData: null,
  modelScoreItems: [],
  statsAi: [],
  totalAi: 0,
  totalRaw: 0,
  totalAllMode: 0,
  allDedup: true,
  allDataLoaded: false,
  allDataUrl: "data/latest-24h-all.json",
  allDataPromise: null,
  siteFilter: "",
  authorFilter: "",
  query: "",
  mode: "ai",
  waytoagiMode: "today",
  waytoagiData: null,
  sourceStatus: null,
  newsLoadError: false,
  generatedAt: null,
  dailyBrief: null,
  storiesMerged: null,
  storiesDataUrl: "data/stories-merged.json",
  activeSection: "grant_policy",
  grantGroup: "",
  projectPath: "",
  newsChannel: "",
  grantNotes: new Map(),
  boleView: "timeline",
  boleExpanded: false,
  listSort: "priority",
  sourceTypeFilter: "",
  signalLevelFilter: "",
  siteGroupsExpanded: false,
  xAuthorsExpanded: false,
};

const statsEl = document.getElementById("stats");
const siteSelectEl = document.getElementById("siteSelect");
const sitePillsEl = document.getElementById("sitePills");
const newsListEl = document.getElementById("newsList");
const updatedAtEl = document.getElementById("updatedAt");
const sourceStatusPillEl = document.getElementById("sourceStatusPill");
const stickySummaryTextEl = document.getElementById("stickySummaryText");
const searchInputEl = document.getElementById("searchInput");
let relatedJump=false,projectQuery;
const relatedSearch=globalThis.RadarRelated?.create({
  journals: {path:"./journals/?v=journals-20261221b", load:()=>RadarPractice.fetchData("./journals/articles.json?v=journals-20261221b")},
  async load(key,retry){
    if(retry&&failedSections.has(key)){
      sectionLoads.delete(key);failedSections.delete(key);settledSections.delete(key);
    }
    await loadPart(key);
    return ({craft:state.craftData,essays:state.slowProfessorData,grants:state.grantPolicyData,
      practice:state.researchAiData,archive:state.practiceArchive,shelf:state.shelfData,books:state.grantBookData})[key];
  },
  open(section,facet,q){
    const hash="#"+section+(facet?"/"+facet:"");
    relatedSearch.remember(hash,q);
    history.pushState(null,"",hash);
    relatedJump=true;
    restoreReader();
  },
  clear(){
    searchInputEl.value="";
    searchInputEl.dispatchEvent(new Event("input"));
    searchInputEl.focus();
  }
});
const resultCountEl = document.getElementById("resultCount");
const listTitleEl = document.getElementById("listTitle");
const itemTpl = document.getElementById("itemTpl");
const modeAiBtnEl = document.getElementById("modeAiBtn");
const modeAllBtnEl = document.getElementById("modeAllBtn");
const modeHintEl = document.getElementById("modeHint");
const allDedupeWrapEl = document.getElementById("allDedupeWrap");
const allDedupeToggleEl = document.getElementById("allDedupeToggle");
const allDedupeLabelEl = document.getElementById("allDedupeLabel");
const advancedSummaryEl = document.getElementById("advancedSummary");
const sourceHealthEl = document.getElementById("sourceHealth");
const sourceHealthDetailsEl = document.getElementById("sourceHealthDetails");
const sourceStatusTableEl = document.getElementById("sourceStatusTable");
const sectionSelectEl = document.getElementById("sectionSelect");
const sourceTypeSelectEl = document.getElementById("sourceTypeSelect");
const signalLevelSelectEl = document.getElementById("signalLevelSelect");

const waytoagiWrapEl = document.querySelector(".waytoagi-wrap");
const waytoagiUpdatedAtEl = document.getElementById("waytoagiUpdatedAt");
const waytoagiMetaEl = document.getElementById("waytoagiMeta");
const waytoagiListEl = document.getElementById("waytoagiList");
const waytoagiTodayBtnEl = document.getElementById("waytoagiTodayBtn");
const waytoagi7dBtnEl = document.getElementById("waytoagi7dBtn");
const grantPolicyWrapEl = document.getElementById("grantPolicyWrap");
const grantPolicyUpdatedAtEl = document.getElementById("grantPolicyUpdatedAt");
const grantPolicyMetaEl = document.getElementById("grantPolicyMeta");
const grantPolicySourcesEl = document.getElementById("grantPolicySources");
const grantPolicyReferenceEl = document.getElementById("grantPolicyReference");
const coverageStripEl = document.getElementById("coverageStrip");
const bolePicksListEl = document.getElementById("bolePicksList");
const bolePicksMetaEl = document.getElementById("bolePicksMeta");
const bolePicksWrapEl = document.getElementById("bolePicksWrap");
const boleViewToggleEl = document.getElementById("boleViewToggle");
const boleHotBtnEl = document.getElementById("boleHotBtn");
const boleTimelineBtnEl = document.getElementById("boleTimelineBtn");
const sectionTabsEl = document.getElementById("sectionTabs");
const sectionSummaryEl = document.getElementById("sectionSummary");
const topStoriesTitleEl = document.getElementById("topStoriesTitle");
const listSortToolsEl = document.getElementById("listSortTools");

const SOURCE_KINDS = {
  official_ai: { label: "官方", tone: "official" },
  curated_media: { label: "精选媒体", tone: "aihub" },
  aihot: { label: "AI HOT", tone: "hot" },
  aibreakfast: { label: "日报", tone: "newsletter" },
  followbuilders: { label: "Builders/X", tone: "builders" },
  xapi: { label: "X API", tone: "builders" },
  socialdata_x: { label: "X 搜索", tone: "builders" },
  tikhub_douyin: { label: "抖音", tone: "creator" },
  tikhub_xiaohongshu: { label: "小红书", tone: "creator" },
  techurls: { label: "聚合", tone: "aggregate" },
  buzzing: { label: "聚合", tone: "aggregate" },
  iris: { label: "聚合", tone: "aggregate" },
  bestblogs: { label: "博客", tone: "blogs" },
  tophub: { label: "聚合", tone: "aggregate" },
  zeli: { label: "聚合", tone: "aggregate" },
  hackernews: { label: "HN", tone: "aggregate" },
  aihubtoday: { label: "AI站点", tone: "aihub" },
  aibase: { label: "AI站点", tone: "aihub" },
  waytoagi: { label: "社区", tone: "builders" },
  newsnow: { label: "聚合", tone: "aggregate" },
  opmlrss: { label: "OPML", tone: "newsletter" },
  wechat_slow_professor: { label: "慢教授的科研江湖文章", tone: "newsletter" },
  wechat_ai_watts: { label: "AI沃茨", tone: "creator" },
  grant_qstheory: { label: "求是政策", tone: "official" },
  grant_nsfc: { label: "国自然", tone: "official" },
  grant_nsfc_guides: { label: "项目指南", tone: "official" },
  grant_bnsfc: { label: "科学基金", tone: "research" },
  grant_fundamental_research: { label: "基础研究", tone: "research" },
  grant_xssc: { label: "香山会议", tone: "research" },
  grant_xssc_news: { label: "香山会议", tone: "research" },
  grant_shuangqing: { label: "双清论坛", tone: "research" },
  grant_most_service: { label: "科技管理", tone: "official" },
  grant_csb: { label: "科学通报", tone: "research" },
  grant_casisd: { label: "中科院", tone: "research" },
  grant_books: { label: "教师书架", tone: "research" },
  model_scores: { label: "模型评分", tone: "aihub" },
  github_hellogithub: { label: "HelloGitHub", tone: "builders" },
  github_weekly: { label: "科技周刊", tone: "builders" },
  github_awesome: { label: "Awesome", tone: "builders" },
};

const GRANT_POLICY_SITE_IDS = new Set([
  "grant_qstheory",
  "grant_nsfc",
  "grant_nsfc_guides",
  "grant_bnsfc",
  "grant_fundamental_research",
  "grant_xssc",
  "grant_xssc_news",
  "grant_shuangqing",
  "grant_most_service",
  "grant_csb",
  "grant_casisd",
]);

const GRANT_JOURNAL_DISPLAY_NAMES = {
  grant_fundamental_research: "Fundamental Research（基础研究，基金委主管/主办的期刊）",
  grant_bnsfc: "中国科学基金（基金委主管/主办的期刊）",
};

const GRANT_SOURCE_GROUP_ORDER = {
  grant_nsfc: 0,
  grant_nsfc_guides: 1,
  grant_fundamental_research: 2,
  grant_bnsfc: 3,
  grant_csb: 4,
  grant_casisd: 5,
  grant_qstheory: 6,
};

const MODEL_SCORE_SOURCE_ORDER = {
  "Best Overall (Humanity's Last Exam)": 0,
  "Best in Reasoning (GPQA Diamond)": 1,
  "Best in Agentic Coding (SWE Bench)": 2,
  "Best for Work Automations (AutoBench)": 3,
  "Best in Computer Use (OSWorld)": 4,
  "Best in Browsing (BrowseComp)": 5,
  "Best in Terminal Use (Terminal-Bench 2.1)": 6,
  "Fastest Models (Tokens/sec)": 7,
  "Lowest Latency (TTFT)": 8,
  "Cheapest Models (per 1M tokens)": 9,
};

const MODEL_SCORE_LEADERBOARD_URL = "https://www.vellum.ai/llm-leaderboard";
const MODEL_SCORE_RESEARCH_IMAGE = "./assets/screenshots/research-first-principles-20260701.png";

const SECTION_DEFS = [
  { id: "projects", label: "项目申报" },
  { id: "grant_policy", label: "选题与政策" },
  { id: "craft", label: "科研基本功" },
  { id: "research_ai", label: "AI 科研实践" },
  { id: "model_scores", label: "模型评分" },
  { id: "github_projects", label: "GitHub 开源项目" },
  { id: "hot", label: "全部资讯" },
  { id: "models", label: "模型动态" },
  { id: "products", label: "产品应用" },
  { id: "devtools", label: "开发工具" },
  { id: "research", label: "AI 研究" },
  { id: "industry", label: "产业动态" },
  { id: "general", label: "综合动态" },
  { id: "slow_professor", label: "慢老师文章" },
  { id: "grant_books", label: "高校教师书架" },
];
const SECTION_BY_ID = Object.fromEntries(SECTION_DEFS.map(section => [section.id, section]));
const desks = [
  { id:"funding", label:"基金与科研", sections:["projects","grant_policy","craft"],
    icon:"M2 9 12 3l10 6H2Zm2 12h16M6 12v6m6-6v6m6-6v6" },
  { id:"practice", label:"科研用 AI", sections:["research_ai", "model_scores", "github_projects"],
    icon:"M9 3h6m-5 0v7L4 20q0 1 1 1h14q1 0 1-1l-6-10V3M8 15h8M18 6h4m-2-2v4" },
  { id:"news", label:"AI 资讯", sections:["hot","models","products","devtools","research","industry","general"],
    icon:"M3 4h14v14a2 2 0 0 0 4 0V8h-4M3 4v14a2 2 0 0 0 2 2h14M7 8h6M7 12h6M7 16h3" },
  { id:"library", label:"慢老师专栏", sections:["slow_professor","grant_books"],
    icon:"M12 6C9 4 5 4 2 5v14c3-1 7-1 10 1 3-2 7-2 10-1V5c-3-1-7-1-10 1Zm0 0v14" },
];
function deskFor(sectionId) {
  return desks.find(desk => desk.sections.includes(sectionId));
}



const LIST_SORT_DEFS = [
  { id: "priority", label: "综合" },
  { id: "latest", label: "最新" },
  { id: "ai", label: "高分" },
  { id: "source", label: "来源" },
];

function fmtNumber(n) {
  return new Intl.NumberFormat("zh-CN").format(n || 0);
}

function fmtTime(iso, timeZone) {
  if (!iso) return "时间未知";
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return "时间未知";
  return new Intl.DateTimeFormat("zh-CN", {
    timeZone,
    month: "2-digit",
    day: "2-digit",
    hour: "2-digit",
    minute: "2-digit",
  }).format(d);
}

function modelScoreTimeText(style = "detail") {
  const data = state.modelScoreData;
  if (!data?.generated_at) return "评分数据暂不可用";
  const date = new Intl.DateTimeFormat("sv-SE", {timeZone:"Asia/Shanghai"}).format(new Date(data.generated_at));
  const stale = data.refresh_status?.ok === false || Date.now()-Date.parse(data.generated_at)>36*3600000;
  const old = (data.research_metrics||[]).filter(metric=>metric.refresh_status?.ok === false).length;
  const label = style==="title" || !data.updated_label ? "" : "原榜标注 "+data.updated_label+" · ";
  return label + "本站采集 "+date+"（北京）" + (stale ? " · 等待刷新" : "") + (old ? " · "+old+" 项沿用历史成绩" : "");
}

function fmtDate(iso) {
  if (!iso) return "未知日期";
  const d = new Date(`${iso}T00:00:00`);
  if (Number.isNaN(d.getTime())) return iso;
  return new Intl.DateTimeFormat("zh-CN", {
    month: "2-digit",
    day: "2-digit",
  }).format(d);
}

function setStats() {
  statsEl.innerHTML = "";
  const items = state.itemsAi || [];
  const highCount = items.filter((item) => isHighPriorityItem(item)).length;
  const curatedCount = briefStories().length || Math.min(20, mergedStories().filter((story) => storyScore(story) >= 75).length);
  const status = state.sourceStatus;
  const totalSites = Array.isArray(status?.sites) ? status.sites.length : 0;
  const okSites = Number(status?.successful_sites || 0);
  const cards = [
    ["AI 动态", fmtNumber(state.totalAi || items.length)],
    ["高优先级", fmtNumber(highCount)],
    ["精选", fmtNumber(curatedCount)],
  ];
  statsEl.setAttribute(
    "aria-label",
    `本次收录：AI 信号 ${fmtNumber(state.totalAi || items.length)} 条，高优先级 ${fmtNumber(highCount)} 条，精选 ${fmtNumber(curatedCount)} 条，源状态 ${totalSites ? `${fmtNumber(okSites)}/${fmtNumber(totalSites)} 源正常` : "加载中"}`,
  );

  const prefix = document.createElement("div");
  prefix.className = "stat-prefix";
  prefix.textContent = "本次收录";
  statsEl.appendChild(prefix);

  cards.forEach(([k, v]) => {
    const node = document.createElement("div");
    node.className = "stat";
    node.innerHTML = `<div class="k">${k}</div><div class="v">${v}</div>`;
    statsEl.appendChild(node);
  });
  renderStickySummary();
  renderSourceStatusPill();
}

function rssCount(n) {
  return Array.isArray(n) ? n.length : Number(n) || 0;
}

function displayFreshness() {
  const el = document.getElementById("radarNotice");
  const status = state.sourceStatus;
  let msg = state.newsLoadError ? "资讯暂时无法读取。其他正常栏目仍可浏览。" :
    RadarReader.freshness(state.generatedAt, status?.critical_failures);
  if (status && status.generated_at !== state.generatedAt && !state.newsLoadError) msg += " 来源状态和新闻来自不同批次，请稍后刷新。";
  if (status?.held_sections?.length) msg += " 本轮保留了上次的" + status.held_sections.join("、") + "，详情请看栏目日期。";
  el.hidden = !msg;
  el.textContent = msg;
  if (state.newsLoadError) {
    const button = signalPart("button", "retry-data", "重新加载资讯");
    button.type = "button";
    button.onclick = () => location.reload();
    el.append(button);
  }
}
function failedSourceCount(status = state.sourceStatus) {
  const failedSites = Array.isArray(status?.failed_sites) ? status.failed_sites.length : 0;
  const rss = status?.rss_opml || {};
  const failedFeeds = rssCount(rss.failed_feeds);
  return failedSites + failedFeeds;
}

function renderSourceStatusPill(errorMessage = "") {
  if (!sourceStatusPillEl) return;
  const status = state.sourceStatus;
  sourceStatusPillEl.className = "source-status-pill";
  if (!status) {
    sourceStatusPillEl.textContent = errorMessage || "源状态加载中";
    if (errorMessage) sourceStatusPillEl.classList.add("bad");
    return;
  }
  const totalSites = Array.isArray(status.sites) ? status.sites.length : 0;
  const okSites = Number(status.successful_sites || 0);
  const failed = failedSourceCount(status);
  sourceStatusPillEl.textContent = failed
    ? `${fmtNumber(okSites)}/${fmtNumber(totalSites)} 源正常 · 失败 ${fmtNumber(failed)}`
    : `${fmtNumber(okSites)}/${fmtNumber(totalSites)} 源正常`;
  if (failed) sourceStatusPillEl.classList.add("warn");
}

function renderStickySummary() {
  if (!stickySummaryTextEl) return;
  const filteredCount = getFilteredItems().length;
  const section = SECTION_BY_ID[state.activeSection] || SECTION_BY_ID.hot;
  const query = state.query.trim();
  const site = state.siteFilter
    ? (currentSiteStats().find((row) => row.site_id === state.siteFilter)?.site_name || state.siteFilter)
    : "";
  const sourceType = sourceTypeSelectEl?.selectedOptions?.[0]?.textContent || "";
  const signalLevel = signalLevelSelectEl?.selectedOptions?.[0]?.textContent || "";
  const filters = [
    state.activeSection === "hot" ? "" : section.label,
    site,
    state.sourceTypeFilter ? sourceType : "",
    state.signalLevelFilter ? signalLevel : "",
    query ? `搜索“${query}”` : "",
  ].filter(Boolean);
  if (state.activeSection === "grant_policy") {
    stickySummaryTextEl.textContent = `${fmtNumber(filteredCount)} 条 · 科研政策专题${filters.length ? ` · ${filters.join(" · ")}` : ""}`;
    return;
  }
  if (["research_ai","grant_books","craft"].includes(state.activeSection)) {
    stickySummaryTextEl.textContent = section.label + (query ? " · 搜索“" + query + "”" : "");
    return;
  }
  if (state.activeSection === "slow_professor") {
    const recentCount = slowProfessorRecent7dCount();
    stickySummaryTextEl.textContent = `${fmtNumber(filteredCount)} 篇 · 慢教授的科研江湖文章 · 近一周 ${fmtNumber(recentCount)} 篇${filters.length ? ` · ${filters.join(" · ")}` : ""}`;
    return;
  }
  if (state.activeSection === "github_projects") {
    stickySummaryTextEl.textContent = `${fmtNumber(filteredCount)} 个 · GitHub好玩项目${filters.length ? ` · ${filters.join(" · ")}` : ""}`;
    return;
  }
  if (!filteredCount && filteredIssues().length) {
    stickySummaryTextEl.textContent = RadarWeekly.site + " · " + filteredIssues().length + " 期";
    return;
  }
  const mode = state.mode === "all" ? "全量" : "AI强相关";
  stickySummaryTextEl.textContent = `${fmtNumber(filteredCount)} 条 · ${mode}${filters.length ? ` · ${filters.join(" · ")}` : ""}`;
}

function sourceKind(siteId) {
  return SOURCE_KINDS[siteId] || { label: "来源", tone: "default" };
}

function itemSourceDisplayName(item) {
  if (!item) return "";
  const siteId = item.site_id || "";
  if (GRANT_JOURNAL_DISPLAY_NAMES[siteId]) return GRANT_JOURNAL_DISPLAY_NAMES[siteId];
  if (itemSections(item).has("grant_policy") && item.grant_source_type === "journal") {
    return item.site_name || item.source || siteId;
  }
  return item.source || item.site_name || siteId;
}

function sourceDisplayName(source) {
  if (!source) return "";
  return source.site_display_name || GRANT_JOURNAL_DISPLAY_NAMES[source.site_id] || source.site_name || source.site_id || "公开源";
}

function grantSourceGroupRank(items) {
  const ranks = items
    .map((item) => GRANT_SOURCE_GROUP_ORDER[item.site_id])
    .filter((rank) => Number.isFinite(rank));
  return ranks.length ? Math.min(...ranks) : Number.POSITIVE_INFINITY;
}

function sourceSignalTone(signal) {
  const text = String(signal || "").toLowerCase();
  if (text.includes("官方") || text.includes("official")) return "official";
  if (text.includes("ai hot") || text.includes("精选")) return "hot";
  if (text.includes("自媒体") || text.includes("tikhub") || text.includes("douyin") || text.includes("xiaohongshu") || text.includes("抖音") || text.includes("小红书")) return "creator";
  if (text.includes("builders") || text.includes("github") || text.includes("x")) return "builders";
  if (text.includes("aihub") || text.includes("aibase") || text.includes("媒体")) return "aihub";
  if (text.includes("hn") || text.includes("hacker") || text.includes("聚合")) return "aggregate";
  if (text.includes("opml") || text.includes("日报")) return "newsletter";
  return "default";
}

function sourceChip(label, tone = "default", className = "source-chip") {
  const chip = document.createElement("span");
  chip.className = `${className} kind-${tone}`.trim();
  const dot = document.createElement("span");
  dot.className = "source-dot";
  dot.setAttribute("aria-hidden", "true");
  const text = document.createElement("span");
  text.className = "source-chip-label";
  text.textContent = label || "来源";
  chip.append(dot, text);
  return chip;
}

function appendSourceChip(parent, label, tone = "default", className = "source-chip") {
  parent.appendChild(sourceChip(label, tone, className));
}

function siteRows() {
  return Array.isArray(state.sourceStatus?.sites) ? state.sourceStatus.sites : [];
}

function siteRow(siteId) {
  return siteRows().find((site) => site.site_id === siteId) || null;
}

function aiSiteStat(siteId) {
  const stats = Array.isArray(state.statsAi) && state.statsAi.length
    ? state.statsAi
    : computeSiteStats(state.itemsAi || []);
  return stats.find((site) => site.site_id === siteId) || null;
}

function siteAiPoolCount(siteId) {
  return Number(aiSiteStat(siteId)?.count || 0);
}

function siteRawPoolCount(siteId) {
  const stat = aiSiteStat(siteId);
  return Number(stat?.raw_count ?? stat?.count ?? 0);
}

function sourcePoolMeta(aiCount, rawCount, fallback) {
  if (rawCount && rawCount !== aiCount) return `AI强相关 · 原始 ${fmtNumber(rawCount)} 条`;
  return fallback;
}

function paidSourceLabel(status, poolCount, activeLabel, idleLabel) {
  const connected = Boolean(status?.enabled);
  const liveCount = Number(status?.item_count || 0);
  const displayCount = liveCount || Number(poolCount || 0);
  if (connected) {
    if (displayCount) return `${activeLabel} ${fmtNumber(displayCount)}条`;
    return `${activeLabel} ${status?.skipped ? "待窗口" : "已连接暂无匹配"}`;
  }
  if (displayCount) return `${activeLabel} ${fmtNumber(displayCount)}条`;
  return idleLabel;
}

function renderCoverageCard(label, value, meta, tone = "") {
  const node = document.createElement("div");
  node.className = `coverage-card ${tone}`.trim();
  const labelEl = document.createElement("span");
  labelEl.className = "coverage-label";
  labelEl.textContent = label;
  const valueEl = document.createElement("strong");
  valueEl.textContent = value;
  const metaEl = document.createElement("span");
  metaEl.className = "coverage-meta";
  metaEl.textContent = meta;
  node.append(labelEl, valueEl, metaEl);
  return node;
}

function slowProfessorSourceModeLabel(mode, short = false) {
  const value = String(mode || "").trim();
  if (value === "needs_public_feed_url") return short ? "待公网RSS" : "待配置公网 RSS/WeWe";
  if (value === "feed_configured_no_recent_items") return short ? "RSS无新文" : "RSS已配置，暂无近一周新文";
  if (value.includes("wechat_rss") || value.includes("opml_wechat_rss")) return short ? "RSS已接入" : "RSS/Atom 可用";
  if (value.includes("manual_wechat_link")) return "公众号原文归档";
  return short ? "来源已接入" : "来源已接入";
}

function renderCoverageStrip(errorMessage = "") {
  if (!coverageStripEl) return;
  coverageStripEl.innerHTML = "";

  const rows = siteRows();
  const failedSites = Array.isArray(state.sourceStatus?.failed_sites) ? state.sourceStatus.failed_sites : [];
  const rss = state.sourceStatus?.rss_opml || {};
  const agentmail = state.sourceStatus?.agentmail || {};
  const xApi = state.sourceStatus?.x_api || {};
  const socialdata = state.sourceStatus?.socialdata || {};
  const grantPolicy = state.sourceStatus?.grant_policy || {};
  const grantBooks = state.grantBookData || {};
  const slowProfessor = state.sourceStatus?.slow_professor || {};
  const githubProjects = state.sourceStatus?.github_projects || {};
  const allCount = Number(state.sourceStatus?.items_before_topic_filter || state.totalAllMode || state.itemsAll.length || 0);
  const coverageCount = Number(state.sourceStatus?.fetched_raw_items || state.totalRaw || allCount || 0);
  const officialCount = Number(siteRow("official_ai")?.item_count || 0);
  const newsletterCount = Number(siteRow("aibreakfast")?.item_count || 0);
  const curatedMediaCount = Number(siteRow("curated_media")?.item_count || 0);
  const buildersCount = Number(siteRow("followbuilders")?.item_count || 0);
  const creatorCount = state.creatorItemsAi.length || (siteAiPoolCount("tikhub_douyin") + siteAiPoolCount("tikhub_xiaohongshu"));
  const creatorRawCount = state.creatorItemsAll.length || (siteRawPoolCount("tikhub_douyin") + siteRawPoolCount("tikhub_xiaohongshu"));
  const socialdataPoolCount = siteAiPoolCount("socialdata_x");
  const xApiPoolCount = siteAiPoolCount("xapi");
  const xPoolCount = socialdataPoolCount + xApiPoolCount;
  const mailCount = Number(agentmail.item_count || 0);
  const totalSites = rows.length;
  const okSites = Number(state.sourceStatus?.successful_sites || 0);
  const opmlValue = rss.enabled ? `${fmtNumber(rss.ok_feeds || 0)}/${fmtNumber(rss.effective_feed_total || 0)}` : "OPML";
  const opmlMeta = rss.enabled ? "RSS示例/自定义订阅已接入" : "可用OPML批量接入RSS";
  const socialdataLabel = paidSourceLabel(socialdata, socialdataPoolCount, "SocialData", "");
  const xApiLabel = paidSourceLabel(xApi, xApiPoolCount, "X API", "");
  const xSourceLabel = socialdataLabel || xApiLabel || "X待配置";
  const mailLabel = agentmail.enabled ? `Mail ${fmtNumber(mailCount)}` : "Mail待配置";
  const grantValue = grantPolicy.enabled
    ? `${fmtNumber(state.grantPolicyItems.length ? uniqueGrantLinks(state.grantPolicyItems).length : grantPolicy.item_count || 0)} 条`
    : "专题待生成";
  const grantMeta = grantPolicy.enabled
    ? `公开源 ${fmtNumber(state.grantPolicySources?.length ? state.grantPolicySources.filter(x=>x.ok).length : grantPolicy.ok_sources || 0)}/${fmtNumber(state.grantPolicySources?.length || grantPolicy.source_total || 0)} · 国际入口 ${fmtNumber(grantPolicy.reference_source_count || 0)}`
    : "国自然 / 科研政策专题源";
  const grantBookCount = Number(grantBooks.total_items || state.grantBookItems.length || 0);
  const rated = globalThis.TeacherShelf?.counts(state.shelfData);
  const ratingSummary = rated?.douban == null && rated?.jd == null ? "榜单暂不可用"
    : `豆瓣 ${rated.douban ?? "—"} · 京东 ${rated.jd ?? "—"}`;
  const slowProfessorItemCount = state.slowProfessorItems.length || slowProfessor.item_count || 0;
  const slowProfessorValue = slowProfessor.enabled
    ? `${fmtNumber(slowProfessorItemCount)} 篇`
    : "专题待生成";
  const slowProfessorMeta = slowProfessor.enabled
    ? `累计收录 · 近一周 ${fmtNumber(slowProfessorRecent7dCount())} 篇 · ${slowProfessorSourceModeLabel(slowProfessor.source_mode, true)}`
    : "慢教授的科研江湖文章";
  const githubValue = githubProjects.enabled
    ? `${fmtNumber(githubProjects.item_count || state.githubProjectItems.length)} 个`
    : "项目待生成";
  const githubMeta = githubProjects.enabled
    ? `公开源 ${fmtNumber(githubProjects.ok_sources || 0)}/${fmtNumber(githubProjects.source_total || 0)} · 趣味项目排序`
    : "HelloGitHub / 科技周刊 / Awesome";
  const advancedValue = xPoolCount || mailCount
    ? `${xPoolCount ? `X ${fmtNumber(xPoolCount)}` : "X"} / ${mailCount ? `Mail ${fmtNumber(mailCount)}` : "Mail"}`
    : "X / Mail";
  const advancedMeta = socialdata.enabled || xApi.enabled || agentmail.enabled || xPoolCount
    ? `额度保护 · ${xSourceLabel} / ${mailLabel}`
    : "X API 与 AgentMail 默认关闭";

  const cards = [
    ["源健康", totalSites ? `${fmtNumber(okSites)}/${fmtNumber(totalSites)}` : "加载中", failedSites.length ? `${fmtNumber(failedSites.length)} 个失败源` : (errorMessage || "内置源正常"), failedSites.length ? "warn" : "ok"],
    ["今日覆盖池", `${fmtNumber(coverageCount)} 条`, allCount ? `全网抓取原始信号 · ${fmtNumber(allCount)} 条入池` : "全网抓取原始信号", "signal"],
    ["AI强相关", `${fmtNumber(state.totalAi)} 条`, "24小时强相关信号", "signal"],
    ["官方/日报源池", `${fmtNumber(officialCount + newsletterCount)} 条`, "官方节点 + AI Breakfast", "official"],
    ["精选媒体源池", `${fmtNumber(curatedMediaCount)} 条`, "The Decoder / TC / Verge / MTP 等", "signal"],
    ["国自然专题", grantValue, grantMeta, "official"],
    ["高校教师书架", ratingSummary, state.grantBookData ? `读书笔记 ${fmtNumber(grantBookCount)} 本` : "读书笔记暂不可用", "official"],
    ["慢教授的科研江湖文章", slowProfessorValue, slowProfessorMeta, "private"],
    ["GitHub项目", githubValue, githubMeta, "builders"],
    ["Builders/X源池", `${fmtNumber(buildersCount)} 条`, "Follow Builders公开feed", "builders"],
    ["自媒体源池", `${fmtNumber(creatorCount)} 条`, sourcePoolMeta(creatorCount, creatorRawCount, "TikHub · 抖音 + 小红书"), "creator"],
    ["RSS/OPML扩展", opmlValue, opmlMeta, "private"],
    ["高级源", advancedValue, advancedMeta, "private"],
  ];

  cards.forEach(([label, value, meta, tone]) => {
    coverageStripEl.appendChild(renderCoverageCard(label, value, meta, tone));
  });
}

function renderAdvancedSummary() {
  if (!advancedSummaryEl) return;
  const status = state.sourceStatus;
  const filteredCount = getFilteredItems().length;
  if (!status) {
    advancedSummaryEl.textContent = `${fmtNumber(filteredCount)} 条结果`;
    return;
  }
  const sites = Array.isArray(status.sites) ? status.sites : [];
  const totalSites = sites.length;
  const okSites = Number(status.successful_sites || 0);
  const failed = failedSourceCount(status);
  advancedSummaryEl.textContent = `${fmtNumber(filteredCount)} 条结果 · ${fmtNumber(okSites)}/${fmtNumber(totalSites)} 源正常${failed ? ` · 失败 ${fmtNumber(failed)}` : ""}`;
}

function computeSiteStats(items) {
  const m = new Map();
  items.forEach((item) => {
    if (!m.has(item.site_id)) {
      m.set(item.site_id, { site_id: item.site_id, site_name: item.site_name, count: 0, raw_count: 0 });
    }
    const row = m.get(item.site_id);
    row.count += 1;
    row.raw_count += 1;
  });
  return Array.from(m.values()).sort((a, b) => b.count - a.count || a.site_name.localeCompare(b.site_name, "zh-CN"));
}

function currentSiteStats() {
  if (state.activeSection === "craft" || state.activeSection === "projects") return [];
  if (state.activeSection === "research_ai") return computeSiteStats(researchAiItems());
  if (state.activeSection === "grant_policy") {
    return computeSiteStats(state.grantPolicyItems || []);
  }
  if (state.activeSection === "grant_books") {
    return computeSiteStats(state.grantBookItems || []);
  }
  if (state.activeSection === "slow_professor") {
    return computeSiteStats(slowProfessorDisplayItems());
  }
  if (state.activeSection === "github_projects") {
    return computeSiteStats(state.githubProjectItems || []);
  }
  if (state.activeSection === "model_scores") {
    return computeSiteStats(state.modelScoreItems || []);
  }
  if (state.activeSection === "creator") {
    return computeSiteStats(state.mode === "all" ? state.creatorItemsAll : state.creatorItemsAi);
  }
  if (state.mode === "ai") return state.statsAi || [];
  return computeSiteStats(state.allDedup ? (state.itemsAll || []) : (state.itemsAllRaw || []));
}

function creatorHotScore(item) {
  return normalizedPercent(item?.creator_hot_score);
}

function highPriorityScore(item) {
  if (itemSections(item).has("github_projects")) return normalizedPercent(item.github_project_score || item.ai_score);
  if (itemSections(item).has("creator") && creatorHotScore(item)) return creatorHotScore(item);
  return scorePercent(item);
}

function isHighPriorityItem(item) {
  return highPriorityScore(item) >= 75 || itemPriorityScore(item) >= 82 || item.site_id === "official_ai" || item.site_id === "aihot";
}

function isCuratedItem(item) {
  return item.site_id === "official_ai" || item.site_id === "aihot" || item.source_tier === "official" || item.source_tier === "curated" || item.source_tier === "github_projects";
}

function itemSourceType(item) {
  const siteId = item.site_id || "";
  const tier = item.source_tier || "";
  if (GRANT_POLICY_SITE_IDS.has(siteId) || tier === "grant_policy") return "grant_policy";
  if (tier === "grant_books" || siteId.startsWith("grant_books")) return "grant_books";
  if (tier === "slow_professor" || siteId === "wechat_slow_professor") return "community";
  if (tier === "github_projects" || siteId.startsWith("github_")) return "github_projects";
  if (tier === "model_scores" || siteId === "model_scores") return "advanced";
  if (siteId === "official_ai" || tier === "official") return "official";
  if (siteId === "curated_media" || siteId === "aibreakfast" || siteId === "aihot") return "media";
  if (siteId === "opmlrss" || tier === "user_opml") return "rss";
  if (siteId === "waytoagi" || siteId === "followbuilders" || siteId === "hackernews" || siteId === "zeli" || siteId === "aibase") return "community";
  if (siteId === "tikhub_douyin" || siteId === "tikhub_xiaohongshu") return "creator";
  if (siteId === "socialdata_x" || siteId === "xapi" || siteId === "agentmail") return "advanced";
  return "aggregate";
}

function multiSourceEventKeys(items) {
  const map = new Map();
  (items || []).forEach((item) => {
    const key = eventKey(item);
    if (!map.has(key)) map.set(key, new Set());
    map.get(key).add(sourceSignal(item));
  });
  return new Set(Array.from(map.entries())
    .filter(([, sources]) => sources.size > 1)
    .map(([key]) => key));
}

function itemMatchesSignalLevel(item, multiSourceKeys = new Set()) {
  if (!state.signalLevelFilter) return true;
  if (state.signalLevelFilter === "high") return isHighPriorityItem(item);
  if (state.signalLevelFilter === "curated") return isCuratedItem(item);
  if (state.signalLevelFilter === "multi") return multiSourceKeys.has(eventKey(item));
  return true;
}

// A reader browses one primary topic per record. Keep cross-cutting tags for discovery.
// Source, aggregator name and URL are deliberately excluded from topic matching.
const newsClassification = new WeakMap();
function newsTopic(item) {
  if (!newsClassification.has(item)) newsClassification.set(item, classifyNews(item));
  return newsClassification.get(item);
}

function classifyNews(item) {
  const text = [item.title_zh, item.title, item.title_en, item.title_original].filter(Boolean).join(" ");
  const label = item.ai_label;
  if (/融资|估值|上市|监管|收购|裁员|财报|诉讼|版权|法案|反垄断|财务|股票|股市|股价|收盘|资本开支|市值|亿美[元金]|首席执行官|董事会|数据中心|产业链|法规|立法|\b(ipo|acquires?|funding|valuation|lawsuit|stocks?|shares?|copyright|laws?|senate|ceo|billion|data cent(?:er|re)s?|regulat\w+|layoffs?)\b/i.test(text)) return "industry";
  if (/论文|数据集|研究发现|研究表明|实证研究|基准测试|学术|科研|猜想|科学家|临床试验|\b(arxiv|dataset|benchmark|researchers?|paper|study)\b/i.test(text)) return "research";
  if (/开发者|编程|开源框架|代码库|编译|命令行|软件开发|云数据库|组件库|脚本|开源项目|网关|软件包|代码审查|\b(github|codex|sdk|api|cli|mcp|compiler|coding|npm|python|programming|rust|package|database|linux|javascript|open.source)\b/i.test(text)) return "devtools";
  if (/权重|开源模型|大模型|大模型发布|模型发布|模型训练|\b(weights|llms?|fine-tuning)\b/i.test(text)) return "models";
  if (/智能体|助手|应用|浏览器|机器人|插件|工作流|手机|应用程序|产品|智能硬件|工作平台|豆包|小程序|\b(agents?|copilot|app|ios|siri|android|workflow|plugin|assistant)\b/i.test(text)) return "products";
  const explicit = {
    research_paper:"research", developer_tool:"devtools", developer_tooling:"devtools",
    ai_product_update:"products", agent_workflow:"products", robotics:"products",
    industry_business:"industry", infra_compute:"industry", model_release:"models",
  };
  if (Object.prototype.hasOwnProperty.call(explicit, label)) return explicit[label];
  if (/算法|学术|科学家|\b(scientists?|algorithm|proof)\b/i.test(text)) return "research";
  if (/芯片|算力|产业|投资|数据中心|\b(chips?|nvidia|investment|datacenter)\b/i.test(text)) return "industry";
  if (/模型|多模态|通义千问|\b(claude|gpt|qwen|gemini|llama|deepseek|kimi|models?)\b/i.test(text)) return "models";
  return "general";
}

function newsChannel(item) {
  const source = [item.source, item.site_name].filter(Boolean).join(" ");
  if (["hackernews","zeli"].includes(item.site_id) || /hacker\s*news|hn algolia/i.test(source)) return "hn";
  if (["waytoagi","followbuilders","aibase","wechat_slow_professor"].includes(item.site_id)
    || /社区|公众号|掘金|少数派|readhub|reddit|v2ex/i.test(source)) return "community";
  return "other";
}

function navButton(label, current, count, select) {
  const button = document.createElement("button");
  button.type = "button";
  button.className = "section-tab" + (current ? " active" : "");
  button.setAttribute("aria-pressed", String(current));
  button.append(signalPart("span", "", label));
  if (count !== null) button.append(signalPart("strong", "", fmtNumber(count)));
  button.addEventListener("click", select);
  return button;
}

function selectReadingSection(sectionId, group = "", channel = "") {
  const desk = deskFor(sectionId);
  if (!desk) return;
  if (desk !== deskFor(state.activeSection) || (desk.id === "funding" && sectionId !== state.activeSection)) {
    document.querySelector(".advanced-panel").open = false;
  }
  relatedSearch?.remember(location.hash,state.query);
  relatedJump=false;
  projectQuery=sectionId==="projects"?state.query:undefined;
  if (state.activeSection !== sectionId || group !== state.grantGroup || channel !== state.newsChannel) {
    state.siteFilter = state.authorFilter = state.sourceTypeFilter = state.signalLevelFilter = "";
    sourceTypeSelectEl.value = signalLevelSelectEl.value = "";
  }
  state.practiceView = "weekly";
  state.shelfView = "douban";
  state.shelfTopic = "featured";
  state.craftFacet = "";
  state.activeSection = sectionId;
  state.grantGroup = group;
  state.projectPath = "";
  state.newsChannel = channel;
  const hash = "#" + sectionId + (group || channel ? "/" + (group || channel) : "");
  if (location.hash !== hash) history.pushState(null, "", hash);
  relatedSearch?.remember(location.hash,state.query);
  rerenderCurrentView();
}

function readLocation() {
  const [id, facet] = location.hash.slice(1).split("/");
  const desk = deskFor(id);
  state.activeSection = desk ? id : "grant_policy";
  state.projectPath = id === "projects" && /^[a-z.]+$/.test(facet||"") ? facet : "";
  state.practiceView = id === "research_ai" && ["notes","reports"].includes(facet) ? facet : "weekly";
  const shelf = globalThis.TeacherShelf?.route?.(id === "grant_books" ? facet : "");
  state.shelfView = shelf?.view || "douban";
  state.shelfTopic = shelf?.topic || "";
  state.craftFacet = id === "craft" && /^[a-z.]+$/.test(facet || "") ? facet : "";
  state.grantGroup = id === "grant_policy" && grantGroups.some(([key]) => key === facet) ? facet : "";
  state.newsChannel = desk?.id === "news" && ["hn","community","other"].includes(facet) ? facet : "";
}

function restoreReader(){
  readLocation();
  searchInputEl.value = state.query = relatedSearch?.recall(location.hash)||"";
  projectQuery=state.activeSection==="projects"&&state.query?state.query:undefined;
  state.siteFilter = state.authorFilter = "";
  state.sourceTypeFilter = state.signalLevelFilter = sourceTypeSelectEl.value = signalLevelSelectEl.value = "";
  rerenderCurrentView();
  if (!state.query&&["craft","grant_books"].includes(state.activeSection)) globalThis.RadarCraft?.reveal(newsListEl);
}
window.addEventListener("popstate",()=>{relatedJump=false;restoreReader()});

function syncStudyRoute() {
  const reader = document.querySelector(".app-entry");
  if (!reader) return;
  const key = state.activeSection === "craft" ? state.craftFacet :
    state.activeSection === "grant_books" ? globalThis.TeacherShelf?.facet?.(state.shelfView,state.shelfTopic) : "";
  const route = state.activeSection === "projects" ? "#projects" + (state.projectPath ? "/" + state.projectPath : "") :
    state.activeSection === "grant_policy" && state.grantGroup === "conference" ? "#grant_policy/conference" :
    ["craft","grant_books"].includes(state.activeSection) ? "#"+state.activeSection+(key?"/"+key:"") : "";
  reader.setAttribute("href","./app/"+route);
}

function renderSectionTabs() {
  const meetingsBar=document.getElementById("meetingSources");
  if(meetingsBar) meetingsBar.hidden=true;
  const desk = deskFor(state.activeSection);
  const news = desk.id === "news";
  syncStudyRoute();
  searchInputEl.placeholder = state.activeSection === "craft" ? "搜索科研问题、文章或期刊" : state.activeSection === "research_ai" ? "搜索作者、任务、出处" :
    state.activeSection === "slow_professor" ? "搜索标题、主题、导语" :
    state.activeSection === "grant_books" ? "搜索书名、作者、导读" : state.activeSection === "model_scores" ? "搜索模型或测试指标" : "搜索标题、来源";
  document.querySelector(".advanced-panel").hidden = ["research_ai","grant_books","model_scores","craft","projects"].includes(state.activeSection);
  document.getElementById("newsMode").hidden = !news;
  sourceTypeSelectEl.closest(".field").hidden = !news;
  signalLevelSelectEl.closest(".field").hidden = !news;
  const main = document.getElementById("deskTabs");
  main.replaceChildren();
  for (const entry of desks) {
    const tab = navButton(entry.label, entry === desk, null, () => {
      selectReadingSection(entry.sections[0]);
      main.querySelector(".active").focus({preventScroll:true});
    });
    tab.dataset.desk = entry.id;
    tab.setAttribute("role","tab");
    tab.tabIndex = entry === desk ? 0 : -1;
    tab.removeAttribute("aria-pressed");
    tab.setAttribute("aria-selected", String(entry === desk));
    if (entry.id === "practice") tab.setAttribute("aria-label", "科研用 AI · AI 科研实践（科研人员如何用AI）");
    tab.insertAdjacentHTML("afterbegin", `<svg aria-hidden="true" viewBox="0 0 24 24"><path d="${entry.icon}"/></svg>`);
    main.append(tab);
  }
  sectionTabsEl.replaceChildren();
  document.body.dataset.section = desk.id;
  sectionTabsEl.dataset.deskView = desk.id;
  sectionTabsEl.setAttribute("aria-label", desk.label + "分类");
  function focusBranch() {
    sectionTabsEl.querySelector(".active").focus({preventScroll:true});
  }
  const branches = document.getElementById("fundingSections");
  branches.replaceChildren();
  branches.hidden = desk.id !== "funding";
  const projects = state.activeSection === "projects";
  sectionTabsEl.hidden = state.activeSection === "craft" || projects;
  document.body.classList.toggle("projects-mode", projects);
  document.getElementById("projectHub").hidden = !projects || document.body.classList.contains("radar-wait");
  if (desk.id === "funding") {
    for (const id of desk.sections) {
      const button = navButton(SECTION_BY_ID[id].label, id === state.activeSection, null, () => {
        selectReadingSection(id);
        branches.querySelector(".active")?.focus({preventScroll:true});
      });
      button.dataset.section = id;
      branches.append(button);
    }
    const awards = document.createElement("a");
    awards.className = "section-tab awardHome";
    awards.href = "./awards/index.html";
    awards.textContent = "科技奖励";
    branches.append(awards);
    const journals = document.createElement("a");
    journals.className = "section-tab journalsHome";
    journals.href = "./journals/?v=journals-20261221b";
    journals.textContent = "Nature · Science 正刊选读";
    branches.append(journals);
    sectionTabsEl.setAttribute("aria-label","选题与政策来源");
    const records = uniqueGrantLinks(state.grantPolicyItems);
    RadarMeetings.render(meetingsBar,state.activeSection === "grant_policy" && state.grantGroup === "conference",records,state.grantPolicySources);
    for (const [key, label] of sectionTabsEl.hidden ? [] : grantGroups) {
      const count = key ? records.filter(item => grantGroup(item) === key).length : records.length;
      if (!count && key === "other") continue;
      const button = navButton(label, state.grantGroup === key, count, () => {
        selectReadingSection("grant_policy", key);
        focusBranch();
      });
      button.dataset.group = key;
      sectionTabsEl.append(button);
    }
  } else {
    for (const id of desk.sections) {
      const section = SECTION_BY_ID[id];
      let items = sectionItems(modeItems(), id);
      if (news && state.newsChannel) items = items.filter(item => newsChannel(item) === state.newsChannel);
      if (id === "slow_professor") items = items.filter(item => !pendingArticle(item));
      const count = id === "model_scores" ? state.modelScoreData?.research_metrics?.length ?? null :
        id === "github_projects" && !state.githubProjectData ? state.sourceStatus?.github_projects?.item_count ?? null :
        id === "slow_professor" && !state.slowProfessorData ? state.sourceStatus?.slow_professor?.item_count ?? null : items.length;
      const button = navButton(section.label, id === state.activeSection, ["research_ai","grant_books"].includes(id) ? null : count, () => {
        selectReadingSection(id, "", state.newsChannel);
        focusBranch();
      });
      button.dataset.section = id;
      sectionTabsEl.append(button);
    }
    if (desk.id === "library") {
      const notes = document.createElement("a");
      notes.className = "section-tab notesHome";
      notes.href = "./notes/";
      notes.textContent = "慢老师手记";
      sectionTabsEl.append(notes);
    }
  }
  document.getElementById("newsChannels").hidden = !news;
  for (const button of document.querySelectorAll("[data-channel]")) {
    button.setAttribute("aria-pressed", String(state.newsChannel === button.dataset.channel));
  }
  renderSectionFilterSelect();
}

document.getElementById("deskTabs").addEventListener("keydown", event => {
  if (!["ArrowLeft", "ArrowRight", "Home", "End"].includes(event.key)) return;
  event.preventDefault();
  const tabs = [...event.currentTarget.children];
  const step = event.key === "ArrowLeft" ? -1 : 1;
  const pos = (tabs.indexOf(event.target) + step + tabs.length) % tabs.length;
  tabs[event.key === "Home" ? 0 : event.key === "End" ? tabs.length - 1 : pos].click();
});

document.getElementById("newsChannels").addEventListener("click", event => {
  const button = event.target.closest("[data-channel]");
  if (button) selectReadingSection(state.activeSection, "", button.dataset.channel);
});

function renderSectionFilterSelect() {
  if (!sectionSelectEl) return;
  if (!sectionSelectEl.options.length) {
    SECTION_DEFS.forEach((section) => {
      const option = document.createElement("option");
      option.value = section.id;
      option.textContent = section.label;
      sectionSelectEl.appendChild(option);
    });
  }
  sectionSelectEl.value = state.activeSection;
}

// Periodicals have issue dates, not 24-hour scores. Respect the current desk and filters.
function filteredIssues() {
  if (state.activeSection !== "hot" || (state.newsChannel && state.newsChannel !== "other") ||
      (state.siteFilter && state.siteFilter !== "bestblogs") || state.authorFilter ||
      (state.sourceTypeFilter && state.sourceTypeFilter !== "aggregate") || state.signalLevelFilter) return [];
  return state.periodicals.items.filter(item => RadarWeekly.matches(item, state.query));
}

function renderSectionSummary(filteredItems = null) {
  if (state.activeSection === "craft") {
    if (sectionSummaryEl) sectionSummaryEl.textContent = "跟着 Nature、Science 及其子刊学做科研。";
    renderStickySummary();
    return;
  }
  if (state.activeSection === "research_ai") {
    if (sectionSummaryEl) sectionSummaryEl.textContent = "研究者把哪一步交给 AI，又怎样核实结果？";
    renderStickySummary();
    return;
  }
  if (!sectionSummaryEl) return;
  const section = SECTION_BY_ID[state.activeSection] || SECTION_BY_ID.hot;
  const items = filteredItems || getFilteredItems();
  const highCount = items.filter((item) => isHighPriorityItem(item)).length;
  const sources = new Set(items.map((item) => item.source || item.site_name || item.site_id).filter(Boolean));
  if (state.activeSection === "grant_policy") {
    const datedCount = items.filter((item) => item.published_at && item.grant_date_status !== "unknown").length;
    const unknownDateCount = Math.max(0, items.length - datedCount);
    const entryCount = state.grantGroup === "conference"
      ? fmtNumber(new Set(items.map(RadarMeetings.kind).filter(Boolean)).size) + " 个会议系列"
      : fmtNumber(sources.size) + " 个信息入口";
    sectionSummaryEl.textContent = state.query.trim()&&!items.length?"选题与政策在当前范围内没有匹配结果。":
      `共 ${fmtNumber(items.length)} 条 · ${entryCount}${unknownDateCount ? " · " + fmtNumber(unknownDateCount) + " 条日期待核" : ""}`;
    renderStickySummary();
    return;
  }
  if (state.activeSection === "grant_books") {
    sectionSummaryEl.textContent = "按主题选书，也可以搜索导读里的教学和科研问题。";
    renderStickySummary();
    return;
  }
  if (state.activeSection === "slow_professor") {
    const articles = items.filter(item => !pendingArticle(item));
    const pending = items.length - articles.length;
    const latest = articles.filter(item => item.published_at).sort((a,b) => timelineMs(b) - timelineMs(a))[0];
    const details = [`${state.query.trim() ? "找到" : "共"} ${fmtNumber(articles.length)} 篇`];
    if (latest) details.push(`最新发布 ${timeLabelText(latest)}（北京时间）`);
    if (pending) details.push(`待核实 ${fmtNumber(pending)} 条`);
    sectionSummaryEl.textContent = details.join(" · ");
    renderStickySummary();
    return;
  }
  if (state.activeSection === "github_projects") {
    const starTotal = items.reduce((sum, item) => sum + Number(item.stars || 0), 0);
    sectionSummaryEl.textContent = `${fmtNumber(items.length)} 个项目 · ${fmtNumber(sources.size)} 个推荐来源 · 共 ${fmtNumber(starTotal)} stars`;
    renderStickySummary();
    return;
  }
  if (state.activeSection === "model_scores") {
    const updated = modelScoreTimeText();
    const count = state.modelScoreData?.research_metrics?.length || 0;
    sectionSummaryEl.textContent = `${count} 个科研与工作流指标 · ${updated}`;
    renderStickySummary();
    return;
  }
  if (!items.length && filteredIssues().length) {
    sectionSummaryEl.textContent = "周刊按期号从新到旧排列，点击标题可阅读原文。";
    renderStickySummary();
    return;
  }
  const modeText = state.mode === "all" ? (state.allDedup ? "全量去重" : "全量原始") : "AI强相关";
  const windowText = state.activeSection === "creator" ? `过去 ${fmtNumber(state.creatorWindowDays)} 天 · 热度优先` : "过去 24 小时";
  const sectionName = section.id === "hot" ? "资讯" : section.label;
  const dates = RadarReader.timeSummary(items, state.generatedAt);
  sectionSummaryEl.textContent = dates || `${windowText} · ${fmtNumber(items.length)} 条 ${sectionName}信号 · ${modeText}`;
  renderStickySummary();
}

function siteRatioText(siteStats) {
  if (siteStats.issues) return fmtNumber(siteStats.issues) + " 期";
  const count = Number(siteStats.count || 0);
  const raw = Number(siteStats.raw_count ?? siteStats.count ?? 0);
  if (!raw) {
    const scanned = Number(siteRow(siteStats.site_id)?.item_count || 0);
    if (!count && scanned) return `24h 0 · 已扫 ${fmtNumber(scanned)}`;
    if (!count) return "已扫 0";
    return `${fmtNumber(count)} 条`;
  }
  if (raw === count) return `${fmtNumber(count)} 条`;
  return `${fmtNumber(count)}/${fmtNumber(raw)} · ${Math.round((count / raw) * 100)}%AI`;
}

function renderSiteFilters() {
  const stats = [...currentSiteStats()];
  if (state.activeSection === "hot" && (!state.newsChannel || state.newsChannel === "other") && state.periodicals.items.length) {
    stats.push({site_id:"bestblogs", site_name:RadarWeekly.site, issues:state.periodicals.items.length});
  }

  siteSelectEl.innerHTML = '<option value="">全部站点</option>';
  stats.forEach((s) => {
    const opt = document.createElement("option");
    opt.value = s.site_id;
    opt.textContent = `${s.site_name} (${siteRatioText(s)})`;
    siteSelectEl.appendChild(opt);
  });
  siteSelectEl.value = state.siteFilter;

  sitePillsEl.innerHTML = "";
  const allPill = document.createElement("button");
  allPill.className = `pill ${state.siteFilter === "" ? "active" : ""}`;
  allPill.textContent = "全部";
  allPill.onclick = () => {
    state.siteFilter = "";
    renderSiteFilters();
    renderBolePicks();
    renderList();
  };
  sitePillsEl.appendChild(allPill);

  if (state.authorFilter) {
    const authorPill = document.createElement("button");
    authorPill.type = "button";
    authorPill.className = "pill active author-filter-pill";
    authorPill.textContent = `X 博主 ${state.authorFilter} ×`;
    authorPill.title = "清除博主筛选";
    authorPill.onclick = () => {
      state.authorFilter = "";
      state.siteFilter = "";
      state.siteGroupsExpanded = false;
      renderSiteFilters();
      renderBolePicks();
      renderList();
    };
    sitePillsEl.appendChild(authorPill);
  }

  stats.forEach((s) => {
    const btn = document.createElement("button");
    btn.className = `pill ${state.siteFilter === s.site_id ? "active" : ""}`;
    btn.textContent = `${s.site_name} ${siteRatioText(s)}`;
    btn.onclick = () => {
      state.siteFilter = s.site_id;
      if (s.site_id !== "socialdata_x") state.authorFilter = "";
      renderSiteFilters();
      renderBolePicks();
      renderList();
    };
    sitePillsEl.appendChild(btn);
  });
}

function renderModeSwitch() {
  modeAiBtnEl.classList.toggle("active", state.mode === "ai");
  modeAllBtnEl.classList.toggle("active", state.mode === "all");
  if (allDedupeWrapEl) allDedupeWrapEl.classList.toggle("show", state.mode === "all");
  if (allDedupeToggleEl) allDedupeToggleEl.checked = state.allDedup;
  if (allDedupeLabelEl) allDedupeLabelEl.textContent = state.allDedup ? "去重开" : "去重关";
  if (state.activeSection === "grant_policy") {
    modeHintEl.textContent = "科研政策 · 按原文链接去重";
  } else if (state.activeSection === "craft") {
    modeHintEl.textContent = "按任务找方法 · 每日检索近期新文";
  } else if (state.activeSection === "grant_books") {
    modeHintEl.textContent = "豆瓣高分 · 京东好评 · 读书笔记";
  } else if (state.activeSection === "slow_professor") {
    modeHintEl.textContent = `慢教授的科研江湖文章 · 累计 ${fmtNumber(state.slowProfessorItems.length)} 篇 · 近一周 ${fmtNumber(slowProfessorRecent7dCount())} 篇`;
  } else if (state.activeSection === "github_projects") {
    modeHintEl.textContent = `GitHub项目 · ${fmtNumber(state.githubProjectItems.length)} 个`;
  } else if (state.activeSection === "model_scores") {
    modeHintEl.textContent = `模型评分 · ${fmtNumber(state.modelScoreItems.length)} 条`;
  } else if (state.activeSection === "research_ai") {
    modeHintEl.textContent = "顶刊周选 · 学者手记 · 调查与报告";
  } else if (state.mode === "ai") {
    modeHintEl.textContent = `AI强相关 · ${fmtNumber(state.totalAi)} 条`;
  } else {
    const allCount = state.allDedup
      ? (state.totalAllMode || state.itemsAll.length)
      : (state.totalRaw || state.itemsAllRaw.length);
    modeHintEl.textContent = `全量 · ${state.allDedup ? "去重开" : "去重关"} · ${fmtNumber(allCount)} 条`;
  }
  if (listTitleEl) {
    listTitleEl.textContent = listTitleText();
  }
  renderAdvancedSummary();
  renderSectionSummary();
}

function listTitleText() {
  if (state.activeSection === "craft") return "科研基本功";
  if (state.activeSection === "research_ai") return "全球学者的 AI 科研实践";
  const section = SECTION_BY_ID[state.activeSection] || SECTION_BY_ID.hot;
  if (state.activeSection === "grant_policy") return "按来源浏览";
  if (state.activeSection === "grant_books") return "高校教师书架";
  if (state.activeSection === "slow_professor") return "慢教授的科研江湖文章";
  if (state.activeSection === "github_projects") return "GitHub · 好玩项目榜";
  if (state.activeSection === "model_scores") return "模型评分";
  const pool = state.mode === "all"
    ? (state.allDedup ? "情报流 · 全量去重" : "情报流 · 全量原始")
    : "情报流";
  return state.activeSection === "hot" ? pool : `${section.label} · ${pool}`;
}

function renderListSortTools() {
  if (!listSortToolsEl) return;
  listSortToolsEl.hidden = ["model_scores","grant_books","craft"].includes(state.activeSection);
  if (["model_scores","grant_books","craft"].includes(state.activeSection)) return;
  const validSort = LIST_SORT_DEFS.some((item) => item.id === state.listSort);
  if (!validSort) state.listSort = "priority";
  listSortToolsEl.querySelectorAll("[data-sort]").forEach((button) => {
    const active = button.dataset.sort === state.listSort;
    button.classList.toggle("active", active);
    button.setAttribute("aria-pressed", active ? "true" : "false");
  });
}

function itemSourceSortKey(item) {
  return [
    sourceSignal(item),
    item.site_name || item.site_id || "",
    item.source || "",
  ].join(" ").trim() || "来源";
}

function sortItemsForList(items) {
  if (state.activeSection === "model_scores") {
    return [...items].sort((a, b) => {
      const bySource = (MODEL_SCORE_SOURCE_ORDER[a.source] ?? 99) - (MODEL_SCORE_SOURCE_ORDER[b.source] ?? 99);
      if (bySource !== 0) return bySource;
      return Number(a.rank || 999) - Number(b.rank || 999) || Number(b.score || b.ai_score || 0) - Number(a.score || a.ai_score || 0);
    });
  }
  const sorted = [...items];
  if (state.listSort === "latest") {
    return sorted.sort((a, b) => timelineMs(b) - timelineMs(a) || itemPriorityScore(b) - itemPriorityScore(a));
  }
  if (state.listSort === "ai") {
    return sorted.sort((a, b) => scorePercent(b) - scorePercent(a) || itemPriorityScore(b) - itemPriorityScore(a) || timelineMs(b) - timelineMs(a));
  }
  if (state.listSort === "source") {
    const counts = new Map();
    sorted.forEach((item) => {
      const key = itemSourceSortKey(item);
      counts.set(key, (counts.get(key) || 0) + 1);
    });
    return sorted.sort((a, b) => {
      const aKey = itemSourceSortKey(a);
      const bKey = itemSourceSortKey(b);
      const byCount = (counts.get(bKey) || 0) - (counts.get(aKey) || 0);
      if (byCount !== 0) return byCount;
      const bySource = aKey.localeCompare(bKey, "zh-CN");
      if (bySource !== 0) return bySource;
      return itemPriorityScore(b) - itemPriorityScore(a) || timelineMs(b) - timelineMs(a);
    });
  }
  return sorted.sort((a, b) => itemPriorityScore(b) - itemPriorityScore(a) || timelineMs(b) - timelineMs(a));
}

function effectiveAllItems() {
  return state.allDedup ? state.itemsAll : state.itemsAllRaw;
}

function pendingArticle(item) {
  return !item.title && !item.title_zh || /标题待核实/.test(itemTitleText(item));
}

function appendPendingArticles(items) {
  if (!items.length) return;
  const details = document.createElement("details");
  details.className = "pending-articles";
  details.append(signalPart("summary", "", "标题待核实的公众号原文（" + items.length + "）"));
  for (const item of items) {
    const link = signalPart("a", "", itemTitleText(item) + " ↗");
    link.href = RadarReader.link(item.url) || "#";
    link.target = "_blank";
    link.rel = "noopener noreferrer";
    details.append(link);
  }
  newsListEl.append(details);
}

function slowProfessorDisplayItems() {
  return Array.isArray(state.slowProfessorItems) ? state.slowProfessorItems : [];
}

function slowProfessorRecent7dCount() {
  const declared = Number(state.slowProfessorData?.recent_7d_count);
  if (Number.isFinite(declared) && declared >= 0) return declared;
  return slowProfessorDisplayItems().filter((item) => item?.is_recent_7d).length;
}

function modeItems() {
  return state.mode === "all" ? effectiveAllItems() : state.itemsAi;
}

function sectionItems(items = modeItems(), sectionId = state.activeSection) {
  if (sectionId === "craft" || sectionId === "projects") return [];
  if (sectionId === "research_ai") return researchAiItems();
  if (sectionId === "grant_policy") {
    return [...(state.grantPolicyItems || [])].sort((a, b) => timelineMs(b) - timelineMs(a));
  }
  if (sectionId === "grant_books") {
    const groupOrder = new Map((state.grantBookData?.groups || []).map((group, index) => [group.id, index]));
    return [...(state.grantBookItems || [])].sort((a, b) => {
      const byGroup = (groupOrder.get(a.group) ?? 99) - (groupOrder.get(b.group) ?? 99);
      if (byGroup !== 0) return byGroup;
      const byDecision = String(a.gate_decision || "").localeCompare(String(b.gate_decision || ""), "zh-CN");
      if (byDecision !== 0) return byDecision;
      return String(a.title || "").localeCompare(String(b.title || ""), "zh-CN");
    });
  }
  if (sectionId === "slow_professor") {
    return slowProfessorDisplayItems().sort((a, b) => timelineMs(b) - timelineMs(a));
  }
  if (sectionId === "github_projects") {
    return [...(state.githubProjectItems || [])].sort((a, b) => itemPriorityScore(b) - itemPriorityScore(a) || Number(b.stars || 0) - Number(a.stars || 0));
  }
  if (sectionId === "model_scores") {
    return [...(state.modelScoreItems || [])].sort((a, b) => {
      const bySource = (MODEL_SCORE_SOURCE_ORDER[a.source] ?? 99) - (MODEL_SCORE_SOURCE_ORDER[b.source] ?? 99);
      if (bySource !== 0) return bySource;
      return Number(a.rank || 999) - Number(b.rank || 999) || Number(b.score || b.ai_score || 0) - Number(a.score || a.ai_score || 0);
    });
  }
  if (sectionId === "creator") {
    const creatorSource = state.mode === "all" ? state.creatorItemsAll : state.creatorItemsAi;
    return [...creatorSource].sort((a, b) => creatorHotScore(b) - creatorHotScore(a) || timelineMs(b) - timelineMs(a));
  }
  const source = Array.isArray(items) ? items : [];
  if (sectionId === "hot") {
    return [...source].sort((a, b) => itemPriorityScore(b) - itemPriorityScore(a) || timelineMs(b) - timelineMs(a));
  }
  return source.filter((item) => itemMatchesSection(item, sectionId));
}

function grantBookSearchText(item) {
  return [
    item.title,
    item.authors,
    item.publisher,
    item.group,
    item.gate_decision,
    item.one_sentence_conclusion,
    item.real_problem,
    item.core_tension,
    item.why_for_university_teachers,
    item.fit,
    item.not_fit,
    item.first_reading_route,
    item.evidence_boundary,
  ].filter(Boolean).join(" ");
}

// Keep source-specific searches intact: deduplicate only after filtering by site.
function uniqueGrantLinks(items) {
  const seen = new Set();
  return items.filter(({url}) => {
    if (!url || url === "#") return true;
    if (seen.has(url)) return false;
    seen.add(url);
    return true;
  });
}

const grantGroups = [
  ["", "全部"], ["official", "基金委动态"], ["policy", "政策研究"],
  ["journal", "学术期刊"], ["conference", RadarMeetings.name], ["other", "其他"],
];

function grantGroup(item) {
  if (RadarMeetings.isMeeting(item)) return "conference";
  if (item.site_id === "grant_most_service" || /国家重点研发计划|国家科技重大专项/.test(item.title || "")) return "policy";
  if (item.site_id === "grant_nsfc" || item.site_id === "grant_nsfc_guides") return "official";
  if (["policy", "research_policy"].includes(item.grant_source_type)) return "policy";
  if (item.grant_source_type === "journal") return "journal";
  return "other";
}

function grantTopic(item) {
  const note = state.grantNotes.get(item.url);
  if (note?.type) return note.type;
  if (RadarMeetings.kind(item)==="grant_shuangqing") return "双清论坛";
  if (grantGroup(item) === "official") {
    if (/征集.*指南建议/.test(item.title)) return "指南建议征集";
    if (/评审会议|启动会|召开/.test(item.title)) return "基金委动态";
    if (/项目指南|申报指南|申请指南/.test(item.title)) return "项目指南";
  }
  return item.grant_topic || item.source || "科研动态";
}

// Chinese notice dates are calendar dates, even for readers outside China.
function grantDate(item) {
  if (item.retained_at) return "上次收录 " + fmtTime(item.retained_at);
  if (RadarMeetings.isMeeting(item)) return RadarMeetings.localDate(item).replaceAll("-", ".");
  if (!item.published_at || item.grant_date_status === "unknown") return item.grant_date_label || "日期待核";
  const date = new Date(item.published_at);
  if (!Number.isFinite(date.getTime())) return "日期待核";
  return date.toLocaleDateString("sv-SE", {timeZone:"Asia/Shanghai"}).replaceAll("-", ".");
}

function grantReading(item) {
  const note = state.grantNotes.get(item.url);
  if (note) return note.summary;
  const text = cleanBriefText(item.summary_zh || item.summary || item.abstract || "", 190);
  if (text.startsWith("中国科技期刊国际传播和知识服务平台是")) return "";
  // Some feeds only provide a month/day or a duplicate headline.
  return text.length >= 12 && text !== itemTitleText(item) ? text : "";
}

function getFilteredItems() {
  const q = state.query.trim().toLowerCase();
  const preliminary = sectionItems().filter((item) => {
    if (state.newsChannel && newsChannel(item) !== state.newsChannel) return false;
    if (state.activeSection === "grant_policy" && state.grantGroup && grantGroup(item) !== state.grantGroup) return false;
    if (state.siteFilter && item.site_id !== state.siteFilter) return false;
    if (state.authorFilter && (item.site_id !== "socialdata_x" || item.source !== state.authorFilter)) return false;
    if (state.sourceTypeFilter && itemSourceType(item) !== state.sourceTypeFilter) return false;
    if (!q) return true;
    if (state.activeSection === "slow_professor") {
      return [item.title, item.title_zh, item.site_name, item.source, item.article_theme, item.summary, item.article_type]
        .join(" ").toLowerCase().includes(q);
    }
    const hay = state.activeSection === "grant_books"
      ? grantBookSearchText(item).toLowerCase()
      : `${item.title || ""} ${item.title_zh || ""} ${item.title_en || ""} ${item.site_name || ""} ${item.source || ""} ${RadarMeetings.kind(item)==="grant_xssc"?"香山会议":""}`.toLowerCase();
    return hay.includes(q);
  });
  const items = state.activeSection === "grant_policy" ? uniqueGrantLinks(preliminary) : preliminary;
  const multiKeys = multiSourceEventKeys(items);
  return items.filter((item) => itemMatchesSignalLevel(item, multiKeys));
}

function itemTitleText(item) {
  return (item.title_zh || item.title || item.title_en || "未命名更新").trim();
}

function scorePercent(item) {
  const score = Number(item.ai_score ?? item.score ?? 0);
  if (!Number.isFinite(score) || score <= 0) return 0;
  return Math.round(score <= 1 ? score * 100 : score);
}

function normalizedPercent(value) {
  const score = Number(value);
  if (!Number.isFinite(score) || score <= 0) return 0;
  return Math.max(0, Math.min(100, Math.round(score <= 1 ? score * 100 : score)));
}

function scoreTone(score) {
  if (score >= 90) return "hot";
  if (score >= 75) return "strong";
  return "watch";
}

function itemLabelTone(item) {
  const label = item.ai_label || "";
  if (item.site_id === "official_ai") return "official";
  if (item.site_id === "aihot" || label === "curated_hotlist") return "hot";
  if (itemSections(item).has("grant_policy")) return "official";
  if (itemSections(item).has("slow_professor")) return "community";
  if (itemSections(item).has("github_projects")) return "devtools";
  if (itemSections(item).has("creator")) return "creator";
  if (label === "model_release") return "models";
  if (label === "developer_tool" || label === "developer_tooling" || label === "infrastructure" || label === "infra_compute") return "devtools";
  if (label === "research_paper") return "research";
  if (label === "industry_business") return "industry";
  if (label === "ai_product_update" || label === "agent_workflow" || label === "robotics") return "products";
  if (itemSections(item).has("community")) return "community";
  return "default";
}

function itemTagTone(label) {
  const text = String(label || "");
  if (text.includes("多源")) return "strong";
  if (text.includes("官方")) return "official";
  if (text.includes("精选") || text.includes("热点")) return "hot";
  if (text.includes("HN")) return "aggregate";
  if (text.includes("GitHub") || text.includes("开源项目")) return "devtools";
  if (text.includes("国自然") || text.includes("科研政策")) return "official";
  if (text.includes("科研写作")) return "research";
  if (text.includes("模型")) return "models";
  if (text.includes("开发")) return "devtools";
  if (text.includes("研究")) return "research";
  if (text.includes("自媒体")) return "creator";
  if (text.includes("社区")) return "community";
  if (text.includes("产品")) return "products";
  if (text.includes("行业")) return "industry";
  return "default";
}

function itemTagChip(label) {
  const tag = document.createElement("span");
  tag.className = `signal-tag tone-${itemTagTone(label)}`;
  tag.textContent = label;
  return tag;
}

function setSourceBadge(el, label, tone = "default", title = "") {
  el.className = `source source-chip kind-${tone}`;
  el.innerHTML = "";
  if (title) el.title = title;
  const dot = document.createElement("span");
  dot.className = "source-dot";
  dot.setAttribute("aria-hidden", "true");
  const text = document.createElement("span");
  text.className = "source-chip-label";
  text.textContent = label || "来源";
  el.append(dot, text);
}

function sourceTierPercent(item) {
  if (item.site_id === "official_ai") return 100;
  if (item.site_id === "aihot") return 90;
  const rank = Number(item.source_tier_rank);
  if (!Number.isFinite(rank)) return 38;
  return Math.max(28, Math.min(86, 86 - rank * 9));
}

function editorialPercent(item) {
  const aihotScore = normalizedPercent(item.aihot_score);
  if (aihotScore) return aihotScore;
  if (item.site_id === "official_ai") return 90;
  if (item.site_id === "aihot") return 78;
  const internal = scorePercent(item);
  return internal ? Math.max(45, Math.round(internal * 0.72)) : 36;
}

function freshnessPercent(item, halfLifeHours = 48) {
  const ageMs = Date.now() - timelineMs(item);
  if (!Number.isFinite(ageMs) || ageMs < 0) return 100;
  const ageHours = ageMs / 3600000;
  return Math.max(0, Math.min(100, Math.round(100 * Math.pow(0.5, ageHours / halfLifeHours))));
}

function itemPriorityScore(item) {
  if (itemSections(item).has("github_projects")) return normalizedPercent(item.github_project_score || item.ai_score);
  const creatorScore = creatorHotScore(item);
  if (creatorScore && itemSections(item).has("creator")) return creatorScore;
  const internal = scorePercent(item);
  const editorial = editorialPercent(item);
  const source = sourceTierPercent(item);
  const freshness = freshnessPercent(item);
  const signal = Array.isArray(item.ai_signals) ? Math.min(100, item.ai_signals.length * 18) : 0;
  return Math.round((editorial * 0.3) + (source * 0.22) + (internal * 0.2) + (freshness * 0.18) + (signal * 0.1));
}

function labelText(item) {
  if (item.site_id === "wechat_slow_professor") {
    return item.article_type || "文章";
  }
  const labels = {
    ai_general: "AI信号",
    model_release: "模型发布",
    agent_workflow: "Agent工作流",
    ai_product_update: "产品更新",
    developer_tooling: "开发工具",
    developer_tool: "开发工具",
    infrastructure: "基础设施",
    infra_compute: "基础设施",
    industry_business: "行业动态",
    research_paper: "研究论文",
    research_policy: "科研政策",
    research_writing: "科研写作",
    github_project: "开源项目",
    robotics: "机器人",
    curated_hotlist: "热点",
    ai_tech: "技术趋势",
  };
  return labels[item.ai_label] || item.ai_label || "精选信号";
}

function itemHaystack(item) {
  return [
    item.title,
    item.title_zh,
    item.title_en,
    item.title_original,
    item.source,
    item.site_name,
    item.site_id,
    item.ai_label,
    ...(Array.isArray(item.ai_signals) ? item.ai_signals : []),
  ].filter(Boolean).join(" ").toLowerCase();
}

function matchesAny(text, patterns) {
  return patterns.some((pattern) => pattern.test(text));
}

function itemSections(item) {
  const hay = itemHaystack(item);
  const contentHay = [
    item.title,
    item.title_zh,
    item.title_en,
    item.title_original,
    item.source,
    item.site_name,
    item.site_id,
    ...(Array.isArray(item.ai_signals) ? item.ai_signals : []),
  ].filter(Boolean).join(" ").toLowerCase();
  const sections = new Set();
  const label = item.ai_label || "";
  const source = `${item.source || ""} ${item.site_name || ""}`.toLowerCase();
  if (GRANT_POLICY_SITE_IDS.has(item.site_id) || item.source_tier === "grant_policy") {
    sections.add("grant_policy");
  }
  if (item.site_id === "wechat_slow_professor" || item.source_tier === "slow_professor") {
    sections.add("slow_professor");
  }
  if (item.source_tier === "github_projects" || String(item.site_id || "").startsWith("github_")) {
    sections.add("github_projects");
  }
  if (item.source_tier === "model_scores" || item.site_id === "model_scores") {
    sections.add("model_scores");
  }
  const hasExplicitModelTerm = matchesAny(contentHay, [
    /gpt[-\s]?\d|claude|gemini|grok|llama|qwen|deepseek|mistral|kimi\s?k\d|glm|gemma|模型|model|weights|权重|多模态|视频生成|diffusion|sora|seedance|llm|大模型/,
  ]);
  const looksLikeToolOrProduct = matchesAny(hay, [
    /skill|copilot|codex|cli|api|sdk|dashboard|workflow|tool|工具|助手|应用|插件|工作流|支付宝|浏览器|搜索/,
  ]);

  if (
    hasExplicitModelTerm ||
    (label === "model_release" && !looksLikeToolOrProduct)
  ) sections.add("models");

  if (
    label === "ai_product_update" ||
    label === "agent_workflow" ||
    label === "robotics" ||
    matchesAny(hay, [
      /app|product|agent|workflow|siri|copilot|chatgpt|perplexity|runway|suno|支付宝|产品|应用|智能体|机器人|浏览器|搜索|助手|生成工具|办公|教育/,
    ])
  ) sections.add("products");

  if (
    label === "developer_tool" ||
    label === "developer_tooling" ||
    label === "infra_compute" ||
    matchesAny(hay, [
      /github|cursor|codex|copilot|openrouter|api|sdk|mcp|cli|framework|inference|推理|开发者|开源|代码|编程|算力|芯片|nvidia|cloud|部署|benchmarking|token/,
    ])
  ) sections.add("devtools");

  if (
    item.site_id === "hackernews" ||
    item.site_id === "zeli" ||
    source.includes("hacker news") ||
    source.includes("hackernews") ||
    source.includes("hn algolia")
  ) sections.add("hn");

  if (
    label === "industry_business" ||
    matchesAny(hay, [
      /funding|raised|ipo|acquire|acquisition|lawsuit|regulation|policy|white house|pentagon|nvidia|salesforce|meta|microsoft|融资|收购|上市|监管|政策|裁员|估值|债券|芯片|公司|行业|政府|五角大楼|白宫/,
    ])
  ) sections.add("industry");

  if (
    label === "research_paper" ||
    matchesAny(hay, [
      /paper|arxiv|research|benchmark|eval|dataset|lmsys|rdi|berkeley|huggingface daily papers|论文|研究|基准|评测|数据集|训练|k-means|speculative decoding/,
    ])
  ) sections.add("research");

  if (
    item.site_id === "tikhub_douyin" ||
    item.site_id === "tikhub_xiaohongshu" ||
    source.includes("douyin") ||
    source.includes("xiaohongshu") ||
    source.includes("小红书") ||
    source.includes("抖音")
  ) sections.add("creator");

  if (
    item.site_id === "wechat_slow_professor" ||
    item.site_id === "waytoagi" ||
    item.site_id === "followbuilders" ||
    item.site_id === "aibase" ||
    source.includes("it之家") ||
    source.includes("36氪") ||
    source.includes("掘金") ||
    source.includes("readhub") ||
    source.includes("aibase") ||
    source.includes("公众号") ||
    source.includes("宝玉") ||
    source.includes("小互") ||
    source.includes("ayi") ||
    matchesAny(hay, [
      /waytoagi|社区|公众号|阿里|通义|千问|智谱|kimi|月之暗面|minimax|字节|火山|百度|腾讯|华为|蚂蚁|讯飞|国内|中文|开源中国|少数派|虎嗅/,
    ])
  ) sections.add("community");

  if (!sections.size) sections.add("industry");
  return sections;
}

function itemMatchesSection(item, sectionId) {
  return sectionId === "hot" || newsTopic(item) === sectionId;
}

function sectionBadgeLabel(sectionId) {
  return SECTION_BY_ID[sectionId]?.label || "栏目";
}

function reasonText(item) {
  const creatorScore = creatorHotScore(item);
  if (creatorScore && itemSections(item).has("creator")) {
    const metrics = item.creator_metrics || {};
    const parts = [
      `赞 ${fmtNumber(metrics.likes)}`,
      `藏 ${fmtNumber(metrics.collects)}`,
      `评 ${fmtNumber(metrics.comments)}`,
      `转 ${fmtNumber(metrics.shares)}`,
    ];
    if (Number(item.creator_freshness_bonus || 0) > 0) parts.push("24h 加分");
    return `一周互动：${parts.join(" · ")}`;
  }
  if (itemSections(item).has("github_projects")) {
    const stars = Number(item.stars || 0);
    const language = item.language || "未标注语言";
    const sources = Array.isArray(item.recommend_sources) ? item.recommend_sources.slice(0, 3).join(" / ") : item.site_name;
    return `推荐来源：${sources || "GitHub"} · ${stars ? `${fmtNumber(stars)} stars` : "热度待核"} · ${language}`;
  }
  const signals = Array.isArray(item.ai_signals) ? item.ai_signals.filter(Boolean).slice(0, 3) : [];
  if (signals.length) return `命中方向：${signals.join(" / ")}`;
  const explanation = {
    matched_ai_signal: "内容涉及 AI 技术或应用",
    matched_broad_ai_plus_tech_signal: "与 AI 相关的科技动态",
    zeli_24h_hot_allowlist: "技术社区热门讨论",
    curated_media_source_filter: "来自科技媒体精选",
    trusted_ai_source_default_keep: "来自 AI 专业信息源"
  };
  if (Object.hasOwn(explanation,item.ai_relevance_reason)) return explanation[item.ai_relevance_reason];
  return "来源与标题信号通过筛选";
}

function timelineIso(item) {
  const published = item.published_at || "";
  const seen = item.first_seen_at || "";
  const generated = state.generatedAt || "";
  if (itemSections(item).has("grant_policy") && !published && item.grant_date_status === "unknown") {
    return "";
  }
  // The public-account archive has its own update time, independent of the AI news snapshot.
  if (published && item.site_id === "wechat_slow_professor") return published;
  if (published && generated) {
    const publishedMs = new Date(published).getTime();
    const generatedMs = new Date(generated).getTime();
    if (Number.isFinite(publishedMs) && Number.isFinite(generatedMs) && publishedMs > generatedMs + 10 * 60 * 1000) {
      return seen || published;
    }
  }
  return published || seen;
}

function timelineMs(item) {
  const d = new Date(timelineIso(item));
  return Number.isNaN(d.getTime()) ? 0 : d.getTime();
}

function timeLabelText(item, fallbackIso = "") {
  if (item.retained_at) return "上次收录 " + fmtTime(item.retained_at);
  if (deskFor(state.activeSection)?.id === "news" && (item.first_seen_at || item.published_at)) {
    return RadarReader.when(item,state.generatedAt,fmtTime);
  }
  if (itemSections(item).has("grant_policy")) return grantDate(item);
  if (itemSections(item).has("slow_professor")) {
    if (item.date_status === "confirmed_entry") return item.date_label || "已确认入口";
    if (!item.published_at) return item.date_label || "日期待核";
    return fmtTime(item.published_at, "Asia/Shanghai");
  }
  if (itemSections(item).has("github_projects")) {
    return item.github_project_date_label || "本次收录";
  }
  return fmtTime(timelineIso(item) || fallbackIso);
}

function normalizedEventText(text) {
  return String(text || "")
    .toLowerCase()
    .replace(/https?:\/\/\S+/g, "")
    .replace(/[\s\u3000]+/g, "")
    .replace(/[，。、“”‘’：:；;！!？?（）()\[\]【】《》<>·.,/\\|_-]/g, "");
}

function eventKey(item) {
  const raw = itemTitleText(item);
  const bracket = raw.match(/《([^》]{4,40})》/);
  if (bracket) return `book:${normalizedEventText(bracket[1]).slice(0, 36)}`;

  const normalized = normalizedEventText(raw);
  const model = normalized.match(/(bitcpmcann|deepseekv\d+(?:pro)?|grokv\d+(?:medium)?|gemini\d+(?:\.\d+)?(?:flash|pro)?|gpt\d+(?:\.\d+)?|llama\d+)/);
  if (model) return `entity:${model[1]}`;

  return `title:${normalized.slice(0, 34)}`;
}

function itemIdentityKeys(item) {
  const keys = new Set();
  if (!item) return keys;
  const url = item.url || item.primary_url;
  if (url) keys.add(`url:${url}`);
  if (item.id) keys.add(`id:${item.id}`);
  const title = item.title_zh || item.title || item.title_en || item.title_original;
  if (title) {
    keys.add(`event:${eventKey({ ...item, title, title_zh: item.title_zh || title })}`);
    keys.add(`title:${normalizedEventText(title).slice(0, 34)}`);
  }
  return keys;
}

function storyIdentityKeys(story) {
  const keys = new Set();
  if (!story) return keys;
  const refs = [
    { id: story.story_id, title: story.title, url: story.primary_url || story.url },
    story.primary_item,
    ...(Array.isArray(story.sources) ? story.sources : []),
    ...(Array.isArray(story.items) ? story.items : []),
  ].filter(Boolean);
  refs.forEach((ref) => {
    itemIdentityKeys(ref).forEach((key) => keys.add(key));
  });
  return keys;
}

function headlineRowIdentityKeys(row) {
  const keys = new Set();
  if (!row) return keys;
  const refs = [
    row.item,
    ...(Array.isArray(row.rows) ? row.rows.map((entry) => entry.item).filter(Boolean) : []),
  ].filter(Boolean);
  refs.forEach((ref) => {
    itemIdentityKeys(ref).forEach((key) => keys.add(key));
  });
  return keys;
}

function excludedStoryKeySet(rows) {
  const keys = new Set();
  rows.forEach((row) => {
    headlineRowIdentityKeys(row).forEach((key) => keys.add(key));
  });
  return keys;
}

function storyHasAnyKey(story, keys) {
  if (!keys || !keys.size) return false;
  for (const key of storyIdentityKeys(story)) {
    if (keys.has(key)) return true;
  }
  return false;
}

function sourceSignal(item) {
  const site = item.site_name || "";
  const source = item.source || "";
  const hay = `${site} ${source}`.toLowerCase();
  if (site === "AI HOT") return "AI HOT精选";
  if (item.site_id === "wechat_slow_professor" || hay.includes("慢教授")) return "慢教授的科研江湖文章";
  if (hay.includes("hackernews") || hay.includes("hacker news")) return "HN热议";
  if (hay.includes("hellogithub")) return "HelloGitHub";
  if (hay.includes("科技爱好者周刊") || hay.includes("weekly")) return "科技周刊";
  if (hay.includes("awesome")) return "Awesome";
  if (source.includes("GitHub · Trending Today") || hay.includes("github")) return "GitHub趋势";
  if (site === "Official AI Updates") return "官方更新";
  if (site === "Follow Builders") return "Builders";
  if (site === "TikHub Douyin" || hay.includes("tikhub douyin")) return "抖音自媒体";
  if (site === "TikHub Xiaohongshu" || hay.includes("tikhub xiaohongshu")) return "小红书自媒体";
  if (site === "AIbase") return "AIbase";
  if (site === "OPML RSS") return "OPML";
  return site || "来源";
}

function sourcePriority(item) {
  const signal = sourceSignal(item);
  if (signal === "官方更新") return 100;
  if (signal === "AI HOT精选") return 90;
  if (signal === "AIbase") return 82;
  if (signal === "慢教授的科研江湖文章") return 82;
  if (signal === "HelloGitHub") return 80;
  if (signal === "科技周刊") return 76;
  if (signal === "Awesome") return 68;
  if (signal === "Builders") return 74;
  if (signal === "抖音自媒体" || signal === "小红书自媒体") return 70;
  if (signal === "OPML") return 68;
  if (signal === "HN热议" || signal === "GitHub趋势") return 62;
  return 50;
}

function clusterBoleEvents(rows) {
  const clusters = new Map();
  rows.forEach((row) => {
    const key = eventKey(row.item);
    if (!clusters.has(key)) clusters.set(key, { key, rows: [], signals: new Set(), score: 0, primary: row });
    const cluster = clusters.get(key);
    cluster.rows.push(row);
    cluster.signals.add(sourceSignal(row.item));
    const currentPrimary = cluster.primary;
    const betterPrimary = sourcePriority(row.item) - sourcePriority(currentPrimary.item)
      || row.score - currentPrimary.score
      || timelineMs(row.item) - timelineMs(currentPrimary.item);
    if (betterPrimary > 0) cluster.primary = row;
  });
  return Array.from(clusters.values()).map((cluster) => {
    const signals = Array.from(cluster.signals);
    const maxScore = Math.max(...cluster.rows.map((row) => row.score));
    const sourceBonus = Math.min(12, Math.max(0, signals.length - 1) * 6);
    const candidateBonus = signals.some((s) => s === "AI HOT精选") ? 8
      : signals.some((s) => s === "HN热议" || s === "GitHub趋势") ? 6
      : signals.some((s) => s === "官方更新") ? 5
      : 0;
    return {
      item: cluster.primary.item,
      index: cluster.primary.index,
      rows: cluster.rows,
      sourceSignals: signals,
      sourceCount: signals.length,
      mergedCount: cluster.rows.length,
      score: Math.min(100, Math.round(maxScore + sourceBonus + candidateBonus)),
    };
  });
}

function storyTimeMs(story, key) {
  const iso = story && story[key];
  if (!iso) return 0;
  const d = new Date(iso);
  return Number.isNaN(d.getTime()) ? 0 : d.getTime();
}

function storyScore(story) {
  const raw = (story && (story.importance_score ?? story.score ?? story.importance)) || 0;
  const score = Number(raw);
  if (!Number.isFinite(score) || score <= 0) return 0;
  return Math.round(score <= 1 ? score * 100 : score);
}

function storyImportanceTone(label) {
  if (!label) return "watch";
  if (label.includes("重大")) return "hot";
  if (label.includes("官方")) return "official";
  if (label.includes("多源")) return "strong";
  if (label.includes("行业")) return "watch";
  return "watch";
}

function storyPrimaryTitleText(story) {
  const primary = (story && story.primary_item) || {};
  const bilingual = String(primary.title || (story && story.title) || "").trim();
  if (bilingual.includes(" / ")) {
    const [zh, en] = bilingual.split(" / ");
    return (zh || en || bilingual).trim();
  }
  return bilingual || "未命名更新";
}

function storyPrimaryEnText(story) {
  const primary = (story && story.primary_item) || {};
  const bilingual = String(primary.title || (story && story.title) || "").trim();
  if (bilingual.includes(" / ")) {
    const [, en] = bilingual.split(" / ");
    return (en || "").trim();
  }
  return "";
}

function storySourceCount(story) {
  const sources = Array.isArray(story && story.sources) ? story.sources : [];
  const explicit = Number(story && story.duplicate_count);
  if (Number.isFinite(explicit) && explicit > 0) return explicit;
  return Math.max(1, sources.length);
}

function storyDurationLabel(earliest, latest) {
  if (!earliest || !latest || earliest === latest) return "";
  const start = new Date(earliest).getTime();
  const end = new Date(latest).getTime();
  if (!Number.isFinite(start) || !Number.isFinite(end)) return "";
  const minutes = Math.round(Math.abs(end - start) / 60000);
  if (minutes < 20) return "短时集中";
  if (minutes < 60) return `发酵 ${minutes} 分钟`;
  const hours = Math.floor(minutes / 60);
  const rest = minutes % 60;
  return rest ? `发酵 ${hours}小时${rest}分` : `发酵 ${hours}小时`;
}

function formatStoryTime(story) {
  const earliest = story.earliest_at;
  const latest = story.latest_at;
  if (latest && earliest && latest !== earliest) {
    return { latest, rangeLabel: storyDurationLabel(earliest, latest) };
  }
  return { latest: latest || earliest, rangeLabel: "" };
}

function pickBoleItems(items) {
  const ranked = [...items]
    .map((item, index) => ({ item, index, score: scorePercent(item) }))
    .filter((row) => row.score > 0)
    .sort((a, b) => {
      const byScore = b.score - a.score;
      if (byScore !== 0) return byScore;
      return timelineMs(b.item) - timelineMs(a.item) || a.index - b.index;
    });

  const sorted = clusterBoleEvents(ranked).sort((a, b) => {
    const byMultiSource = b.sourceCount - a.sourceCount;
    const byScore = b.score - a.score;
    return byMultiSource || byScore || timelineMs(b.item) - timelineMs(a.item) || a.index - b.index;
  });

  const picked = [];
  const addPick = (cluster) => {
    if (cluster && !picked.includes(cluster) && picked.length < 8) picked.push(cluster);
  };
  ["AI HOT精选", "HN热议", "GitHub趋势"].forEach((signal) => {
    addPick(sorted.find((cluster) => cluster.sourceSignals.includes(signal)));
  });
  sorted.forEach(addPick);
  return picked;
}

function boleReasonText(row) {
  const signals = row.sourceSignals || [];
  const sourceText = signals.length ? `来源命中：${signals.join(" / ")}` : "来源命中：单源";
  const mergeText = row.mergedCount > 1 ? `合并${row.mergedCount}条同事件` : "单条事件";
  return `${sourceText} · ${mergeText} · ${reasonText(row.item)}`;
}

function cleanBriefText(text, max = 220) {
  const raw = String(text || "").trim();
  if (!raw) return "";
  const probe = document.createElement("textarea");
  probe.innerHTML = raw.replace(/<[^>]*>/g, " ").replaceAll("<","&lt;");
  const plain = (probe.value || probe.textContent || raw).replace(/\s+/g, " ").trim();
  if (!plain) return "";
  if (plain.length <= max) return plain;
  return `${plain.slice(0, Math.max(0, max - 1)).trim()}…`;
}

function githubProjectPlainDescription(item, max = 170) {
  const mention = Array.isArray(item.mention_summaries)
    ? item.mention_summaries.find(Boolean)
    : "";
  const raw = cleanBriefText(mention || item.description || item.summary || item.title, 320);
  if (!raw) return "这个开源项目的用途需要打开 README 进一步确认。";
  const withoutPrefix = raw.replace(/^[^：:]{1,48}[：:]\s*/, "").trim();
  return cleanBriefText(withoutPrefix || raw, max);
}

function githubProjectFunReason(item) {
  const sources = Array.isArray(item.recommend_sources) ? item.recommend_sources.filter(Boolean) : [];
  const sourceText = sources.length ? sources.slice(0, 3).join("、") : "公开 GitHub 来源";
  const stars = Number(item.stars || 0);
  const language = item.language || "未标注语言";
  const topics = Array.isArray(item.topics) ? item.topics.filter(Boolean).slice(0, 4) : [];
  const hay = [
    item.title,
    item.description,
    item.summary,
    ...(Array.isArray(item.mention_summaries) ? item.mention_summaries : []),
    topics.join(" "),
  ].join(" ").toLowerCase();
  const traits = [];
  if (sources.length > 1) traits.push(`被 ${sourceText} 同时推荐`);
  else traits.push(`被 ${sourceText} 推荐`);
  if (stars) traits.push(`${fmtNumber(stars)} stars，已有真实关注度`);
  if (language && language !== "未标注语言") traits.push(`主要用 ${language} 写成`);
  if (/game|游戏|斗地主|poker|solar|visual|3d|browser|desktop|gui|可视化|桌面|浏览器/.test(hay)) traits.push("能直接打开体验，反馈很直观");
  if (/ai|llm|mcp|agent|voice|speech|asr|whisper|claude|codex|gemini|智能|语音/.test(hay)) traits.push("和 AI/Agent 工作流有连接点");
  if (/cli|terminal|docker|self-host|offline|local|本地|离线|自托管|命令行/.test(hay)) traits.push("适合自己部署或顺手改造");
  if (topics.length) traits.push(`主题标签：${topics.join(" / ")}`);
  return cleanBriefText(traits.slice(0, 4).join("；"), 230);
}

function githubProjectExplainerText(item) {
  const purpose = githubProjectPlainDescription(item);
  const fun = githubProjectFunReason(item);
  return `项目用途：${purpose} 好玩在哪里：${fun}。`;
}

function insightSummaryText(item, context = {}, max = 260) {
  return cleanBriefText(
    item.summary
      || context.summary
      || context.description
      || item.description
      || item.abstract
      || item.preview
      || item.excerpt,
    max
  );
}

function paperLikeItem(item) {
  if (itemSections(item).has("github_projects")) return false;
  const hay = [
    item.ai_label,
    item.grant_source_type,
    item.site_id,
    item.site_name,
    item.source,
    item.title,
    item.title_zh,
    item.title_en,
  ].filter(Boolean).join(" ").toLowerCase();
  return item.ai_label === "research_paper"
    || item.grant_source_type === "journal"
    || ["grant_fundamental_research", "grant_bnsfc", "grant_csb"].includes(item.site_id)
    || /arxiv|paper|journal|article|论文|期刊|fundamental research|science bulletin|科学通报|中国科学基金/.test(hay);
}

function firstSentence(text, max = 160) {
  const clean = cleanBriefText(text, max);
  if (!clean) return "";
  const match = clean.match(/^(.+?[。！？.!?])\s+/);
  return cleanBriefText(match ? match[1] : clean, max);
}

function titleBeforeVerb(title) {
  const match = String(title || "").match(/^(.+?)\b(?:reveals?|enables?|improves?|detects?|identifies?|shows?|demonstrates?|predicts?|uncovers?|provides?)\b/i);
  return cleanBriefText(match ? match[1] : "", 120);
}

function titleAfterVerb(title) {
  const match = String(title || "").match(/\b(?:reveals?|enables?|improves?|detects?|identifies?|shows?|demonstrates?|predicts?|uncovers?|provides?)\s+(.+)$/i);
  return cleanBriefText(match ? match[1] : "", 140);
}

function titleMethodClause(title) {
  const byClause = String(title || "").match(/\b(?:using|via|with|based on|by)\s+(.+)$/i);
  const beforeVerb = titleBeforeVerb(title);
  if (beforeVerb) return beforeVerb;
  if (byClause) return cleanBriefText(byClause[1], 130);
  return "";
}

function titleProblemClause(title) {
  const text = String(title || "");
  const detection = text.match(/\b(?:detection|detecting|diagnosis|classification|prediction|quantification|measurement|assessment|identification)\s+of\s+(.+?)(?:\s+(?:using|via|with|based on|by)\b|$)/i);
  if (detection) return `围绕 ${cleanBriefText(detection[1], 120)} 的检测、识别或评估问题。`;
  const forClause = text.match(/\bfor\s+(.+?)(?:\s+(?:using|via|with|based on|by)\b|$)/i);
  if (forClause) return `服务于 ${cleanBriefText(forClause[1], 120)} 这一应用或研究问题。`;
  const inClause = text.match(/\bin\s+(.+?)(?:\s+(?:using|via|with|based on|by)\b|$)/i);
  if (inClause) return `聚焦 ${cleanBriefText(inClause[1], 120)} 场景中的机制或方法问题。`;
  return "";
}

function abstractSentences(text, maxSentences = 12) {
  const clean = cleanBriefText(text, 1600);
  if (!clean) return [];
  return clean
    .replace(/^abstract\s+/i, "")
    .split(/(?<=[。！？.!?])\s+/)
    .map((sentence) => cleanBriefText(sentence, 210))
    .filter(Boolean)
    .slice(0, maxSentences);
}

function pickSentence(sentences, patterns, fallback = "") {
  const hit = sentences.find((sentence) => patterns.some((pattern) => pattern.test(sentence)));
  return hit || fallback || "";
}

function paperFeynmanLine(plainText, evidence = "") {
  const cleanEvidence = cleanBriefText(evidence, 230);
  return cleanEvidence ? `${plainText} 原文线索：${cleanEvidence}` : plainText;
}

function paperInsightRows(item, context = {}) {
  const title = itemTitleText(item);
  const summary = insightSummaryText(item, context, 1600);
  const sentences = abstractSentences(summary);
  const method = titleMethodClause(title);
  const result = titleAfterVerb(title);
  const abstractProblem = pickSentence(sentences, [
    /challenge|problem|bottleneck|risk|difficult|limitation|limited|gap|because/i,
    /问题|挑战|瓶颈|困难|不足|受限|风险|由于/,
  ]);
  const abstractExisting = pickSentence(sentences, [
    /conventional|traditional|currently|existing|mainstream|rather than/i,
    /传统|现有|已有|目前|常规|主流/,
  ]);
  const abstractMethod = pickSentence(sentences, [
    /we present|we propose|this study|this paper|we develop|we designed|employs|leverages|uses|based on/i,
    /本文|本研究|提出|构建|开发|采用|利用|通过/,
  ]);
  const abstractResult = pickSentence(sentences, [
    /\bwe show\b|\bwe demonstrate\b|\bachieved?\b|\bachieving\b|\bimproved?\b|\boutperform|\baccuracy\b|\bsignificant/i,
    /结果|表明|实现|提高|显著|证明|达到|优于/,
  ]);
  const abstractWeakness = pickSentence(sentences, [
    /limited|risk|false-negative|noise|variability|vulnerability|gap|bottleneck/i,
    /不足|受限|风险|噪声|波动|脆弱|差距|瓶颈/,
  ]);
  const problem = abstractProblem || firstSentence(summary, 170) || titleProblemClause(title);
  return [
    {
      label: "问题",
      text: paperFeynmanLine(
        "大白话：作者先指出一个卡点，也就是为什么这个问题难、容易出错或值得研究。",
        problem || `围绕《${cleanBriefText(title, 120)}》所指主题，识别一个机制、方法或应用层面的关键问题。`
      ),
    },
    {
      label: "已有做法",
      text: paperFeynmanLine(
        "大白话：先看过去通常怎么做，作者是在和哪种老办法、常规办法或主流方案比较。",
        abstractExisting
      ),
    },
    {
      label: "为何不够",
      text: paperFeynmanLine(
        "大白话：旧办法的问题通常是不够稳、不够准、不够快，或到了复杂真实场景就容易失灵。",
        abstractWeakness
      ),
    },
    {
      label: "本文做法",
      text: paperFeynmanLine(
        "大白话：这篇文章的核心贡献，是换了一个办法、平台或解释框架来处理这个问题。",
        abstractMethod || (method ? `题名显示主要用 ${method} 切入。` : "")
      ),
    },
    {
      label: "结果",
      text: paperFeynmanLine(
        "大白话：最后看它到底有没有变好，重点盯住准确率、灵敏度、效率、适用范围或验证场景。",
        abstractResult || (result ? `题名声称带来 ${result}；具体指标、样本量和局限需看原文。` : "")
      ),
    },
  ];
}

function newsInsightText(item, context = {}) {
  if (itemSections(item).has("grant_policy")) {
    return grantReading(item);
  }
  const summary = insightSummaryText(item, context, 260);
  if (summary) return summary;
  if (itemSections(item).has("creator")) {
    return `${reasonText(item)}。建议打开原文核对观点、案例和评论区反馈。`;
  }
  return `${itemTitleText(item)}。建议打开原文核对关键事实、发布时间和影响范围。`;
}

function buildInsightNode(item, context = {}) {
  const node = document.createElement("div");
  const isPaper = paperLikeItem(item);
  node.className = `story-insight ${isPaper ? "paper-insight" : "news-insight"}`;

  const title = document.createElement("div");
  title.className = "story-insight-title";
  title.textContent = isPaper
    ? `论文速读（${insightSummaryText(item, context) ? "摘要线索" : "题名线索"}）`
    : "简要内容";
  node.appendChild(title);

  if (isPaper) {
    const qa = document.createElement("div");
    qa.className = "paper-qa";
    paperInsightRows(item, context).forEach((row) => {
      const line = document.createElement("div");
      line.className = "paper-qa-row";
      const label = document.createElement("span");
      label.className = "paper-qa-label";
      label.textContent = row.label;
      const text = document.createElement("span");
      text.className = "paper-qa-text";
      text.textContent = row.text;
      line.append(label, text);
      qa.appendChild(line);
    });
    node.appendChild(qa);
  } else {
    const text = document.createElement("div");
    text.className = "story-insight-text";
    text.textContent = newsInsightText(item, context);
    node.appendChild(text);
  }

  return node;
}

function buildBoleLead(row) {
  const { item, score } = row;
  const lead = document.createElement("a");
  lead.className = "bole-lead-card";
  lead.href = RadarReader.link(item.url) || "#";
  lead.target = "_blank";
  lead.rel = "noopener noreferrer";

  const top = document.createElement("div");
  top.className = "bole-lead-top";
  const kicker = document.createElement("span");
  kicker.className = "bole-kicker";
  kicker.textContent = `${labelText(item)} · ${timeLabelText(item)}`;
  const scoreEl = document.createElement("strong");
  scoreEl.className = `bole-score-orb ${scoreTone(score)}`;
  scoreEl.innerHTML = `<span>${score}</span><small>分</small>`;
  top.append(kicker, scoreEl);

  const title = document.createElement("div");
  title.className = "bole-lead-title";
  title.textContent = itemTitleText(item);

  const reason = document.createElement("div");
  reason.className = "bole-lead-reason";
  reason.textContent = reasonText(item);

  const foot = document.createElement("div");
  foot.className = "bole-lead-foot";
  foot.append(signalPart("span","",item.site_name || "来源"),signalPart("span","",item.source || "未分区"));

  lead.append(top, title, reason, foot);
  return lead;
}

function buildBoleTimelineRow(row, rank) {
  const { item, score } = row;
  const link = document.createElement("a");
  link.className = "bole-row";
  link.href = RadarReader.link(item.url) || "#";
  link.target = "_blank";
  link.rel = "noopener noreferrer";

  if (state.activeSection === "grant_policy") {
    link.className = "grant-followup";
    link.append(signalPart("span", "follow-topic", grantTopic(item)),
      signalPart("span", "follow-title", itemTitleText(item)),
      signalPart("time", "follow-date", grantDate(item)),
      signalPart("span", "signal-arrow", "↗"));
    return link;
  }

  const time = document.createElement("time");
  time.className = "bole-row-time";
  time.textContent = timeLabelText(item);
  if (state.activeSection === "slow_professor") {
    const body = signalPart("div", "bole-row-body", "");
    body.append(signalPart("div", "bole-row-meta", labelText(item)),
      signalPart("div", "bole-row-title", itemTitleText(item)),
      signalPart("div", "bole-row-reason", item.summary || ""));
    link.append(time, body);
    return link;
  }

  const body = document.createElement("div");
  body.className = "bole-row-body";
  const meta = document.createElement("div");
  meta.className = "bole-row-meta";
  meta.append(signalPart("span","","#"+rank),signalPart("span","",item.site_name || "来源"),signalPart("strong","",score+"分"));
  (row.sourceSignals || []).slice(0, 4).forEach((signal) => {
    appendSourceChip(meta, signal, sourceSignalTone(signal), "source-chip source-hit");
  });
  const title = document.createElement("div");
  title.className = "bole-row-title";
  title.textContent = itemTitleText(item);
  const reason = document.createElement("div");
  reason.className = "bole-row-reason";
  reason.textContent = boleReasonText(row);
  body.append(meta, title, reason, buildInsightNode(item, row));

  link.append(time, body);
  return link;
}

function buildStoryCard(story, rank) {
  const link = document.createElement("a");
  link.className = "story-row";
  const primary = story.primary_item || {};
  link.href = RadarReader.link(primary.url || story.primary_url || story.url) || "#";
  link.target = "_blank";
  link.rel = "noopener noreferrer";

  const time = document.createElement("div");
  time.className = "story-time";
  const { latest, rangeLabel } = formatStoryTime(story);
  const labelEl = document.createElement("span");
  labelEl.className = "story-time-label";
  labelEl.textContent = "最新";
  const latestEl = document.createElement("span");
  latestEl.className = "story-time-latest";
  latestEl.textContent = fmtTime(latest);
  time.append(labelEl, latestEl);
  if (rangeLabel) {
    const rangeEl = document.createElement("span");
    rangeEl.className = "story-time-range";
    rangeEl.textContent = rangeLabel;
    rangeEl.title = "最早来源到最新来源的时间差，不是距离现在多久。";
    time.appendChild(rangeEl);
  }

  const body = document.createElement("div");
  body.className = "story-body";

  const meta = document.createElement("div");
  meta.className = "story-meta";
  const rankEl = document.createElement("span");
  rankEl.className = "story-rank";
  rankEl.textContent = `#${rank}`;
  meta.appendChild(rankEl);
  if (story.importance_label) {
    const imp = document.createElement("span");
    imp.className = `story-importance ${storyImportanceTone(story.importance_label)}`;
    imp.textContent = story.importance_label;
    meta.appendChild(imp);
  }
  const sourceCount = storySourceCount(story);
  const countEl = document.createElement("span");
  countEl.className = "story-count";
  countEl.textContent = `${sourceCount} 个来源`;
  meta.appendChild(countEl);
  const displayScore = storySortScore(story);
  if (displayScore > 0) {
    const scoreEl = document.createElement("strong");
    scoreEl.className = `story-score ${state.boleView === "hot" ? "heat" : ""}`.trim();
    scoreEl.title = state.boleView === "hot"
      ? "热度分 = 多源强度 × 时间衰减"
      : "编辑重要性分";
    scoreEl.innerHTML = `<span>${displayScore}</span><small>${state.boleView === "hot" ? "热度" : "分"}</small>`;
    meta.appendChild(scoreEl);
  }
  body.appendChild(meta);

  const sources = Array.isArray(story.sources) ? story.sources : [];
  if (sources.length) {
    const sourcesEl = document.createElement("div");
    sourcesEl.className = "story-sources";
    sources.slice(0, 6).forEach((src) => {
      const kind = sourceKind(src.site_id);
      const label = src.source || src.source_name || "来源";
      const tag = sourceChip(label, kind.tone, "story-source-chip source-chip");
      sourcesEl.appendChild(tag);
    });
    if (sources.length > 6) {
      const more = document.createElement("span");
      more.className = "story-source-more";
      more.textContent = `+${sources.length - 6}`;
      sourcesEl.appendChild(more);
    }
    body.appendChild(sourcesEl);
  }

  const title = document.createElement("div");
  title.className = "story-title";
  const primaryTitle = storyPrimaryTitleText(story);
  const enTitle = storyPrimaryEnText(story);
  if (enTitle && enTitle !== primaryTitle) {
    const zh = document.createElement("span");
    zh.className = "story-title-zh";
    zh.textContent = primaryTitle;
    const sub = document.createElement("span");
    sub.className = "story-title-en";
    sub.textContent = enTitle;
    title.append(zh, sub);
  } else {
    title.textContent = primaryTitle;
  }
  body.appendChild(title);
  body.appendChild(buildInsightNode(primary, story));

  link.append(time, body);
  return link;
}

const HOT_DECAY_HOURS = 12;
const HOT_SCORE_SCALE = 60;

function storyHotness(story) {
  const sources = storySourceCount(story);
  if (sources < 2) return 0;
  const latest = storyTimeMs(story, "latest_at") || storyTimeMs(story, "earliest_at");
  const ageHours = latest ? Math.max(0, (Date.now() - latest) / 3600000) : 24;
  return (sources - 1) * Math.exp(-ageHours / HOT_DECAY_HOURS);
}

function storyHotScore(story) {
  const raw = storyHotness(story);
  if (raw <= 0) return 0;
  return Math.max(1, Math.min(100, Math.round(raw * HOT_SCORE_SCALE)));
}

function storySortScore(story) {
  return state.boleView === "hot" ? storyHotScore(story) : storyScore(story);
}

function hotStories(stories) {
  return stories
    .filter((story) => storyHotness(story) > 0)
    .sort((a, b) => {
      const byHotScore = storyHotScore(b) - storyHotScore(a);
      if (byHotScore !== 0) return byHotScore;
      const byHotRaw = storyHotness(b) - storyHotness(a);
      if (byHotRaw !== 0) return byHotRaw;
      const byEditorial = storyScore(b) - storyScore(a);
      if (byEditorial !== 0) return byEditorial;
      return storyTimeMs(b, "latest_at") - storyTimeMs(a, "latest_at");
    });
}

function renderBoleBrief(stories) {
  bolePicksListEl.innerHTML = "";
  bolePicksListEl.className = "bole-board";

  const hot = hotStories(stories);
  const hotAvailable = hot.length >= 2;
  // 宁缺毋滥: the hot view only exists when there is real multi-source heat.
  if (boleViewToggleEl) boleViewToggleEl.hidden = !hotAvailable;
  if (!hotAvailable) state.boleView = "timeline";
  if (boleHotBtnEl) boleHotBtnEl.classList.toggle("active", state.boleView === "hot");
  if (boleTimelineBtnEl) boleTimelineBtnEl.classList.toggle("active", state.boleView !== "hot");

  let sorted;
  let metaLabel;
  if (state.boleView === "hot") {
    sorted = hot;
    metaLabel = `当前热点 · ${fmtNumber(sorted.length)} 簇 · 按热度分排序`;
  } else {
    sorted = [...stories].sort((a, b) => {
      const aLatest = storyTimeMs(a, "latest_at") || storyTimeMs(a, "earliest_at");
      const bLatest = storyTimeMs(b, "latest_at") || storyTimeMs(b, "earliest_at");
      if (aLatest !== bLatest) return bLatest - aLatest;
      return storyScore(b) - storyScore(a);
    });
    const topScore = Math.max(...sorted.map((s) => storyScore(s)));
    metaLabel = topScore > 0
      ? `故事时间线 · ${fmtNumber(sorted.length)} 条 · 最高 ${topScore} 分`
      : `故事时间线 · ${fmtNumber(sorted.length)} 条`;
  }

  const list = document.createElement("div");
  list.className = "bole-compact-list bole-timeline";
  const defaultLimit = state.boleView === "hot" ? BOLE_HOT_LIMIT : BOLE_TIMELINE_LIMIT;
  const visibleStories = state.boleExpanded ? sorted : sorted.slice(0, defaultLimit);
  visibleStories.forEach((story, index) => {
    list.appendChild(buildStoryCard(story, index + 1));
  });
  bolePicksListEl.appendChild(list);

  if (sorted.length > defaultLimit) {
    const moreBtn = document.createElement("button");
    moreBtn.type = "button";
    moreBtn.className = "bole-more-btn";
    moreBtn.textContent = state.boleExpanded
      ? "收起"
      : (state.boleView === "hot" ? "展开全部热点" : "展开完整时间线");
    moreBtn.addEventListener("click", () => {
      state.boleExpanded = !state.boleExpanded;
      renderBolePicks();
    });
    bolePicksListEl.appendChild(moreBtn);
  }

  const generatedAt = state.dailyBrief && state.dailyBrief.generated_at;
  bolePicksMetaEl.textContent = generatedAt ? `${metaLabel} · ${fmtTime(generatedAt)}` : metaLabel;
  document.dispatchEvent(new CustomEvent("aiRadar:briefRendered"));
}

function renderBoleFallback(picks) {
  bolePicksListEl.innerHTML = "";
  bolePicksListEl.className = "bole-board";

  const note = document.createElement("div");
  note.className = "bole-fallback-note";
  note.textContent = "故事合并数据暂未生成，先展示伯乐候选信号。";
  bolePicksListEl.appendChild(note);

  if (!picks.length) {
    const empty = document.createElement("div");
    empty.className = "bole-empty";
    empty.textContent = "当前数据里没有可展示的评分字段。";
    bolePicksListEl.appendChild(empty);
    return;
  }

  const timelinePicks = [...picks].sort((a, b) => {
    const byTime = timelineMs(b.item) - timelineMs(a.item);
    if (byTime !== 0) return byTime;
    return b.score - a.score || a.index - b.index;
  });
  const list = document.createElement("div");
  list.className = "bole-compact-list";
  const visiblePicks = state.boleExpanded ? timelinePicks : timelinePicks.slice(0, BOLE_TIMELINE_LIMIT);
  visiblePicks.forEach((row, index) => {
    list.appendChild(buildBoleTimelineRow(row, index + 1));
  });
  bolePicksListEl.appendChild(list);
  if (timelinePicks.length > BOLE_TIMELINE_LIMIT) {
    const moreBtn = document.createElement("button");
    moreBtn.type = "button";
    moreBtn.className = "bole-more-btn";
    moreBtn.textContent = state.boleExpanded ? "收起" : "展开完整时间线";
    moreBtn.addEventListener("click", () => {
      state.boleExpanded = !state.boleExpanded;
      renderBolePicks();
    });
    bolePicksListEl.appendChild(moreBtn);
  }
  document.dispatchEvent(new CustomEvent("aiRadar:briefRendered"));
}

function storyMatchesFilteredItems(story, filteredItems) {
  if (
    state.activeSection === "hot" &&
    !state.newsChannel &&
    !state.siteFilter &&
    !state.authorFilter &&
    !state.sourceTypeFilter &&
    !state.signalLevelFilter &&
    !state.query.trim()
  ) return true;
  const urls = new Set(filteredItems.map((item) => item.url).filter(Boolean));
  const ids = new Set(filteredItems.map((item) => item.id).filter(Boolean));
  const storyRefs = [
    story.primary_item,
    ...(Array.isArray(story.sources) ? story.sources : []),
    ...(Array.isArray(story.items) ? story.items : []),
  ].filter(Boolean);
  return storyRefs.some((ref) => (ref.url && urls.has(ref.url)) || (ref.id && ids.has(ref.id)));
}

function briefStories() {
  return Array.isArray(state.dailyBrief?.items) ? state.dailyBrief.items : [];
}

function mergedStories() {
  return Array.isArray(state.storiesMerged?.stories) ? state.storiesMerged.stories : [];
}

function storyStableKey(story) {
  if (!story) return "";
  return story.story_id || story.primary_url || story.url || story.primary_item?.url || story.title || "";
}

function uniqueStories(stories, excludeKeys = new Set(), excludeIdentityKeys = new Set()) {
  const seen = new Set(excludeKeys);
  return stories.filter((story) => {
    const key = storyStableKey(story);
    if (key && seen.has(key)) return false;
    if (storyHasAnyKey(story, excludeIdentityKeys)) return false;
    if (key) seen.add(key);
    return true;
  });
}

function currentStoryPools(filteredItems) {
  if (state.activeSection === "creator") return { brief: [], merged: [], followup: [] };
  const brief = briefStories().filter((story) => storyMatchesFilteredItems(story, filteredItems));
  const merged = mergedStories().filter((story) => storyMatchesFilteredItems(story, filteredItems));
  const briefKeys = new Set(brief.map(storyStableKey).filter(Boolean));
  const briefIdentityKeys = new Set();
  brief.forEach((story) => storyIdentityKeys(story).forEach((key) => briefIdentityKeys.add(key)));
  return {
    brief,
    merged,
    followup: uniqueStories(merged, briefKeys, briefIdentityKeys),
  };
}

function storyRowsForPool(stories) {
  const source = Array.isArray(stories) ? stories : [];
  const pool = state.boleView === "hot"
    ? hotStories(source).slice(0, BOLE_HOT_LIMIT)
    : latestStories(source).slice(0, BOLE_TIMELINE_LIMIT);
  return pool.map(storyToBoleRow);
}

function storyCandidateCounts(stories) {
  const source = Array.isArray(stories) ? stories : [];
  const hotTotal = hotStories(source).length;
  const timelineTotal = source.length;
  return {
    hot: Math.min(BOLE_HOT_LIMIT, hotTotal),
    timeline: Math.min(BOLE_TIMELINE_LIMIT, timelineTotal),
    hotTotal,
    timelineTotal,
  };
}

function latestStories(stories) {
  return [...(Array.isArray(stories) ? stories : [])].sort((a, b) => {
    const aLatest = storyTimeMs(a, "latest_at") || storyTimeMs(a, "earliest_at");
    const bLatest = storyTimeMs(b, "latest_at") || storyTimeMs(b, "earliest_at");
    if (aLatest !== bLatest) return bLatest - aLatest;
    return storyScore(b) - storyScore(a);
  });
}

function renderStoryViewPanel(stories, excludedRows = []) {
  const panel = document.createElement("div");
  panel.className = "bole-story-panel";

  const hot = hotStories(stories);
  let baseSorted;
  let metaLabel;
  if (state.boleView === "hot") {
    baseSorted = hot;
    metaLabel = hot.length
      ? `当前热点 · ${fmtNumber(hot.length)} 簇 · 按热度分排序`
      : "当前热点 · 暂无多源聚簇";
  } else {
    baseSorted = [...stories].sort((a, b) => {
      const aLatest = storyTimeMs(a, "latest_at") || storyTimeMs(a, "earliest_at");
      const bLatest = storyTimeMs(b, "latest_at") || storyTimeMs(b, "earliest_at");
      if (aLatest !== bLatest) return bLatest - aLatest;
      return storyScore(b) - storyScore(a);
    });
    metaLabel = `故事时间线 · ${fmtNumber(baseSorted.length)} 条 · 最新优先`;
  }

  const excludeKeys = excludedStoryKeySet(excludedRows);
  const sorted = excludeKeys.size
    ? baseSorted.filter((story) => !storyHasAnyKey(story, excludeKeys))
    : baseSorted;
  const skippedCount = baseSorted.length - sorted.length;
  const rankOffset = skippedCount > 0 ? excludedRows.length : 0;
  if (skippedCount > 0) {
    metaLabel = state.boleView === "hot"
      ? `当前热点 · ${fmtNumber(baseSorted.length)} 簇 · 续看 #${rankOffset + 1} 起`
      : `故事时间线 · ${fmtNumber(baseSorted.length)} 条 · Top3 后续`;
  }

  if (boleViewToggleEl) {
    boleViewToggleEl.hidden = false;
    if (boleHotBtnEl) boleHotBtnEl.classList.toggle("active", state.boleView === "hot");
    if (boleTimelineBtnEl) boleTimelineBtnEl.classList.toggle("active", state.boleView !== "hot");
  }

  const heading = document.createElement("div");
  heading.className = "bole-story-panel-head";
  heading.textContent = metaLabel;
  panel.appendChild(heading);

  if (!sorted.length) {
    const empty = document.createElement("div");
    empty.className = "bole-empty";
    empty.textContent = skippedCount > 0
      ? "Top3 已覆盖当前筛选下的故事，可切换筛选或时间线继续查看。"
      : state.boleView === "hot"
      ? "当前筛选下没有多源热点，可切换到时间线查看最新故事。"
      : "当前筛选下没有可展示的故事时间线。";
    panel.appendChild(empty);
    return panel;
  }

  const list = document.createElement("div");
  list.className = "bole-compact-list bole-timeline";
  const defaultLimit = state.boleView === "hot" ? BOLE_HOT_LIMIT : BOLE_TIMELINE_LIMIT;
  const visibleStories = state.boleExpanded ? sorted : sorted.slice(0, defaultLimit);
  visibleStories.forEach((story, index) => {
    list.appendChild(buildStoryCard(story, rankOffset + index + 1));
  });
  panel.appendChild(list);

  if (sorted.length > defaultLimit) {
    const moreBtn = document.createElement("button");
    moreBtn.type = "button";
    moreBtn.className = "bole-more-btn";
    moreBtn.textContent = state.boleExpanded
      ? "收起"
      : (skippedCount > 0
        ? (state.boleView === "hot" ? "展开后续热点" : "展开后续时间线")
        : (state.boleView === "hot" ? "展开全部热点" : "展开完整时间线"));
    moreBtn.addEventListener("click", () => {
      state.boleExpanded = !state.boleExpanded;
      renderBolePicks();
    });
    panel.appendChild(moreBtn);
  }

  return panel;
}

function storyToBoleRow(story, index) {
  const enrichStoryItem = (entry) => ({
    ...entry,
    site_name: entry.site_name || entry.source_name || story.source_name || "",
  });
  const item = enrichStoryItem(story.primary_item || story);
  const sourceItems = [
    item,
    ...(Array.isArray(story.sources) ? story.sources.map(enrichStoryItem) : []),
  ].filter(Boolean);
  const sourceSignals = Array.from(new Set(sourceItems.map(sourceSignal)));
  return {
    item,
    index,
    story,
    rows: sourceItems.map((sourceItem) => ({ item: sourceItem })),
    sourceSignals,
    sourceCount: storySourceCount(story),
    mergedCount: Math.max(1, Number(story.duplicate_count) || sourceItems.length),
    score: storySortScore(story),
  };
}

function rankedBriefRows(stories) {
  const sorted = [...stories].sort((a, b) => {
    const aLatest = storyTimeMs(a, "latest_at") || storyTimeMs(a, "earliest_at");
    const bLatest = storyTimeMs(b, "latest_at") || storyTimeMs(b, "earliest_at");
    if (state.boleView === "hot") {
      const byHeat = storyHotScore(b) - storyHotScore(a);
      if (byHeat !== 0) return byHeat;
      const byScore = storyScore(b) - storyScore(a);
      if (byScore !== 0) return byScore;
      return bLatest - aLatest;
    }
    const byScore = storyScore(b) - storyScore(a);
    if (byScore !== 0) return byScore;
    return bLatest - aLatest;
  });
  return sorted.map(storyToBoleRow);
}

function rankedFallbackRows(items) {
  if (state.activeSection === "slow_professor") {
    // Different posts on the same subject are separate works, not competing news reports.
    return [...items].sort((a,b) => timelineMs(b) - timelineMs(a))
      .map((item,index) => ({item, index, score: scorePercent(item), sourceCount: 1}));
  }
  const rows = rankedClustersForItems(items);
  if (state.activeSection === "grant_policy" || state.activeSection === "github_projects") {
    return rows.sort((a, b) => itemPriorityScore(b.item) - itemPriorityScore(a.item) || timelineMs(b.item) - timelineMs(a.item));
  }
  return state.boleView === "hot"
    ? rows.sort((a, b) => b.sourceCount - a.sourceCount || b.score - a.score || timelineMs(b.item) - timelineMs(a.item))
    : rows.sort((a, b) => timelineMs(b.item) - timelineMs(a.item) || b.score - a.score);
}

function buildBoleFollowupPanel(rows, topCount, usesStories) {
  const remaining = rows.slice(topCount);
  if (!remaining.length) return null;

  const panel = document.createElement("div");
  panel.className = "bole-story-panel";
  const heading = document.createElement("div");
  heading.className = "bole-story-panel-head";
  heading.textContent = state.activeSection === "grant_policy" ? "更多科研动态" : "继续阅读";
  panel.appendChild(heading);

  const list = document.createElement("div");
  list.className = state.activeSection === "grant_policy" ? "grant-followups" : "bole-compact-list bole-timeline";
  const followupLimit = 2;
  const visibleRows = state.boleExpanded ? remaining : remaining.slice(0, followupLimit);
  visibleRows.forEach((row, index) => {
    const rank = topCount + index + 1;
    list.appendChild(row.story
      ? buildStoryCard(row.story, rank)
      : buildBoleTimelineRow(row, rank));
  });
  panel.appendChild(list);

  if (remaining.length > followupLimit) {
    const moreBtn = document.createElement("button");
    moreBtn.type = "button";
    moreBtn.className = "bole-more-btn";
    moreBtn.textContent = state.boleExpanded
      ? "收起后续"
      : `展开后续 ${fmtNumber(remaining.length - followupLimit)} 条`;
    moreBtn.addEventListener("click", () => {
      state.boleExpanded = !state.boleExpanded;
      renderBolePicks();
    });
    panel.appendChild(moreBtn);
  }
  return panel;
}

function renderBolePicks() {
  if (!bolePicksListEl || !bolePicksMetaEl) return;
  if (["research_ai", "grant_books", "model_scores", "craft", "projects"].includes(state.activeSection)) {
    bolePicksWrapEl.hidden = true;
    return;
  }
  bolePicksListEl.innerHTML = "";
  bolePicksListEl.className = "top-stories-grid";
  if (boleViewToggleEl) boleViewToggleEl.hidden = true;
  if (bolePicksWrapEl) bolePicksWrapEl.hidden = false;

  const section = SECTION_BY_ID[state.activeSection] || SECTION_BY_ID.hot;
  const matched = getFilteredItems();
  const filtered = state.activeSection === "slow_professor" ? matched.filter(item => !pendingArticle(item)) : matched;
  if (!filtered.length && (matched.length || filteredIssues().length)) {
    bolePicksWrapEl.hidden = true;
    return;
  }
  // A merged story can use a different primary article. Keep filtered views faithful to their rows.
  const storyPools = state.activeSection !== "hot" || state.newsChannel || state.query.trim() || state.siteFilter || state.sourceTypeFilter || state.signalLevelFilter
    ? { brief: [], followup: [], merged: [] }
    : currentStoryPools(filtered);
  const availableStoryPool = storyPools.brief.length
    ? [...storyPools.brief, ...storyPools.followup]
    : storyPools.merged;
  const usesStories = availableStoryPool.length > 0;
  const candidateCounts = storyCandidateCounts(availableStoryPool);
  const hotAvailable = usesStories && candidateCounts.hot >= 2;
  if (usesStories && !hotAvailable && state.boleView === "hot") {
    state.boleView = "timeline";
  }
  const defaultLimit = state.boleView === "hot" ? BOLE_HOT_LIMIT : BOLE_TIMELINE_LIMIT;
  const rows = usesStories
    ? storyRowsForPool(availableStoryPool)
    : rankedFallbackRows(filtered).slice(0, state.activeSection === "grant_policy" && state.grantGroup === "conference" ? filtered.length : defaultLimit);
  const top = rows.slice(0, 3);
  bolePicksListEl.classList.toggle("two-stories", top.length === 2);
  if (topStoriesTitleEl) {
    if (state.activeSection === "grant_policy") {
      const active = grantGroups.find(([key]) => key === state.grantGroup);
      topStoriesTitleEl.textContent = state.grantGroup ? active[1] + "动态" : "基金与科研要闻";
    } else {
      topStoriesTitleEl.textContent = state.activeSection === "hot" ? "今日 AI 资讯" : section.label;
    }
  }
  const storyMeta = usesStories
    ? `展示池：当前热点 ${fmtNumber(candidateCounts.hot)}/${fmtNumber(candidateCounts.hotTotal)} · 多源聚合热点 · 时间线 ${fmtNumber(candidateCounts.timeline)}/${fmtNumber(candidateCounts.timelineTotal)}`
    : `展示池：${fmtNumber(rows.length)} 条`;
  bolePicksMetaEl.textContent = storyMeta;
  if (boleViewToggleEl) {
    boleViewToggleEl.hidden = usesStories ? !hotAvailable : true;
    if (boleHotBtnEl) boleHotBtnEl.classList.toggle("active", state.boleView === "hot");
    if (boleTimelineBtnEl) boleTimelineBtnEl.classList.toggle("active", state.boleView === "timeline");
    if (boleHotBtnEl) boleHotBtnEl.textContent = `当前热点 ${fmtNumber(candidateCounts.hot)}`;
    if (boleTimelineBtnEl) boleTimelineBtnEl.textContent = `时间线 ${fmtNumber(candidateCounts.timeline)}`;
  }

  if (!top.length) {
    const empty = document.createElement("div");
    empty.className = "bole-empty";
    empty.textContent = state.activeSection === "slow_professor"
      ? "没有匹配的公众号文章，请调整搜索或筛选条件。"
      : "当前栏目没有匹配内容。可以换个关键词或调整筛选条件。";
    bolePicksListEl.appendChild(empty);
  } else {
    top.forEach((row, index) => {
      bolePicksListEl.appendChild(buildTopStoryCard(row, index + 1));
    });
  }

  const followup = buildBoleFollowupPanel(rows, top.length, usesStories);
  if (followup) {
    bolePicksListEl.appendChild(followup);
  }
  document.dispatchEvent(new CustomEvent("aiRadar:briefRendered"));
}

function rankedClustersForItems(items) {
  const rows = [...items]
    .map((item, index) => ({
      item,
      index,
      score: state.activeSection === "creator"
        ? creatorHotScore(item)
        : (scorePercent(item) || Math.round(itemPriorityScore(item))),
    }))
    .filter((row) => row.item && (row.score > 0 || row.item.title))
    .sort((a, b) => itemPriorityScore(b.item) - itemPriorityScore(a.item) || timelineMs(b.item) - timelineMs(a.item));

  return clusterBoleEvents(rows).sort((a, b) => {
    const byHeadlineScore = headlineClusterScore(b) - headlineClusterScore(a);
    if (byHeadlineScore !== 0) return byHeadlineScore;
    return timelineMs(b.item) - timelineMs(a.item) || a.index - b.index;
  });
}

function headlineClusterScore(cluster) {
  const base = itemPriorityScore(cluster.item);
  const sourceBoost = Math.min(18, Math.max(0, cluster.sourceCount - 1) * 9);
  const mergeBoost = Math.min(8, Math.max(0, cluster.mergedCount - 1) * 4);
  return Math.min(100, Math.round(base + sourceBoost + mergeBoost));
}

function pickTopHeadlineClusters(clusters, limit = 3) {
  return [...clusters]
    .sort((a, b) => headlineClusterScore(b) - headlineClusterScore(a) || timelineMs(b.item) - timelineMs(a.item) || a.index - b.index)
    .slice(0, limit)
    .map((cluster) => ({ ...cluster, score: headlineClusterScore(cluster) }));
}

function itemTagLabels(item, row = null) {
  const tags = [];
  const sections = itemSections(item);
  if (deskFor(state.activeSection)?.id === "news") tags.push(sectionBadgeLabel(newsTopic(item)));
  if (row?.sourceCount > 1) tags.push("多源报道");
  if (item.site_id === "official_ai") tags.push("官方");
  if (item.site_id === "aihot") tags.push("AI HOT");
  if (sections.has("grant_policy")) tags.push("基金与科研");
  if (sections.has("slow_professor")) tags.push("慢教授的科研江湖文章");
  if (sections.has("github_projects")) tags.push("GitHub项目");
  if (sections.has("models")) tags.push("模型相关");
  if (sections.has("devtools")) tags.push("开发者");
  if (newsChannel(item) === "hn") tags.push("HN 热议");
  if (sections.has("research")) tags.push("研究");
  if (sections.has("creator")) tags.push("创作者");
  if (newsChannel(item) === "community") tags.push("社区");
  return Array.from(new Set(tags)).slice(0, 3);
}

function itemSourceRefs(item, row = null) {
  const refs = [];
  const seen = new Set();
  const add = (label, tone) => {
    const clean = String(label || "").trim();
    if (!clean) return;
    const key = `${tone}:${clean}`;
    if (seen.has(key)) return;
    seen.add(key);
    refs.push({ label: clean, tone });
  };

  if (row && Array.isArray(row.sourceSignals) && row.sourceSignals.length) {
    row.sourceSignals.forEach((signal) => add(signal, sourceSignalTone(signal)));
  } else if (row && Array.isArray(row.rows) && row.rows.length) {
    row.rows.forEach((entry) => {
      const sourceItem = entry.item || {};
      const kind = sourceKind(sourceItem.site_id);
      add(sourceItem.source || sourceItem.site_name || kind.label, kind.tone);
    });
  } else {
    const kind = sourceKind(item.site_id);
    add(item.source || item.site_name || kind.label, kind.tone);
  }

  return refs.length ? refs : [{ label: "来源", tone: "default" }];
}

function priorityGrade(score) {
  if (score >= 92) return "A+";
  if (score >= 82) return "A";
  if (score >= 70) return "B";
  return "C";
}

function signalPart(tag, className, text) {
  const node = document.createElement(tag);
  node.className = className;
  node.textContent = text;
  return node;
}

function buildTopStoryCard(row, rank) {
  const item = row.item;
  const grant = state.activeSection === "grant_policy";
  const note = grant && state.grantNotes.get(item.url);
  const link = document.createElement("a");
  link.className = "top-story-card " + (rank === 1 ? "lead" : "secondary");
  link.href = RadarReader.link(item.url) || "#";
  link.target = "_blank";
  link.rel = "noopener noreferrer";

  const meta = signalPart("div", "signal-meta", "");
  const archive = state.activeSection === "slow_professor";
  const topic = grant ? grantTopic(item) : row.story?.importance_label || labelText(item);
  const source = grant ? item.site_name || item.source : item.site_name || itemSourceRefs(item, row)[0]?.label;
  const timeline = row.story?.latest_at || row.story?.earliest_at || "";
  const date = grant ? grantDate(item) : timeLabelText(item, timeline);
  meta.append(signalPart("span", "signal-topic", topic));
  if (source && source !== topic) meta.append(signalPart("span", "signal-source", source));
  meta.append(signalPart("time", "signal-date", date));

  const title = signalPart("h3", "top-story-title", itemTitleText(item));
  if (rank === 1) {
    // The decorative plot contains no data and never labels the link.
    link.insertAdjacentHTML("afterbegin", '<svg class="signal-art" aria-hidden="true" focusable="false" viewBox="0 0 360 272"><use href="./assets/signal-sweep.svg?v=journal-20261216#radar"/></svg>');
  }
  link.append(meta, title);
  const text = grant ? grantReading(item)
    : itemSections(item).has("github_projects") ? githubProjectPlainDescription(item, 160)
    : cleanBriefText(item.summary_zh || row.story?.summary || insightSummaryText(item, row), 180);
  if (text && text !== title.textContent) link.append(signalPart("p", "top-story-summary", text));

  const foot = signalPart("div", "signal-foot", "");
  if (note?.window) foot.append(signalPart("span", "signal-window", "申报期　" + note.window));
  if (note?.byline) foot.append(signalPart("span", "signal-byline", note.byline));
  if (!grant && !archive) {
    const grade = priorityGrade(Math.max(row.score || 0, row.story ? storyScore(row.story) : headlineClusterScore(row)));
    const labels = itemTagLabels(item, row).filter(label => label !== topic && label !== source);
    foot.append(signalPart("span", "signal-byline", ["优先级 " + grade, ...labels].join(" · ")));
  }
  const action = signalPart("span", "signal-action", note?.action || "阅读原文");
  const arrow = signalPart("span", "signal-arrow", "↗");
  arrow.setAttribute("aria-hidden", "true");
  action.append(arrow);
  foot.append(action);
  link.append(foot);
  return link;
}

function buildIntelCard(item, rank) {
  const card = document.createElement("article");
  card.className = "intel-card";

  const meta = document.createElement("div");
  meta.className = "intel-card-meta";
  const rankEl = document.createElement("span");
  rankEl.className = "intel-card-rank";
  rankEl.textContent = `#${rank}`;
  const time = document.createElement("time");
  time.textContent = timeLabelText(item);
  const score = scorePercent(item);
  const scoreEl = document.createElement("strong");
  scoreEl.className = `intel-score ${scoreTone(score)}`;
  scoreEl.textContent = score ? `AI ${score}分` : "AI观察";
  meta.append(rankEl, time, scoreEl);

  const title = document.createElement("a");
  title.className = "intel-title";
  title.href = RadarReader.link(item.url) || "#";
  title.target = "_blank";
  title.rel = "noopener noreferrer";
  title.textContent = itemTitleText(item);

  const reason = document.createElement("p");
  reason.className = "intel-reason";
  reason.textContent = reasonText(item);

  const tags = document.createElement("div");
  tags.className = "intel-tags";
  itemTagLabels(item).forEach((label) => {
    tags.appendChild(itemTagChip(label));
  });

  const sources = document.createElement("div");
  sources.className = "intel-card-sources";
  const refs = itemSourceRefs(item);
  const count = document.createElement("strong");
  count.textContent = `${fmtNumber(refs.length)} 个来源`;
  sources.appendChild(count);
  refs.slice(0, 3).forEach((ref) => {
    sources.appendChild(sourceChip(ref.label, ref.tone, "source-chip"));
  });

  card.append(meta, title, reason, tags, sources);
  return card;
}

function feedSummaryText(item) {
  if (itemSections(item).has("grant_policy")) {
    const note = state.grantNotes.get(item.url);
    return [grantReading(item), note?.window ? "申报期为 " + note.window : ""].filter(Boolean).join(" ");
  }
  if (itemSections(item).has("github_projects")) {
    return githubProjectExplainerText(item);
  }
  if (itemSections(item).has("model_scores")) {
    return item.summary || `${item.model_name || item.title} 在 ${item.benchmark || item.source || "Vellum 榜单"} 中得分 ${item.score}${item.unit || ""}。`;
  }
  if (itemSections(item).has("slow_professor") && item.summary) {
    return item.summary;
  }
  if (deskFor(state.activeSection)?.id === "news") {
    // Keyword matching is useful for filtering, but it isn't an article summary.
    return item.title_en && !item.title_zh ? "中文译名待补，点击标题可阅读原文。" : "";
  }
  const signals = Array.isArray(item.ai_signals) ? item.ai_signals.filter(Boolean).slice(0, 2) : [];
  if (signals.length) return `相关线索：${signals.join(" / ")}。`;
  const reason = reasonText(item);
  if (reason && !reason.startsWith("来源与标题")) return reason.replace(/^命中方向：/, "相关线索：");
  return `${labelText(item)} · AI 相关度 ${scorePercent(item) || "待评估"}。`;
}

function slowProfessorArticleThemeText(item) {
  if (!itemSections(item).has("slow_professor")) return "";
  return cleanBriefText(item.article_theme || item.article_topic || "", 180);
}

function renderItemNode(item, context = {}) {
  const node = itemTpl.content.firstElementChild.cloneNode(true);
  const metaRow = node.querySelector(".meta-row");
  const siteEl = node.querySelector(".site");
  siteEl.textContent = itemSourceDisplayName(item);
  if (context.source && (context.source === item.source || context.source === itemSourceDisplayName(item))) {
    siteEl.hidden = true;
  }
  if (state.activeSection === "grant_policy") {
    node.querySelector(".title").textContent = itemTitleText(item);
    node.querySelector(".title").href = RadarReader.link(item.url) || "#";
    metaRow.replaceChildren(signalPart("span", "signal-topic", grantTopic(item)),
      signalPart("time", "signal-date", grantDate(item)));
    const summary = node.querySelector(".news-summary");
    summary.textContent = feedSummaryText(item);
    summary.hidden = !summary.textContent;
    return node;
  }
  const kind = sourceKind(item.site_id);
  const categoryEl = node.querySelector(".category");
  categoryEl.textContent = kind.label;
  categoryEl.classList.add(`kind-${kind.tone}`);
  const score = scorePercent(item);
  const creatorScore = creatorHotScore(item);
  const tagEl = document.createElement("span");
  tagEl.className = `ai-tag tone-${itemLabelTone(item)}`;
  tagEl.textContent = item.site_id === "wechat_slow_professor" ? labelText(item)
    : itemSections(item).has("grant_policy")
    ? `${labelText(item)} · ${item.grant_topic || "专题"}`
    : itemSections(item).has("github_projects")
    ? `GitHub推荐 · ${normalizedPercent(item.github_project_score || item.ai_score) || "?"}分`
    : creatorScore && itemSections(item).has("creator")
    ? `自媒体热度 · ${creatorScore}分`
    : `${labelText(item)} · ${score || "?"}分`;
  categoryEl.insertAdjacentElement("afterend", tagEl);

  const sourceEl = node.querySelector(".source");
  const sourceLabel = sourceSignal(item);
  setSourceBadge(sourceEl, sourceLabel, sourceSignalTone(sourceLabel), item.source ? `分区: ${item.source}` : "");
  if (context.source && context.source === item.source) {
    sourceEl.hidden = true;
  }

  const primaryLabel = labelText(item);
  itemTagLabels(item)
    .filter((label) => label !== primaryLabel)
    .slice(0, 3)
    .forEach((label) => {
      metaRow.insertBefore(itemTagChip(label), sourceEl);
    });

  node.querySelector(".time").textContent = timeLabelText(item);

  const titleEl = node.querySelector(".title");
  const zh = (item.title_zh || "").trim();
  const en = (item.title_en || "").trim();
  titleEl.textContent = zh || item.title || en;
  if (zh && en && zh !== en) {
    const original = document.createElement("details");
    original.className = "news-original";
    const sub = signalPart("p", "title-sub", en);
    sub.lang = "en";
    original.append(signalPart("summary", "", "英文原题"),sub);
    titleEl.insertAdjacentElement("afterend", original);
  }
  titleEl.href = RadarReader.link(item.url) || "#";
  const articleTheme = slowProfessorArticleThemeText(item);
  if (articleTheme) {
    const themeEl = document.createElement("p");
    themeEl.className = "article-theme";
    const label = document.createElement("span");
    label.className = "article-theme-label";
    label.textContent = "文章主题";
    const text = document.createElement("span");
    text.textContent = articleTheme;
    themeEl.append(label, text);
    titleEl.insertAdjacentElement("afterend", themeEl);
  }
  const summaryEl = node.querySelector(".news-summary");
  if (summaryEl) {
    summaryEl.textContent = feedSummaryText(item);
    summaryEl.hidden = !summaryEl.textContent;
  }
  return node;
}

const SOURCE_ITEM_INITIAL_LIMIT = 3;
const SITE_GROUP_INITIAL_LIMIT = 4;
const SITE_GROUP_LOAD_STEP = 4;
const SITE_SOURCE_GROUP_INITIAL_LIMIT = 4;
const SITE_SOURCE_GROUP_LOAD_STEP = 4;
const SOURCE_GROUP_INITIAL_LIMIT = 8;
const SOURCE_GROUP_LOAD_STEP = 8;
const BOLE_HOT_LIMIT = 10;
const BOLE_TIMELINE_LIMIT = 20;

function buildSourceGroupNode(source, items, rawCount = items.length) {
  const section = document.createElement("section");
  section.className = "source-group";
  const header = document.createElement("header");
  header.className = "source-group-head";
  const title = document.createElement("h3");
  title.textContent = RadarReader.source(source);
  const count = document.createElement("span");
  count.className = "group-summary";
  count.textContent = subgroupSummary(items, rawCount);
  const listEl = document.createElement("div");
  listEl.className = "source-group-list";
  header.append(title, count);
  section.append(header, listEl);

  let expanded = false;
  if (items.length > SOURCE_ITEM_INITIAL_LIMIT) {
    const moreBtn = document.createElement("button");
    moreBtn.type = "button";
    moreBtn.className = "group-more-btn";
    const renderItems = () => {
      listEl.innerHTML = "";
      const visibleItems = expanded ? items : items.slice(0, SOURCE_ITEM_INITIAL_LIMIT);
      visibleItems.forEach((item) => listEl.appendChild(renderItemNode(item, { source })));
      moreBtn.textContent = expanded
        ? `收起，仅看前 ${SOURCE_ITEM_INITIAL_LIMIT} 条`
        : `展开剩余 ${fmtNumber(items.length - SOURCE_ITEM_INITIAL_LIMIT)} 条`;
    };
    moreBtn.addEventListener("click", () => {
      expanded = !expanded;
      renderItems();
    });
    renderItems();
    section.append(moreBtn);
  } else {
    items.forEach((item) => listEl.appendChild(renderItemNode(item, { source })));
  }
  return section;
}

function displayDedupeKey(item) {
  const title = normalizedEventText(itemTitleText(item));
  // Short social-post titles such as "AI小狗" still identify the same visible
  // post within one creator subgroup; URL query strings often only carry a
  // rotating access token and must not defeat that deduplication.
  if (title) return `title:${title}`;
  try {
    const url = new URL(item.url || "");
    return `url:${url.origin}${url.pathname}`;
  } catch {
    return `url:${item.url || item.id || "untitled"}`;
  }
}

function dedupeSubgroupItems(items) {
  const seen = new Set();
  return sortItemsForList(items).filter((item) => {
    const key = displayDedupeKey(item);
    if (seen.has(key)) return false;
    seen.add(key);
    return true;
  });
}

function subgroupSortValue(items) {
  if (!items.length) return 0;
  if (state.listSort === "latest") return Math.max(...items.map(timelineMs));
  if (state.listSort === "ai") return Math.max(...items.map(scorePercent));
  if (state.listSort === "source") return items.length;
  const leading = [...items]
    .sort((a, b) => itemPriorityScore(b) - itemPriorityScore(a))
    .slice(0, 3);
  return Math.round(leading.reduce((sum, item) => sum + itemPriorityScore(item), 0) / leading.length);
}

function subgroupSummary(items, rawCount = items.length) {
  const count = `${fmtNumber(items.length)} 条`;
  const merged = rawCount - items.length;
  let ranking = "";
  if (state.listSort === "priority") ranking = `综合 ${subgroupSortValue(items)}`;
  if (state.listSort === "latest") ranking = `最新 ${timeLabelText(items[0])}`;
  if (state.listSort === "ai") ranking = `最高 AI ${subgroupSortValue(items)}分`;
  const mergedLabel = merged > 0 ? `合并 ${fmtNumber(merged)} 条重复` : "";
  return [count, ranking, mergedLabel].filter(Boolean).join(" · ");
}

function sourceGroupEntries(items) {
  const groupMap = new Map();
  items.forEach((item) => {
    const key = itemSourceDisplayName(item) || "未分区";
    if (!groupMap.has(key)) {
      groupMap.set(key, []);
    }
    groupMap.get(key).push(item);
  });

  return Array.from(groupMap.entries())
    .map(([source, rawItems]) => ({
      source,
      rawCount: rawItems.length,
      items: dedupeSubgroupItems(rawItems),
    }))
    .filter((group) => group.items.length)
    .sort((a, b) => {
      const byGrantOrder = grantSourceGroupRank(a.items) - grantSourceGroupRank(b.items);
      if (byGrantOrder !== 0) return byGrantOrder;
      const byScore = subgroupSortValue(b.items) - subgroupSortValue(a.items);
      if (byScore !== 0) return byScore;
      const byCount = b.items.length - a.items.length;
      if (byCount !== 0) return byCount;
      return a.source.localeCompare(b.source, "zh-CN");
    });
}

// Mobile-safe async rendering: avoid blocking the main thread on large lists.
// We chunk site-groups and yield between each chunk so the browser can paint
// and respond to touch events while the list is being built.
let _renderListToken = 0;

function buildSiteGroupNode(site) {
  const siteSection = document.createElement("section");
  siteSection.className = "site-group";
  const header = document.createElement("header");
  header.className = "site-group-head";
  const title = document.createElement("h3");
  title.textContent = RadarReader.source(site.siteName);
  const count = document.createElement("span");
  count.className = "group-summary";
  count.textContent = subgroupSummary(site.items, site.rawCount);
  const siteListEl = document.createElement("div");
  siteListEl.className = "site-group-list";
  header.append(title, count);
  siteSection.append(header, siteListEl);

  const sourceGroups = site.sourceGroups;
  let expanded = false;
  let moreBtn = null;
  const renderSourceGroups = () => {
    siteListEl.innerHTML = "";
    if (moreBtn) moreBtn.remove();
    const visibleGroups = expanded
      ? sourceGroups
      : sourceGroups.slice(0, SITE_SOURCE_GROUP_INITIAL_LIMIT);
    const frag = document.createDocumentFragment();
    visibleGroups.forEach((group) => {
      const block = buildSourceGroupNode(group.source, group.items, group.rawCount);
      if (sourceGroups.length === 1 && RadarReader.source(group.source) === title.textContent) block.firstElementChild.hidden = true;
      frag.appendChild(block);
    });
    siteListEl.appendChild(frag);
    if (sourceGroups.length > SITE_SOURCE_GROUP_INITIAL_LIMIT) {
      const hiddenCount = sourceGroups.length - SITE_SOURCE_GROUP_INITIAL_LIMIT;
      moreBtn = addLoadMoreButton(
        siteSection,
        expanded
          ? `收起，仅看前 ${SITE_SOURCE_GROUP_INITIAL_LIMIT} 个分区`
          : `展开其余 ${fmtNumber(hiddenCount)} 个分区`,
        () => {
          expanded = !expanded;
          renderSourceGroups();
        },
      );
    }
  };
  renderSourceGroups();
  return siteSection;
}

function renderLoadingNotice(label, count) {
  const loading = document.createElement("div");
  loading.className = "list-loading";
  loading.textContent = `正在整理 ${label} · ${fmtNumber(count)} 条`;
  newsListEl.appendChild(loading);
}

function currentFilterLabel(filtered) {
  if (state.authorFilter) return `${listTitleText()} · X 博主 ${state.authorFilter}`;
  if (state.siteFilter) {
    const item = filtered[0];
    const stat = currentSiteStats().find((s) => s.site_id === state.siteFilter);
    return `${listTitleText()} · ${item?.site_name || stat?.site_name || state.siteFilter}`;
  }
  return listTitleText();
}

function groupedSites(items) {
  const siteMap = new Map();
  items.forEach((item) => {
    if (!siteMap.has(item.site_id)) {
      siteMap.set(item.site_id, { siteName: itemSourceDisplayName(item) || item.site_name || item.site_id, rawItems: [] });
    }
    siteMap.get(item.site_id).rawItems.push(item);
  });

  return Array.from(siteMap.entries())
    .map(([siteId, site]) => {
      const sourceGroups = sourceGroupEntries(site.rawItems);
      return [siteId, {
        siteName: sourceGroups.length > 1 && deskFor(state.activeSection)?.id === "news"
          ? RadarReader.source({official_ai: "Official AI Updates", curated_media: "Curated Media", opmlrss:"opmlrss"}[siteId] || site.rawItems[0]?.site_name || site.siteName)
          : site.siteName,
        rawCount: site.rawItems.length,
        sourceGroups,
        items: sourceGroups.flatMap((group) => group.items),
      }];
    })
    .filter(([, site]) => site.items.length)
    .sort((a, b) => {
      const byGrantOrder = (GRANT_SOURCE_GROUP_ORDER[a[0]] ?? Number.POSITIVE_INFINITY)
        - (GRANT_SOURCE_GROUP_ORDER[b[0]] ?? Number.POSITIVE_INFINITY);
      if (byGrantOrder !== 0) return byGrantOrder;
      const byScore = subgroupSortValue(b[1].items) - subgroupSortValue(a[1].items);
      if (byScore !== 0) return byScore;
      const byCount = b[1].items.length - a[1].items.length;
      if (byCount !== 0) return byCount;
      return a[1].siteName.localeCompare(b[1].siteName, "zh-CN");
    });
}

function addLoadMoreButton(parent, label, onClick) {
  const moreBtn = document.createElement("button");
  moreBtn.type = "button";
  moreBtn.className = "list-more-btn";
  moreBtn.textContent = label;
  moreBtn.addEventListener("click", onClick);
  parent.appendChild(moreBtn);
  return moreBtn;
}

function renderSiteGroups(items) {
  const groups = groupedSites(items);
  const visibleGroups = state.siteGroupsExpanded
    ? groups
    : groups.slice(0, SITE_GROUP_INITIAL_LIMIT);
  visibleGroups.forEach(([, site]) => {
    newsListEl.appendChild(buildSiteGroupNode(site));
  });

  if (groups.length > SITE_GROUP_INITIAL_LIMIT) {
    const hiddenCount = groups.length - SITE_GROUP_INITIAL_LIMIT;
    addLoadMoreButton(
      newsListEl,
      state.siteGroupsExpanded
        ? `收起，仅看前 ${SITE_GROUP_INITIAL_LIMIT} 个来源`
        : `展开其余 ${fmtNumber(hiddenCount)} 个来源`,
      () => {
        state.siteGroupsExpanded = !state.siteGroupsExpanded;
        renderList();
      },
    );
  }
  document.dispatchEvent(new CustomEvent("aiRadar:listRendered"));
}

function renderModelScoreEmbed() {
  const sourceUrl = state.modelScoreData?.source_url || MODEL_SCORE_LEADERBOARD_URL;
  const allMetrics = Array.isArray(state.modelScoreData?.research_metrics) ? state.modelScoreData.research_metrics : [];
  const query = state.query.trim().toLowerCase();
  const metrics = allMetrics.filter((metric) => !query || [
    metric.label, metric.title, metric.why, metric.intro,
    ...(metric.items || []).map((item) => item.model),
  ].join(" ").toLowerCase().includes(query));
  resultCountEl.textContent = `${fmtNumber(metrics.length)} 个科研指标`;
  renderSectionSummary(state.modelScoreItems || []);
  newsListEl.innerHTML = "";
  if (!metrics.length) {
    const empty = document.createElement("div");
    empty.className = "empty";
    empty.textContent = allMetrics.length ? "没有匹配的模型或指标，请尝试其他关键词。" : "模型评分数据暂时无法加载，请稍后刷新。";
    newsListEl.appendChild(empty);
    document.dispatchEvent(new CustomEvent("aiRadar:listRendered"));
    return;
  }

  const panel = document.createElement("section");
  panel.className = "model-score-research";

  const head = document.createElement("div");
  head.className = "model-score-research-head";
  const titleWrap = document.createElement("div");
  const title = document.createElement("h3");
  title.textContent = "科研与工作流程中的六类模型能力";
  const timeMeta = document.createElement("p");
  timeMeta.className = "model-score-time";
  timeMeta.textContent = "每项只比较同一测试分组，最多展示 5 个模型。不同任务的分数不能直接比较。";
  titleWrap.append(title, timeMeta);

  const link = document.createElement("a");
  link.className = "model-score-open";
  link.href = RadarReader.link(sourceUrl) || "#";
  link.target = "_blank";
  link.rel = "noopener noreferrer";
  link.textContent = "查看原榜 ↗";
  head.append(titleWrap, link);

  const imagePanel = document.createElement("figure");
  imagePanel.className = "model-score-context";
  const image = document.createElement("img");
  image.src = state.modelScoreData?.research_image || MODEL_SCORE_RESEARCH_IMAGE;
  image.alt = "研究生14大学科科研的第一性原理";
  image.loading = "lazy";
  const caption = document.createElement("figcaption");
  caption.textContent = "选模型时，先明确要做的科研任务。下方分数反映特定测试中的表现，不能直接证明模型能判断科研创新性或独立完成研究。";
  image.width = 2005;
  image.height = 1125;
  const zoom = document.createElement("a");
  zoom.href = image.src;
  zoom.rel = "noopener noreferrer";
  zoom.target = "_blank";
  zoom.append(image, signalPart("span","","查看完整原图 ↗"));
  imagePanel.append(zoom, caption);

  const metricIntro = document.createElement("div");
  metricIntro.className = "model-score-intro";
  metrics
    .map((metric) => [
      metric.intro_label || metric.label || metric.title || "指标",
      metric.intro || metric.why || "",
    ])
    .forEach(([label, text]) => {
      const item = document.createElement("div");
      const strong = document.createElement("strong");
      strong.textContent = label;
      const p = document.createElement("p");
      p.textContent = text;
      item.append(strong, p);
      metricIntro.appendChild(item);
    });

  const chartGrid = document.createElement("div");
  chartGrid.className = "model-score-chart-grid";
  metrics.forEach((metric) => chartGrid.appendChild(renderModelScoreChart(metric)));

  const help = document.createElement("details");
  help.className = "metric-help";
  help.append(signalPart("summary", "", "这些指标分别适合判断什么？"), metricIntro);
  panel.append(head);
  if (!query) panel.append(imagePanel);
  panel.append(chartGrid, help);
  newsListEl.appendChild(panel);
  document.dispatchEvent(new CustomEvent("aiRadar:listRendered"));
}

function renderModelScoreChart(metric) {
  const card = document.createElement("article");
  card.className = `model-score-chart metric-${metric.id || "benchmark"}`;

  const head = document.createElement("div");
  head.className = "model-score-chart-head";
  const label = document.createElement("span");
  label.textContent = metric.label || "Benchmark";
  const title = document.createElement("h4");
  title.textContent = metric.title || metric.label || "模型评分";
  const why = document.createElement("p");
  why.textContent = metric.why || "";
  head.append(label, title, why);
  const freshness = document.createElement("p");
  const historical = metric.refresh_status?.ok === false;
  const timestamp = metric.generated_at || state.modelScoreData?.generated_at;
  const date = timestamp ? new Intl.DateTimeFormat("sv-SE", {timeZone:"Asia/Shanghai"}).format(new Date(timestamp)) : "日期待核";
  const waiting = state.modelScoreData?.refresh_status?.ok === false || Date.now()-Date.parse(timestamp)>36*3600000;
  freshness.className = historical || waiting ? "score-date retained" : "score-date";
  freshness.textContent = historical ? "历史数据 · "+date+"（北京） · "+(metric.refresh_status.error || "原榜暂无同版成绩")
    : (waiting ? "上次采集 " : "采集于 ")+date+" · "+(metric.available_models || metric.items?.length || 0)+" 个模型有评分";
  head.appendChild(freshness);

  const rows = document.createElement("div");
  rows.className = "model-score-bars";
  const items = Array.isArray(metric.items) ? metric.items : [];
  const maxScore = Math.max(...items.map((item) => Number(item.score) || 0), 100);
  items.forEach((item, index) => {
    const row = document.createElement("div");
    row.className = "model-score-bar-row";
    const top = document.createElement("div");
    top.className = "model-score-bar-top";
    const model = document.createElement("span");
    const rank = items.findIndex(other=>other.score===item.score)+1;
    model.textContent = rank+". "+item.model;
    const score = document.createElement("strong");
    score.textContent = `${item.score}%`;
    top.append(model, score);
    const track = document.createElement("div");
    track.className = "model-score-bar-track";
    const fill = document.createElement("span");
    fill.style.width = `${Math.max(4, Math.min(100, ((Number(item.score) || 0) / maxScore) * 100))}%`;
    track.appendChild(fill);
    row.append(top, track);
    rows.appendChild(row);
  });

  card.append(head, rows);
  if (!historical && metric.source_url?.startsWith("https://llmleaderboard.com/benchmarks/")) {
    const anchor = signalPart("a","metric-source","测试来源与版本 ↗");
    anchor.href = RadarReader.link(metric.source_url) || "#";
    anchor.target = "_blank";
    anchor.rel = "noopener noreferrer";
    card.append(anchor);
  }
  return card;
}

function grantBookGroupMeta(groupId) {
  return (state.grantBookData?.groups || []).find((group) => group.id === groupId) || {
    id: groupId,
    title: groupId || "未分组",
    description: "",
  };
}

function grantBookGateTone(decision) {
  if (decision === "继续深读") return "continue";
  if (decision === "暂不深读") return "pause";
  return "partial";
}

function appendGrantBookFact(parent, label, value) {
  if (!value || (Array.isArray(value) && !value.length)) return;
  const row = document.createElement("div");
  row.className = "grant-book-fact";
  const labelEl = document.createElement("span");
  labelEl.textContent = label;
  let valueEl;
  if (Array.isArray(value)) {
    valueEl = document.createElement("ul");
    valueEl.className = "grant-book-list";
    value.filter(Boolean).forEach((entry) => {
      const item = document.createElement("li");
      item.textContent = entry;
      valueEl.appendChild(item);
    });
  } else {
    valueEl = document.createElement("p");
    valueEl.textContent = value;
  }
  row.append(labelEl, valueEl);
  parent.appendChild(row);
}

function renderGrantBookCard(item) {
  const card = document.createElement("article");
  card.className = `grant-book-card gate-${grantBookGateTone(item.gate_decision)}`;

  const head = document.createElement("div");
  head.className = "grant-book-card-head";
  const tag = document.createElement("span");
  tag.className = "grant-book-gate";
  tag.textContent = item.gate_decision || "先读局部";
  const meta = document.createElement("span");
  meta.className = "grant-book-meta";
  meta.textContent = [item.authors, item.publisher, item.published_date, item.isbn ? `ISBN ${item.isbn}` : ""].filter(Boolean).join(" · ");
  head.append(tag, meta);

  const title = document.createElement("h3");
  title.textContent = item.title || "未命名书目";

  const conclusion = document.createElement("p");
  conclusion.className = "grant-book-conclusion";
  conclusion.textContent = (item.one_sentence_conclusion || "").replace(/^建议(?:先读局部|继续深读|暂不深读)[：:]\s*/, "");

  const stageOne = document.createElement("div");
  stageOne.className = "grant-book-stage";
  const stageOneTitle = document.createElement("strong");
  stageOneTitle.textContent = "第一阶段：简介门槛";
  stageOne.appendChild(stageOneTitle);
  appendGrantBookFact(stageOne, "1. 这本书解决什么真实问题？", item.real_problem);
  appendGrantBookFact(stageOne, "2. 为什么可能吸引我？", item.why_for_university_teachers);
  appendGrantBookFact(stageOne, "3. 适合谁，不适合谁？", [
    item.fit ? `适合：${item.fit}` : "",
    item.not_fit ? `不适合：${item.not_fit}` : "",
  ].filter(Boolean));
  appendGrantBookFact(stageOne, "4. 是否建议继续读？", item.one_sentence_conclusion || item.gate_decision);
  appendGrantBookFact(stageOne, "5. 如果继续，先读哪些章节？", item.first_reading_route);

  const details = document.createElement("details");
  details.className = "grant-book-details";
  const summary = document.createElement("summary");
  summary.textContent = "查看证据边界与来源核查";
  details.appendChild(summary);

  const detailGrid = document.createElement("div");
  detailGrid.className = "grant-book-detail-grid";
  appendGrantBookFact(detailGrid, "证据边界", item.evidence_boundary);
  appendGrantBookFact(detailGrid, "核心张力", item.core_tension);
  const sourceCheck = item.source_check || {};
  appendGrantBookFact(detailGrid, "来源核查", [
    sourceCheck.source_type,
    Array.isArray(sourceCheck.evidence_available) ? sourceCheck.evidence_available.join("、") : "",
    sourceCheck.version_status,
  ].filter(Boolean).join(" · "));
  details.appendChild(detailGrid);

  const stageTwo = document.createElement("div");
  stageTwo.className = "grant-book-stage grant-book-stage-two";
  if (item.deep_read_available && item.deep_read_framework) {
    const stageTwoTitle = document.createElement("strong");
    stageTwoTitle.textContent = "第二阶段：深读框架";
    stageTwo.appendChild(stageTwoTitle);
    [
      ["1. 用大白话讲全书核心逻辑。", item.deep_read_framework.plain_logic],
      ["2. 给出一句话核心论点。", item.deep_read_framework.core_claim],
      ["3. 梳理全书逻辑链。", item.deep_read_framework.logic_chain],
      ["4. 解释章节之间为什么这样排列。", item.deep_read_framework.chapter_function_map],
      ["5. 提炼 3-5 个关键机制。", item.deep_read_framework.key_mechanisms],
      ["6A. 原书证据", item.deep_read_framework.original_evidence],
      ["6B. 作者方法转译", item.deep_read_framework.method_translation],
      ["6C. 推断建议", item.deep_read_framework.inference_advice],
      ["7. 下一轮读书问题清单。", item.deep_read_framework.reading_questions],
    ].forEach(([label, value]) => appendGrantBookFact(stageTwo, label, value));
  } else {
    const stageTwoTitle = document.createElement("strong");
    stageTwoTitle.textContent = "第二阶段：深读框架";
    const note = document.createElement("p");
    note.className = "grant-book-stage-note";
    note.textContent = "当前只做第一阶段简介门槛，暂未进入深读框架。";
    stageTwo.append(stageTwoTitle, note);
  }

  let access = null;
  const accessLinks = Array.isArray(item.access_links) ? item.access_links.filter((link) => link?.url) : [];
  if (item.access_note || accessLinks.length) {
    access = document.createElement("div");
    access.className = "grant-book-access";
    const accessTitle = document.createElement("strong");
    accessTitle.textContent = "合法获取";
    access.appendChild(accessTitle);
    if (item.access_note) {
      const accessNote = document.createElement("p");
      accessNote.textContent = item.access_note;
      access.appendChild(accessNote);
    }
    if (accessLinks.length) {
      const accessList = document.createElement("div");
      accessList.className = "grant-book-access-links";
      accessLinks.forEach((accessLink) => {
        const link = document.createElement("a");
        link.href = RadarReader.link(accessLink.url) || "#";
        link.target = "_blank";
        link.rel = "noopener noreferrer";
        link.textContent = accessLink.label || "获取入口";
        accessList.appendChild(link);
      });
      access.appendChild(accessList);
    }
  }

  const actions = document.createElement("div");
  actions.className = "grant-book-actions";
  if (item.source_url) {
    const link = document.createElement("a");
    link.href = RadarReader.link(item.source_url) || "#";
    link.target = "_blank";
    link.rel = "noopener noreferrer";
    link.textContent = "查看来源";
    actions.appendChild(link);
  }
  const status = document.createElement("span");
  status.textContent = `${item.source_check?.version_status || "证据待核"} · ${item.deep_read_available ? "已有深读框架" : "Stage 1 简介门槛"}`;
  actions.appendChild(status);

  const notes = document.createElement("details");
  notes.className = "shelf-fold";
  notes.append(signalPart("summary","",item.deep_read_available ? "展开阅读建议与深读笔记" : "展开阅读建议"),stageOne);
  if (item.deep_read_available) notes.append(stageTwo);
  notes.append(details);
  card.append(head, title, conclusion, notes);
  if (access) notes.appendChild(access);
  notes.appendChild(actions);
  return card;
}

function renderGrantBookList() {
  ++_renderListToken;
  renderListSortTools();
  renderSectionSummary();
  newsListEl.replaceChildren();
  if (!window.TeacherShelf) {
    resultCountEl.textContent = "";
    for (const item of state.grantBookItems) newsListEl.append(renderGrantBookCard(item));
    return;
  }
  TeacherShelf.draw(newsListEl,resultCountEl,state.shelfData,state.grantBookData,state.shelfView,
    state.shelfTopic,state.query,renderGrantBookCard,(view,topic,focus)=>{
      state.shelfView=view;
      state.shelfTopic=topic;
      readerLocation("grant_books",TeacherShelf.facet(view,topic),"");
      syncStudyRoute();
      renderGrantBookList();
      newsListEl.querySelector(focus)?.focus({preventScroll:true});
    });
}

function renderCraftList() {
  ++_renderListToken;
  renderListSortTools();
  renderSectionSummary();
  if (!window.RadarCraft) {
    newsListEl.replaceChildren(signalPart("p","empty","科研基本功组件未加载，请刷新页面。"));
    resultCountEl.textContent = "";
    return;
  }
  RadarCraft.draw(newsListEl,resultCountEl,state.craftData,state.shelfData,state.craftFacet,state.query,(key,part)=>{
    state.craftFacet=key;
    readerLocation("craft",key,"");
    syncStudyRoute();
    renderCraftList();
    RadarCraft.focus(newsListEl,part);
  });
}

function renderList() {
  const wrap = newsListEl.parentElement;
  wrap?.classList.remove("bb-only");
  if (state.activeSection === "projects") {
    ++_renderListToken;
    const target = document.getElementById("projectHub");
    if (!globalThis.RadarFunding) {
      target.textContent = "项目目录暂时无法加载，请刷新后重试。选题与政策仍可阅读。";
      return;
    }
    RadarFunding.draw(target, state.grantPolicyData, {
      route: state.projectPath,
      query:projectQuery,
      onQuery(q,count){
        state.query=searchInputEl.value=q;
        relatedSearch?.remember(location.hash,q);
        relatedSearch?.run("projects",q,relatedJump||count>5);
      },
      navigate(path) {
        state.projectPath = path;
        const hash = "#projects" + (path ? "/" + path : "");
        if (location.hash !== hash) history.pushState(null, "", hash);
        syncStudyRoute();
      }
    });
    projectQuery=undefined;
    return;
  }
  if (state.waytoagiData) renderWaytoagi(state.waytoagiData);
  if (state.activeSection === "craft") { renderCraftList(); return; }
  if (state.activeSection === "research_ai") { ++_renderListToken; renderResearchAiList(); return; }
  const token = ++_renderListToken; // Invalidate pending news renders even for special sections.
  if (state.activeSection === "grant_books") {
    renderGrantBookList();
    return;
  }
  if (state.activeSection === "model_scores") {
    renderListSortTools();
    renderModelScoreEmbed();
    return;
  }
  const filtered = getFilteredItems();
  const issues = globalThis.RadarWeekly ? filteredIssues() : [];
  renderListSortTools();
  resultCountEl.textContent = fmtNumber(filtered.length) + " 条";
  if (issues.length) {
    if (filtered.length) resultCountEl.append(" · ", RadarWeekly.jump(issues.length));
    else resultCountEl.textContent = issues.length + " 期";
  }
  renderSectionSummary(filtered);

  newsListEl.innerHTML = "";
  if (!filtered.length && issues.length) {
    wrap?.classList.add("bb-only");
    newsListEl.append(RadarWeekly.panel(issues, state.periodicals));
    return;
  }
  if (!filtered.length) {
    const empty = document.createElement("div");
    empty.className = "empty";
    const specialSection = ["grant_policy", "slow_professor", "github_projects"].includes(state.activeSection);
    empty.textContent = state.newsLoadError && !specialSection
      ? "新闻数据暂时无法加载，请稍后刷新；其他专题仍可浏览。"
      : state.activeSection === "creator" && !state.creatorItemsAll.length
      ? "近一周暂无自媒体内容。可在源状态中查看来源接入情况。"
      : "当前筛选条件下没有结果。";
    newsListEl.appendChild(empty);
    return;
  }

  renderLoadingNotice(currentFilterLabel(filtered), filtered.length);
  requestAnimationFrame(() => {
    if (token !== _renderListToken) return;   // stale render, abort
    const sorted = sortItemsForList(filtered);
    newsListEl.innerHTML = "";
    if (state.activeSection === "slow_professor") {
      renderSiteGroups(sorted.filter(item => !pendingArticle(item)));
      appendPendingArticles(sorted.filter(pendingArticle));
    } else {
      renderSiteGroups(sorted);
      if (issues.length) newsListEl.append(RadarWeekly.panel(issues, state.periodicals));
    }
  });
}

function rerenderCurrentView() {
  if (!prepareSection()){relatedSearch?.stop();return}
  const advanced = document.querySelector(".advanced-panel");
  if (advanced) advanced.hidden = ["research_ai","grant_books","model_scores","craft","projects"].includes(state.activeSection);
  state.boleExpanded = false;
  state.siteGroupsExpanded = false;
  renderSectionTabs();
  renderModeSwitch();
  renderSiteFilters();
  renderBolePicks();
  renderGrantPolicy();
  renderList();
  const projects=state.activeSection==="projects";
  if(!projects)relatedSearch?.run(state.activeSection,state.query,relatedJump);
  if(relatedJump){
    const target=projects?document.getElementById("projectHub"):searchInputEl;
    target.scrollIntoView({block:"start"});
    (projects?target.shadowRoot?.getElementById("q"):target)?.focus({preventScroll:true});
    relatedJump=false;
  }
}

function waytoagiViews(waytoagi) {
  const updates7d = Array.isArray(waytoagi?.updates_7d) ? waytoagi.updates_7d : [];
  const latestDate = waytoagi?.latest_date || (updates7d.length ? updates7d[0].date : null);
  const updatesToday = Array.isArray(waytoagi?.updates_today) && waytoagi.updates_today.length
    ? waytoagi.updates_today
    : (latestDate ? updates7d.filter((u) => u.date === latestDate) : []);
  return { updates7d, updatesToday, latestDate };
}

function renderWaytoagi(waytoagi) {
  if (waytoagiWrapEl) {
    waytoagiWrapEl.hidden = state.newsChannel !== "community" || state.activeSection !== "hot" || Boolean(state.query.trim() || state.siteFilter || state.sourceTypeFilter || state.signalLevelFilter);
  }
  if (waytoagiWrapEl?.hidden) return;
  const { updates7d, updatesToday, latestDate } = waytoagiViews(waytoagi);
  if (waytoagiTodayBtnEl) waytoagiTodayBtnEl.classList.toggle("active", state.waytoagiMode === "today");
  if (waytoagi7dBtnEl) waytoagi7dBtnEl.classList.toggle("active", state.waytoagiMode === "7d");
  waytoagiUpdatedAtEl.textContent = `更新时间：${fmtTime(waytoagi.generated_at)}`;

  waytoagiMetaEl.innerHTML = "";
  const rootLink = document.createElement("a");
  rootLink.href = RadarReader.link(waytoagi.root_url) || "#";
  rootLink.target = "_blank";
  rootLink.rel = "noopener noreferrer";
  rootLink.textContent = "主页面";
  const historyLink = document.createElement("a");
  historyLink.href = RadarReader.link(waytoagi.history_url) || "#";
  historyLink.target = "_blank";
  historyLink.rel = "noopener noreferrer";
  historyLink.textContent = "历史更新页";
  const todayCount = document.createElement("span");
  todayCount.textContent = `最近更新日(${latestDate || "--"})：${fmtNumber(waytoagi.count_today || updatesToday.length)} 条`;
  const weekCount = document.createElement("span");
  weekCount.textContent = `近 7 日：${fmtNumber(waytoagi.count_7d || updates7d.length)} 条`;
  [rootLink, "·", historyLink, "·", todayCount, "·", weekCount].forEach((part) => {
    if (typeof part === "string") {
      const sep = document.createElement("span");
      sep.textContent = part;
      waytoagiMetaEl.appendChild(sep);
    } else {
      waytoagiMetaEl.appendChild(part);
    }
  });

  waytoagiListEl.innerHTML = "";
  if (waytoagi.has_error) {
    const div = document.createElement("div");
    div.className = "waytoagi-error";
    div.textContent = waytoagi.error || "WaytoAGI 数据加载失败";
    waytoagiListEl.appendChild(div);
    return;
  }

  const updates = state.waytoagiMode === "today" ? updatesToday : updates7d;
  if (!updates.length) {
    const div = document.createElement("div");
    div.className = "waytoagi-empty";
    div.textContent = state.waytoagiMode === "today"
      ? "最近更新日没有更新，可切换到近7日查看。"
      : (waytoagi.warning || "近 7 日没有更新");
    waytoagiListEl.appendChild(div);
    return;
  }

  updates.forEach((u) => {
    const row = document.createElement("a");
    row.className = "waytoagi-item";
    row.href = RadarReader.link(u.url) || "#";
    row.target = "_blank";
    row.rel = "noopener noreferrer";
    const dateEl = document.createElement("span");
    dateEl.className = "d";
    dateEl.textContent = fmtDate(u.date);
    const titleEl = document.createElement("span");
    titleEl.className = "t";
    titleEl.textContent = u.title;
    row.append(dateEl, titleEl);
    waytoagiListEl.appendChild(row);
  });
}

function renderGrantPolicy(data = state.grantPolicyData) {
  if (grantPolicyWrapEl) {
    grantPolicyWrapEl.hidden = state.activeSection !== "grant_policy";
  }
  if (state.activeSection !== "grant_policy" || !grantPolicyWrapEl) return;

  const payload = data || {};
  const items = globalThis.RadarFunding?.policyItems(payload) || payload.items || [];
  const sources = Array.isArray(payload.sources) ? payload.sources : [];
  const refs = Array.isArray(payload.reference_sources) ? payload.reference_sources : [];
  const okSources = sources.filter((source) => source.ok).length;

  if (grantPolicyUpdatedAtEl) {
    grantPolicyUpdatedAtEl.textContent = payload.generated_at ? `更新时间：${fmtTime(payload.generated_at)}` : "专题数据待生成";
  }

  if (grantPolicyMetaEl) {
    grantPolicyMetaEl.innerHTML = "";
    const parts = [
      `公开源 ${fmtNumber(okSources)}/${fmtNumber(sources.length)}`,
      `去重后 ${fmtNumber(uniqueGrantLinks(items).length)} 条`,
      `国际入口 ${fmtNumber(refs.length)} 个`,
    ];
    parts.forEach((text, index) => {
      if (index) {
        const sep = document.createElement("span");
        sep.textContent = "·";
        grantPolicyMetaEl.appendChild(sep);
      }
      const item = document.createElement("span");
      item.textContent = text;
      grantPolicyMetaEl.appendChild(item);
    });
  }

  if (grantPolicySourcesEl) {
    grantPolicySourcesEl.innerHTML = "";
    sources.forEach((source) => {
      const card = document.createElement("a");
      card.className = `grant-source-card ${source.ok ? "ok" : "warn"}`;
      card.href = RadarReader.link(source.url) || "#";
      card.target = "_blank";
      card.rel = "noopener noreferrer";
      const title = document.createElement("strong");
      title.textContent = sourceDisplayName(source);
      const meta = document.createElement("span");
      meta.textContent = source.ok
        ? `${fmtNumber(source.item_count || 0)} 条 · 已接入`
        : `候选源 · ${source.error ? "需复核" : "暂无条目"}`;
      card.append(title, meta);
      grantPolicySourcesEl.appendChild(card);
    });
  }

  if (grantPolicyReferenceEl) {
    grantPolicyReferenceEl.innerHTML = "";
    refs.forEach((ref) => {
      const link = document.createElement("a");
      link.className = "grant-ref-card";
      link.href = RadarReader.link(ref.url) || "#";
      link.target = "_blank";
      link.rel = "noopener noreferrer";
      const title = document.createElement("strong");
      title.textContent = sourceDisplayName(ref) || "国际对标";
      const desc = document.createElement("span");
      desc.textContent = ref.description || "国际项目检索入口";
      link.append(title, desc);
      grantPolicyReferenceEl.appendChild(link);
    });
  }
}

function renderMetric(label, value, tone = "", options = {}) {
  const interactive = typeof options.onClick === "function";
  const node = document.createElement(interactive ? "button" : "div");
  node.className = `health-metric ${interactive ? "health-metric-button" : ""} ${tone}`.trim();
  if (interactive) {
    node.type = "button";
    node.title = options.title || "查看详情";
    node.setAttribute("aria-expanded", String(Boolean(options.expanded)));
    node.addEventListener("click", options.onClick);
  }
  const labelEl = document.createElement("span");
  labelEl.className = "health-label";
  labelEl.textContent = label;
  const valueEl = document.createElement("strong");
  valueEl.textContent = value;
  node.append(labelEl, valueEl);
  return node;
}

function socialdataAuthors() {
  return Array.from(new Set(
    state.itemsAi
      .filter((item) => item.site_id === "socialdata_x")
      .map((item) => String(item.source || "").trim())
      .filter(Boolean),
  )).sort((a, b) => a.localeCompare(b, "en"));
}

function selectSocialdataAuthor(author) {
  state.authorFilter = author;
  state.siteFilter = "socialdata_x";
  state.activeSection = "hot";
  state.newsChannel = state.grantGroup = "";
  state.boleExpanded = false;
  state.siteGroupsExpanded = false;
  state.xAuthorsExpanded = false;
  renderSectionTabs();
  renderModeSwitch();
  renderSiteFilters();
  renderBolePicks();
  renderList();
  renderSourceHealth();
  document.querySelector(".list-wrap")?.scrollIntoView({ behavior: "smooth", block: "start" });
}

function renderSocialdataAuthorList(authors, itemCount) {
  const panel = document.createElement("section");
  panel.className = "health-author-list";
  const heading = document.createElement("div");
  heading.className = "health-author-list-title";
  heading.textContent = "本轮 X 扫到的博主";
  const meta = document.createElement("div");
  meta.className = "health-author-list-meta";
  meta.textContent = `${fmtNumber(authors.length)} 位博主 · ${fmtNumber(itemCount)} 条入池内容`;
  const list = document.createElement("div");
  list.className = "health-author-list-items";
  authors.forEach((author) => {
    const item = document.createElement("button");
    item.type = "button";
    item.textContent = author;
    item.title = `查看 ${author} 的 X 内容`;
    item.addEventListener("click", () => selectSocialdataAuthor(author));
    list.appendChild(item);
  });
  panel.append(heading, meta, list);
  return panel;
}

function renderIssueList(title, items) {
  const wrap = document.createElement("div");
  wrap.className = "health-issue";
  const titleEl = document.createElement("div");
  titleEl.className = "health-issue-title";
  titleEl.textContent = title;
  const list = document.createElement("ul");
  items.slice(0, 6).forEach((item) => {
    const li = document.createElement("li");
    li.textContent = typeof item === "string" ? item : JSON.stringify(item);
    list.appendChild(li);
  });
  if (items.length > 6) {
    const li = document.createElement("li");
    li.textContent = `另有 ${fmtNumber(items.length - 6)} 项`;
    list.appendChild(li);
  }
  wrap.append(titleEl, list);
  return wrap;
}

function renderSourceHealthSummaryNode(status, errorMessage = "") {
  const node = document.createElement("div");
  node.className = "source-health-summary";
  if (!status) {
    node.classList.add(errorMessage ? "bad" : "warn");
    node.append(signalPart("strong","",errorMessage ? "源状态异常" : "源状态未生成"),signalPart("span","",errorMessage || "等待来源状态"));
    return node;
  }
  const sites = Array.isArray(status.sites) ? status.sites : [];
  const okSites = Number(status.successful_sites || 0);
  const failed = failedSourceCount(status);
  const fetched = Number(status.fetched_raw_items || state.totalRaw || status.items_before_topic_filter || 0);
  node.classList.toggle("warn", failed > 0);
  node.innerHTML = `<strong>${fmtNumber(okSites)}/${fmtNumber(sites.length)} 源正常</strong><span>今日采集 ${fmtNumber(fetched)} 条 · 失败 ${fmtNumber(failed)}</span>`;
  return node;
}

function renderSourceStatusTable(status) {
  if (!sourceStatusTableEl) return;
  sourceStatusTableEl.innerHTML = "";
  if (!status || !Array.isArray(status.sites) || !status.sites.length) return;

  const rows = status.sites
    .filter(site => site.site_id !== "bestblogs") // Weekly editions have no daily relevance ratio.
    .map((site) => {
      const ai = aiSiteStat(site.site_id);
      const aiCount = Number(ai?.count || 0);
      const rawCount = Number(ai?.raw_count ?? site.item_count ?? 0);
      const scanned = Number(site.item_count || rawCount || 0);
      const ratioBase = rawCount || scanned;
      const ratio = ratioBase ? Math.round((aiCount / ratioBase) * 100) : 0;
      return { ...site, aiCount, rawCount: ratioBase, ratio };
    })
    .sort((a, b) => b.aiCount - a.aiCount || b.rawCount - a.rawCount || String(a.site_name).localeCompare(String(b.site_name), "zh-CN"))
    .slice(0, 12);

  const table = document.createElement("div");
  table.className = "source-table";
  const header = document.createElement("div");
  header.className = "source-table-row source-table-head";
  header.innerHTML = "<span>来源</span><span>AI / 原始</span><span>AI占比</span><span>状态</span>";
  table.appendChild(header);
  rows.forEach((site) => {
    const row = document.createElement("div");
    row.className = "source-table-row";
    const statusText = site.fallback ? "备用" : site.ok ? (site.item_count ? "正常" : "暂无内容") : "异常";
    row.append(signalPart("span","",site.site_name || site.site_id),
      signalPart("span","",fmtNumber(site.aiCount)+" / "+fmtNumber(site.rawCount)),
      signalPart("span","",fmtNumber(site.ratio)+"%"),
      signalPart("span",site.ok?"ok":"bad",statusText));
    table.appendChild(row);
  });
  sourceStatusTableEl.appendChild(table);
}

function renderSourceHealth(errorMessage = "") {
  if (!sourceHealthEl) return;
  sourceHealthEl.innerHTML = "";
  if (sourceHealthDetailsEl) sourceHealthDetailsEl.innerHTML = "";
  if (sourceStatusTableEl) sourceStatusTableEl.innerHTML = "";

  const status = state.sourceStatus;
  if (!status) {
    sourceHealthEl.appendChild(renderSourceHealthSummaryNode(null, errorMessage));
    renderSourceStatusPill(errorMessage);
    renderAdvancedSummary();
    setStats();
    return;
  }

  const sites = Array.isArray(status.sites) ? status.sites : [];
  const failedSites = Array.isArray(status.failed_sites) ? status.failed_sites : [];
  const zeroSites = Array.isArray(status.zero_item_sites) ? status.zero_item_sites : [];
  const rss = status.rss_opml || {};
  const agentmail = status.agentmail || {};
  const xApi = status.x_api || {};
  const socialdata = status.socialdata || {};
  const emptyAdvanced = Array.isArray(status.empty_advanced_sources) ? status.empty_advanced_sources : [];
  const failedFeeds = rssCount(rss.failed_feeds);
  const skippedFeeds = rssCount(rss.skipped_feeds);
  const replacedFeeds = rssCount(rss.replaced_feeds);
  // Paid sources run on a protected interval. A skipped refresh can still have
  // usable records from the last successful run in today's data pool, so don't
  // hide them behind a misleading "待窗口" status.
  const socialdataLiveCount = Number(socialdata.item_count || 0);
  const socialdataPoolCount = siteAiPoolCount("socialdata_x");
  const socialdataDisplayCount = socialdataLiveCount || socialdataPoolCount;
  const xApiLiveCount = Number(xApi.item_count || 0);
  const xApiPoolCount = siteAiPoolCount("xapi");
  const xApiDisplayCount = xApiLiveCount || xApiPoolCount;
  const xDisplayCount = socialdataDisplayCount + xApiDisplayCount;
  const xAuthors = socialdataAuthors();

  const xMetricValue = xDisplayCount
    ? `已入池 ${fmtNumber(xDisplayCount)}条`
    : socialdata.enabled
    ? (socialdataDisplayCount
      ? "成功"
      : (socialdata.skipped ? "待窗口" : "已连接，暂无匹配"))
    : (xApi.enabled
      ? (xApiDisplayCount
        ? "成功"
        : (xApi.skipped ? "待窗口" : "已连接，暂无匹配"))
      : "未启用");
  const xMetricTone = socialdata.error || xApi.error ? "bad" : (xDisplayCount ? "ok" : (emptyAdvanced.length ? "warn" : ""));

  const metricGrid = document.createElement("div");
  metricGrid.className = "health-grid";
  metricGrid.append(
    renderMetric("内置源", `${fmtNumber(status.successful_sites || 0)}/${fmtNumber(sites.length)}`, failedSites.length ? "warn" : "ok"),
    renderMetric("RSS", rss.enabled ? `${fmtNumber(rss.ok_feeds || 0)}/${fmtNumber(rss.effective_feed_total || 0)}` : "未启用"),
    renderMetric("X数据源", xMetricValue, xMetricTone, xAuthors.length ? {
      expanded: state.xAuthorsExpanded,
      title: "查看本轮扫描到的 X 博主",
      onClick: () => {
        state.xAuthorsExpanded = !state.xAuthorsExpanded;
        renderSourceHealth();
      },
    } : {}),
    renderMetric("AgentMail", agentmail.enabled ? `${fmtNumber(agentmail.item_count || 0)}封` : "未启用", agentmail.error ? "bad" : ""),
    renderMetric("失败源", fmtNumber(failedSites.length + failedFeeds), failedSites.length || failedFeeds ? "bad" : "ok"),
    renderMetric("替换/跳过", `${fmtNumber(replacedFeeds)}/${fmtNumber(skippedFeeds)}`)
  );
  sourceHealthEl.appendChild(renderSourceHealthSummaryNode(status, errorMessage));
  const detailTarget = sourceHealthDetailsEl || sourceHealthEl;
  detailTarget.appendChild(metricGrid);
  if (state.xAuthorsExpanded && xAuthors.length) {
    detailTarget.appendChild(renderSocialdataAuthorList(xAuthors, socialdataDisplayCount));
  }

  const issues = document.createElement("div");
  issues.className = "health-issues";
  if (zeroSites.length) issues.appendChild(renderIssueList("本次没有新内容", zeroSites.map(id => sites.find(s => s.site_id === id)?.site_name || id)));
  if (emptyAdvanced.length) {
    issues.appendChild(renderIssueList("高级源暂无匹配", emptyAdvanced.map((item) => `${item.site_name || item.site_id} · 已连接，暂无匹配结果`)));
  }
  if (failedFeeds || skippedFeeds) {
    issues.appendChild(signalPart("p","", "另有 " + failedFeeds + " 个订阅暂时无法读取，跳过 " + skippedFeeds + " 个。"));
  }
  for (const row of sites.filter(s => !s.ok || s.fallback)) {
    const prior = status.previous_headlines?.[row.site_id];
    const notes = [row.site_name, row.fallback === "crossref" ? "期刊目录不可用，已改用 Crossref 题录" :
      row.fallback === "rss_preview" ? "评分暂缺，下列公开订阅内容未参与排名" : row.error || "暂未获取"];
    if (!row.ok && row.last_success_at) notes.push("上次成功 " + fmtTime(row.last_success_at));
    const section = signalPart("div","source-recovery",notes.join(" · "));
    for (const x of row.unscored || prior?.items || []) {
      if (!RadarReader.link(x.url)) continue;
      const a = signalPart("a","",x.title);
      a.href = x.url;
      a.target = "_blank";
      a.rel = "noopener noreferrer";
      section.append(a);
    }
    issues.appendChild(section);
  }

  if (issues.childElementCount) {
    detailTarget.appendChild(issues);
  } else {
    const ok = document.createElement("div");
    ok.className = "health-ok";
    ok.textContent = "详细源状态正常";
    detailTarget.appendChild(ok);
  }
  renderSourceStatusTable(status);
  renderSourceStatusPill(errorMessage);
  renderAdvancedSummary();
  setStats();
}

async function loadNewsData() {
  const res = await fetch(`./data/latest-24h.json?t=${Date.now()}`);
  if (!res.ok) throw new Error(`加载 latest-24h.json 失败: ${res.status}`);
  const data = await res.json();
  const rows = data?.items_ai ?? data?.items;
  if (!Array.isArray(rows) || !rows.length || (data.total_items != null && data.total_items !== rows.length) ||
      !Number.isFinite(Date.parse(data.generated_at)) || !rows.every(x =>
        typeof x?.title === "string" && x.title.trim() && RadarReader.link(x.url))) {
    throw new Error("本次资讯不完整");
  }
  return data;
}

// Older caches still contain entire issues in the headline, story and raw lists.
function withoutIssues(rows) {
  return rows.filter(item => !(globalThis.RadarWeekly?.isIssue(item) ?? (item.site_id === "bestblogs")));
}

function setAllNews(payload, fallback = [], legacyCount = 0) {
  const raw = payload.items_all_raw || payload.items_all || fallback;
  const all = payload.items_all || fallback;
  state.itemsAllRaw = withoutIssues(raw);
  state.itemsAll = withoutIssues(all);
  state.totalRaw = payload.total_items_raw
    ? Math.max(0, payload.total_items_raw - (raw.length ? raw.length - state.itemsAllRaw.length : legacyCount))
    : state.itemsAllRaw.length;
  state.totalAllMode = payload.total_items_all_mode
    ? Math.max(0, payload.total_items_all_mode - (all.length ? all.length - state.itemsAll.length : legacyCount))
    : state.itemsAll.length;
}

async function loadAllModeData() {
  if (state.allDataLoaded) return;
  if (!state.allDataPromise) {
    state.allDataPromise = bounded(fetch(`./${state.allDataUrl}?t=${Date.now()}`))
      .then((res) => {
        if (!res.ok) throw new Error(`加载 latest-24h-all.json 失败: ${res.status}`);
        return res.json();
      })
      .then((payload) => {
        if (!Array.isArray(payload?.items_all) || !payload.items_all.length) throw new Error("全量资讯暂时不可用，请稍后重试。");
        setAllNews(payload, state.itemsAi);
        state.allDataLoaded = true;
      })
      .catch((err) => {
        state.allDataPromise = null;
        throw err;
      });
  }
  return state.allDataPromise;
}

async function loadWaytoagiData() {
  const res = await fetch(`./data/waytoagi-7d.json?t=${Date.now()}`);
  if (!res.ok) throw new Error(`加载 waytoagi-7d.json 失败: ${res.status}`);
  return res.json();
}

async function loadSourceStatusData() {
  const res = await fetch(`./data/source-status.json?t=${Date.now()}`);
  if (!res.ok) throw new Error(`加载 source-status.json 失败: ${res.status}`);
  const data = await res.json();
  if (!Array.isArray(data?.sites) || !data.sites.length || !data.sites.every(x =>
      typeof x?.site_id === "string" && typeof x.ok === "boolean") ||
      !Array.isArray(data.failed_sites) || (data.held_sections && !Array.isArray(data.held_sections))) {
    throw new Error("来源状态暂时不可用");
  }
  return data;
}

async function loadDailyBriefData() {
  const res = await fetch(`./data/daily-brief.json?t=${Date.now()}`);
  if (!res.ok) throw new Error(`加载 daily-brief.json 失败: ${res.status}`);
  const data = await res.json();
  if (Array.isArray(data.items)) data.items = withoutIssues(data.items);
  return data;
}

async function loadStoriesData() {
  const res = await fetch(`./${state.storiesDataUrl}?t=${Date.now()}`);
  if (!res.ok) throw new Error(`加载 stories-merged.json 失败: ${res.status}`);
  const data = await res.json();
  if (Array.isArray(data.stories)) data.stories = withoutIssues(data.stories);
  return data;
}

async function loadGrantPolicyData() {
  const res = await fetch(`./data/latest-grants-24h.json?t=${Date.now()}`);
  if (!res.ok) throw new Error(`加载 latest-grants-24h.json 失败: ${res.status}`);
  return res.json();
}

async function loadGrantBookData() {
  const res = await fetch(`./data/grant-books.json?t=${Date.now()}`);
  if (!res.ok) throw new Error(`加载 grant-books.json 失败: ${res.status}`);
  return res.json();
}

async function loadSlowProfessorData() {
  let res = await fetch(`./data/latest-slow-professor-7d.json?t=${Date.now()}`);
  if (!res.ok) {
    res = await fetch(`./data/latest-slow-professor-3d.json?t=${Date.now()}`);
  }
  if (!res.ok) throw new Error(`加载 latest-slow-professor-7d.json 失败: ${res.status}`);
  return res.json();
}

async function loadGithubProjectData() {
  const res = await fetch(`./data/github-projects.json?t=${Date.now()}`);
  if (!res.ok) throw new Error(`加载 github-projects.json 失败: ${res.status}`);
  return res.json();
}

function researchAiItems(data = state.researchAiData, now = new Date()) {
  return window.RadarPractice?.weekly(data, now) || [];
}

function readerLocation(id, key, first) {
  const hash = "#" + id + (key === first ? "" : "/" + key);
  if (location.hash !== hash) history.pushState(null, "", hash);
}

function renderResearchAiList() {
  const rp = window.RadarPractice;
  listTitleEl.textContent = listTitleText();
  if (listSortToolsEl) listSortToolsEl.hidden = true;
  renderSectionSummary();
  newsListEl.replaceChildren();
  if (!rp) {
    resultCountEl.textContent = "";
    newsListEl.append(signalPart("p","empty","专栏组件未加载，请刷新页面重试。"));
    return;
  }
  const id = state.practiceView, week = state.researchAiData, archive = state.practiceArchive;
  const series = rp.groups(week,archive,state.query);
  resultCountEl.textContent = series[id] ? series[id].length+" 篇" : "暂不可用";
  newsListEl.append(rp.navigation(series,id,key=>{
    state.practiceView = key;
    readerLocation("research_ai",key,"weekly");
    renderResearchAiList();
    newsListEl.querySelector("[data-practice][aria-pressed=true]").focus({preventScroll:true});
  }),signalPart("p","practice-caption",rp.intro(id,week,archive)));
  if (!series[id]?.length) newsListEl.append(signalPart("p","empty",rp.emptyMessage(series,id,state.query)));
  for (const x of series[id]||[]) newsListEl.append(rp.card(x,archive));
}

async function loadModelScoreData() {
  const res = await fetch(`./data/model-scores.json?t=${Date.now()}`);
  if (!res.ok) throw new Error(`加载 model-scores.json 失败: ${res.status}`);
  return res.json();
}

const sectionLoads = new Map();
const settledSections = new Set();
const failedSections = new Set();
const fetchTopic = name => globalThis.RadarPractice?.fetchData("./data/" + name + ".json");
const parts = {
  grants: [loadGrantPolicyData, data => {
    state.grantPolicyData = data;
    state.grantPolicyItems = globalThis.RadarFunding?.policyItems(data) || data.items || [];
    state.grantPolicySources = data.sources || [];
    state.grantPolicyReferenceSources = data.reference_sources || [];
  }],
  notes: [() => fetchTopic("grant-reading-notes"), data => {
    state.grantNotes = new Map(data.items.filter(n => n?.url && n.summary).map(n => [n.url, n]));
  }],
  practice: [() => fetchTopic("research-ai-weekly"), data => { state.researchAiData = data; }],
  archive: [() => fetchTopic("research-ai-practice"), data => { state.practiceArchive = data; }],
  craft: [() => fetchTopic("research-craft"), data => { state.craftData = data; }],
  shelf: [() => globalThis.TeacherShelf?.load("./data/book-ratings.json"), data => { state.shelfData = data; }],
  books: [loadGrantBookData, data => {
    state.grantBookData = data;
    state.grantBookItems = data.items || [];
  }],
  essays: [loadSlowProfessorData, data => {
    state.slowProfessorData = data;
    state.slowProfessorItems = data.items || [];
    state.slowProfessorConfirmedEntries = data.confirmed_entries || [];
    state.slowProfessorSources = data.sources || [];
  }],
  github: [loadGithubProjectData, data => {
    state.githubProjectData = data;
    state.githubProjectItems = data.items || [];
    state.githubProjectSources = data.sources || [];
  }],
  scores: [loadModelScoreData, data => {
    state.modelScoreData = data;
    state.modelScoreItems = data.items || [];
  }],
  stories: [loadStoriesData, data => { state.storiesMerged = data; }],
  community: [loadWaytoagiData, data => { state.waytoagiData = data; }],
  weekly: [() => globalThis.RadarWeekly?.load("./data/bestblogs-weekly.json"), data => {
    state.periodicalSource = data;
    state.periodicals = RadarWeekly.collection(data, state.itemsAi || []);
  }],
};
function sectionParts(id = state.activeSection) {
  if (deskFor(id)?.id === "news") return ["stories", "weekly", ...(state.newsChannel === "community" ? ["community"] : [])];
  return ({
    projects: ["grants"], grant_policy: ["grants","notes"], craft: ["craft","shelf"],
    research_ai: ["practice","archive"], model_scores: ["scores"],
    github_projects: ["github"], slow_professor: ["essays"], grant_books: ["shelf","books"]
  })[id] || [];
}

// A delayed optional feed should not hold every other reading tab open indefinitely.
function bounded(task, ms = 18000) {
  let timer;
  const deadline = new Promise((_, reject) => {
    timer = setTimeout(() => reject(new Error("读取超时，请稍后重试。")), ms);
  });
  return Promise.race([task, deadline]).finally(() => clearTimeout(timer));
}

function loadPart(key) {
  if (!sectionLoads.has(key)) {
    const [request, apply] = parts[key];
    const result = bounded(Promise.resolve().then(request)).then(data => {
      if (!data || (key !== "shelf" && !Array.isArray(data[key === "stories" ? "stories" : key === "community" ? "updates_7d" : "items"]))) {
        throw new Error("栏目数据暂不可用");
      }
      apply(data);
      if (key === "shelf" && (data.mainError || data.themeError || data.guideError)) failedSections.add(key);
    }).catch(() => failedSections.add(key)).finally(() => settledSections.add(key));
    sectionLoads.set(key, result);
  }
  return sectionLoads.get(key);
}

let viewGeneration = 0;
function prepareSection() {
  const generation = ++viewGeneration;
  const needed = sectionParts();
  const box = document.getElementById("radarLoad");
  const waiting = needed.filter(key => !settledSections.has(key));
  if (waiting.length) {
    ++_renderListToken;
    document.body.classList.add("radar-wait");
    renderSectionTabs();
    sectionSummaryEl.textContent = "正在读取" + (SECTION_BY_ID[state.activeSection]?.label || "栏目") + "…";
    box.hidden = true;
    Promise.all(waiting.map(loadPart)).then(() => {
      if (generation !== viewGeneration) return;
      const focused = document.activeElement?.closest("#sectionTabs, #deskTabs, #fundingSections");
      rerenderCurrentView();
      if (focused) focused.querySelector('[aria-selected="true"],.active')?.focus({preventScroll:true});
      if (!state.query&&["grant_books","craft"].includes(state.activeSection)) globalThis.RadarCraft?.reveal(newsListEl);
    });
    return false;
  }
  document.body.classList.remove("radar-wait");
  const failed = needed.filter(key => failedSections.has(key));
  box.hidden = !failed.length;
  box.replaceChildren();
  if (failed.length) {
    box.append("当前栏目有部分内容暂时无法读取。");
    const retry = signalPart("button", "retry-data", "重新加载");
    retry.type = "button";
    retry.onclick = () => {
      failed.forEach(key => {sectionLoads.delete(key);failedSections.delete(key);settledSections.delete(key);});
      rerenderCurrentView();
    };
    box.append(retry);
  }
  return true;
}

async function init() {
  const [newsResult, statusResult, briefResult] = await Promise.allSettled([
    bounded(loadNewsData()), bounded(loadSourceStatusData()), bounded(loadDailyBriefData()), ...sectionParts().map(loadPart),
  ]);
  state.dailyBrief = briefResult.value || null;
  const headlines = newsResult.value?.items_ai || newsResult.value?.items || [];
  if (globalThis.RadarWeekly) state.periodicals = RadarWeekly.collection(state.periodicalSource, headlines);
  if (newsResult.status === "fulfilled") {
    const payload = newsResult.value;
    const loadedStoriesDataUrl = state.storiesDataUrl;
    state.itemsAi = withoutIssues(headlines);
    const legacyCount = headlines.length - state.itemsAi.length;
    const weeklyStat = payload.site_stats?.find(s => s.site_id === "bestblogs");
    setAllNews(payload, [], Number(weeklyStat?.raw_count ?? legacyCount));
    state.creatorItemsAi = payload.creator_items_ai || [];
    state.creatorItemsAll = payload.creator_items_all || state.creatorItemsAi;
    state.creatorWindowDays = Number(payload.creator_window_days || 7);
    state.statsAi = (payload.site_stats || []).filter(site => site.site_id !== "bestblogs");
    state.totalAi = payload.total_items ? Math.max(0, payload.total_items - legacyCount) : state.itemsAi.length;
    if (payload.all_mode_data_url === "data/latest-24h-all.json") state.allDataUrl = payload.all_mode_data_url;
    if (payload.stories_data_url === "data/stories-merged.json") state.storiesDataUrl = payload.stories_data_url;
    if (state.storiesDataUrl !== loadedStoriesDataUrl) {
      try {
        state.storiesMerged = await loadStoriesData();
      } catch {
        state.storiesMerged = null;
      }
    }
    state.allDataLoaded = Boolean(payload.items_all || payload.items_all_raw);
    state.generatedAt = payload.generated_at;

    updatedAtEl.textContent = fmtTime(state.generatedAt);
    state.timeCounts = payload.time_counts;
  } else {
    state.newsLoadError = true;
    updatedAtEl.classList?.add("load-error");
    updatedAtEl.textContent = "新闻数据加载失败";
  }

  if (statusResult.status === "fulfilled") {
    state.sourceStatus = statusResult.value;
    renderSourceHealth();
    renderCoverageStrip();
  } else {
    renderSourceHealth(statusResult.reason.message);
    renderCoverageStrip(statusResult.reason.message);
  }

  displayFreshness();
  // Independent topic data remains usable when the main news request fails.
  setStats();
  rerenderCurrentView();
  document.querySelector?.(".shell")?.setAttribute("aria-busy", "false");
  document.dispatchEvent(new CustomEvent("aiRadar:ready"));
}

searchInputEl.addEventListener("input", (e) => {
  state.query = e.target.value;
  relatedSearch?.remember(location.hash,state.query);
  relatedSearch?.run(state.activeSection,state.query);
  state.boleExpanded = false;
  renderBolePicks();
  renderList();
});

siteSelectEl.addEventListener("change", (e) => {
  state.siteFilter = e.target.value;
  if (state.siteFilter !== "socialdata_x") state.authorFilter = "";
  state.siteGroupsExpanded = false;
  renderSiteFilters();
  renderBolePicks();
  renderList();
});

if (sectionSelectEl) {
  sectionSelectEl.addEventListener("change", (e) => {
    selectReadingSection(e.target.value || "hot");
  });
}

if (sourceTypeSelectEl) {
  sourceTypeSelectEl.addEventListener("change", (e) => {
    state.sourceTypeFilter = e.target.value;
    state.siteFilter = "";
    state.authorFilter = "";
    rerenderCurrentView();
  });
}

if (signalLevelSelectEl) {
  signalLevelSelectEl.addEventListener("change", (e) => {
    state.signalLevelFilter = e.target.value;
    rerenderCurrentView();
  });
}

modeAiBtnEl.addEventListener("click", () => {
  state.mode = "ai";
  rerenderCurrentView();
});

modeAllBtnEl.addEventListener("click", async () => {
  state.mode = "all";
  renderModeSwitch();
  newsListEl.innerHTML = "";
  const loading = document.createElement("div");
  loading.className = "empty";
  loading.textContent = "正在加载全量更新...";
  newsListEl.appendChild(loading);
  try {
    await loadAllModeData();
    rerenderCurrentView();
  } catch {
    if (state.mode !== "all" || deskFor(state.activeSection)?.id !== "news") return;
    state.mode = "ai";
    rerenderCurrentView();
    const box = document.getElementById("radarLoad");
    box.hidden = false;
    box.prepend("全量资讯读取失败，已保留 AI 资讯。请稍后再试。");
  }
});

if (allDedupeToggleEl) {
  allDedupeToggleEl.addEventListener("change", (e) => {
    state.allDedup = Boolean(e.target.checked);
    rerenderCurrentView();
  });
}

if (listSortToolsEl) {
  listSortToolsEl.addEventListener("click", (event) => {
    const target = event.target;
    const button = target instanceof Element ? target.closest("[data-sort]") : null;
    if (!button || !listSortToolsEl.contains(button)) return;
    const nextSort = button.dataset.sort;
    if (!LIST_SORT_DEFS.some((item) => item.id === nextSort) || nextSort === state.listSort) return;
    state.listSort = nextSort;
    renderListSortTools();
    renderList();
  });
}

if (waytoagiTodayBtnEl) {
  waytoagiTodayBtnEl.addEventListener("click", () => {
    state.waytoagiMode = "today";
    if (state.waytoagiData) renderWaytoagi(state.waytoagiData);
  });
}

if (waytoagi7dBtnEl) {
  waytoagi7dBtnEl.addEventListener("click", () => {
    state.waytoagiMode = "7d";
    if (state.waytoagiData) renderWaytoagi(state.waytoagiData);
  });
}

if (boleHotBtnEl) {
  boleHotBtnEl.addEventListener("click", () => {
    state.boleView = "hot";
    state.boleExpanded = false;
    renderBolePicks();
  });
}

if (boleTimelineBtnEl) {
  boleTimelineBtnEl.addEventListener("click", () => {
    state.boleView = "timeline";
    state.boleExpanded = false;
    renderBolePicks();
  });
}

readLocation();
init();
