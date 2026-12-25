// Exercise the browser modules together, without network, browser or live clock.
const test=require("node:test"), assert=require("node:assert/strict");
const fs=require("node:fs"), path=require("node:path"), vm=require("node:vm");
const readSource=p=>fs.readFileSync(path.join(__dirname,"..",p),"utf8");
const at="2026-12-25T02:00:00Z"; // Dec 24 in New York, Dec 25 in Beijing.
function reader({now=at,document}={}){
  class Clock extends Date{
    constructor(...args){super(...(args.length?args:[now]))}
    static now(){return Date.parse(now)}
  }
  const app=vm.createContext({URL,Date:Clock,document});
  app.window=app;
  for(const name of ["reader-utils","research-practice","teacher-shelf","research-craft","funding-meetings",
    "bestblogs","funding-browser","related-search"]){
    vm.runInContext(readSource("assets/"+name+".js"),app,{filename:name+".js"});
  }
  vm.runInContext(readSource("study/resources.js"),app,{filename:"resources.js"});
  return app.StudyResources;
}
function fixture(data,paths=[]){
  return async key=>{
    paths.push(key);
    const file=key.replace(/^\.\.\/data\/(.+)\.json$/,"$1");
    if(!Object.hasOwn(data,file))throw Error("unused, never expose this message");
    return data[file];
  };
}
const group=(result,name)=>result.rows.filter(row=>row.group===name);
const list=(...items)=>({items});

test("A collection time never masquerades as a publication date or reveals paid text",async()=>{
  const data={"latest-slow-professor-7d":list({url:"https://mp.weixin.qq.com/s/approved",
    title:"如何判断创新点",date_status:"collected_only",first_seen_at:at,article_type:"微信付费阅读",summary:"PRIVATE"})};
  const [hit]=group(await reader().load({read:fixture(data)}),"慢老师文章");
  assert.match(hit.source,/2026-12-25 收录，发布日期待核/);
  assert.doesNotMatch(JSON.stringify(hit),/PRIVATE/);
});

test("Default reads only same-origin public tables and static catalogues, and isolates failures",async()=>{
  const paths=[];
  const result=await reader().load({read:fixture({
    "latest-slow-professor-7d":{
      ...list({url:"https://mp.weixin.qq.com/s/approved",title:"国自然选题",article_type:"微信付费阅读",
        summary:"PAYWALL",published_at:"2026-12-24T17:59:21Z",source_mode:"PRIVATE"},
        {url:"https://mp.weixin.qq.com.evil.com/s/oops",title:"PRIVATE"},
        {url:"https://mp.weixin.qq.com/s/skip",title:"PRIVATE",date_status:"confirmed_entry"}),
      confirmed_entries:[{title:"PRIVATE"}],notes:"PRIVATE"
    },
    "research-craft":list({title:"Reply",question:"如何回复审稿人？",id:"reply",url:"https://www.nature.com/articles/1"}),
    "model-scores":{research_metrics:[{title:"科学推理",label:"GPQA",generated_at:at,
      refresh_status:{ok:false,error:"PRIVATE"},items:[{model:"model ABC",settings:"PRIVATE"}]}]},
    "github-projects":{items:null}
  },paths),mobile:true});
  assert.equal(paths.length,19);
  assert.equal(new Set(paths).size,paths.length);
  for(const key of paths)assert.match(key,/^\.\.\/(?:data\/[a-z0-9-]+\.json|journals\/articles\.json|(?:careers|teaching|awards)\/index\.html)$/);
  assert.doesNotMatch(paths.join(" "),/archive|cache|latest-24h-all|private|inbox|seeds/);
  assert.equal(group(result,"慢老师文章").length,1);
  assert.match(group(result,"慢老师文章")[0].source,/微信付费阅读.*2026-12-25/);
  assert.equal(group(result,"科研基本功")[0].url,"../app/index.html#craft/reply");
  const metric=group(result,"模型评测")[0];
  assert.match(metric.source,/历史数据/);
  assert.match(metric.keywords,/model ABC/);
  assert.ok(result.failed.includes("GitHub 项目"));
  assert.doesNotMatch(JSON.stringify(result),/PRIVATE|PAYWALL|unused/);
  for(const row of result.rows){
    assert.deepEqual(Object.keys(row).sort(),["group","keywords","source","summary","title","url"]);
    assert.ok(Object.values(row).every(v=>typeof v==="string"));
  }
});

test("Seven New York dates, reviewed practice only, all five questions needed, and no private archive",async()=>{
  const paper=(id,date,extra={})=>({title:id,published_date:date,reviewed:true,url:"https://www.nature.com/articles/"+id,...extra});
  const brief={problem:"文献查重",before:"以前",gap:"难点",method:"方法",result:"结果",basis:"依据"};
  const note={url:"https://journal.org/notes",group:"notes",title:"组会",reviewed:true,author:"张老师",date_label:"2025"};
  const result=await reader().load({read:fixture({
    "research-ai-weekly":list(paper("today","2026-12-24",{reading_brief:brief}),
      paper("first","2026-12-18",{reading_brief:{problem:"PRIVATE"}}),
      paper("old","2026-12-17"),paper("future","2026-12-25"),paper("unchecked","2026-12-21",{reviewed:false}),
      paper("other","2026-12-21",{url:"https://another.org/article"})),
    "research-ai-practice":list(note,{...note,url:"https://journal.org/notes/"},
      {...note,group:"reports",url:"https://journal.org/report"},{...note,reviewed:false,url:"https://journal.org/private"})
  })});
  assert.deepEqual(Array.from(group(result,"顶刊周选"),x=>x.title),["today","first"]);
  assert.match(group(result,"顶刊周选")[0].keywords,/文献查重/);
  assert.doesNotMatch(JSON.stringify(result),/PRIVATE/);
  assert.equal(group(result,"学者手记").length,1);
  assert.equal(group(result,"调查与报告").length,1);
});

test("Edition-specific teacher shelf admits eligible books and never attaches a different ISBN's guide",async()=>{
  const book=(n,score,count)=>({id:"douban-"+n,title:"书"+n,isbn:"isbn"+n,score,count,url:"https://book.douban.com/subject/"+n+"/"});
  const data={"book-ratings":{thresholds:{jd:98,douban:8.5},min_count:100,topics:[{platform:"douban",checked_at:at,
    books:[book(1,8.5,100),book(2,9.9,99),book(3,8.4,101),book(4,9.6,201)]}]},
    "book-guides":list({...book(1),reason:"如何读图",content:"看误差棒"},{...book(4),isbn:"another",content:"PRIVATE",reason:"PRIVATE"}),
    "grant-books":{items:[],candidate_sources:[{title:"PRIVATE"}]}};
  const result=await reader().load({read:fixture(data)});
  const books=group(result,"高校教师书架");
  assert.equal(books.length,2);
  assert.equal(books[0].url,"../index.html#grant_books/book-1");
  assert.equal(books[0].summary,"看误差棒");
  assert.match(books[0].keywords,/如何读图/);
  assert.doesNotMatch(JSON.stringify(result),/PRIVATE/);
  data["book-ratings"].thresholds.douban=7;
  assert.equal(group(await reader().load({read:fixture(data)}),"高校教师书架").length,0);
});

test("Whole-issue freshness, DOI agreement, citation-only papers and the issue date vs original date",async()=>{
  const paper={id:"d123",journal:"Nature",title:"Letter",title_zh:"来信",field:"地球科学",author:"A",type:"其他",
    article_type:"Correspondence",volume:"12",issue:"3",published_date:"2026-05-01",basis:"题录",
    doi:"10.1038/d123",url:"https://www.nature.com/articles/d123"};
  const issue={volume:"12",issue:"3",url:"https://www.nature.com/nature/volumes/12/issues/3",date:"2026-12-24",count:1,checked_at:at};
  const data={"../journals/articles.json":{issues:{Nature:issue},items:[paper]}};
  const load=async now=>group(await reader({now}).load({read:fixture(data),mobile:true}),"正刊选读");
  const rows=await load("2026-12-26T14:00:00Z");
  assert.equal(rows.length,1);
  assert.match(rows[0].summary,/仅题录/);
  assert.match(rows[0].source,/2026-12-24/);
  assert.match(rows[0].keywords,/2026-05-01/);
  assert.equal(rows[0].url,"../journals/index.html?view=mobile#pick=d123");
  assert.equal((await load("2026-12-26T14:00:01Z")).length,0);
  issue.count=2;
  assert.equal((await load()).length,0);
  issue.count=1;
  paper.doi="10.1038/wrong";
  assert.equal((await load()).length,0);
});

test("Policy, meetings and grants use separate public registers and Beijing deadline semantics",async()=>{
  const grant={id:"example",branch:"nsfc",title:"项目",org:"基金委",url:"https://www.nsfc.gov.cn/call",due:"2026-12-25",
    schools:{a:{title:"甲大学",due:"2026-12-10"}}};
  const policy={title:"指南",url:"https://www.nsfc.gov.cn/policy",grant_date_status:"unknown",published_at:at};
  const meetings={title:"香山会议",site_id:"grant_xssc",url:"https://xssc.ac.cn/meet",grant_topic:"会议动态",published_at:at};
  const data={"latest-grants-24h":{calls:list(grant,{...grant,id:"bad",url:"https://evil.com/call"}),items:[grant,policy,meetings,meetings]},
    "grant-reading-notes":list({url:policy.url,summary:"指南建议"})};
  const load=()=>reader().load({read:fixture(data)});
  const result=await load();
  assert.equal(group(result,"项目申报").length,1);
  assert.match(group(result,"项目申报")[0].source,/申报中/);
  assert.match(group(result,"项目申报")[0].keywords,/甲大学/);
  assert.equal(group(result,"选题与政策").length,1);
  assert.equal(group(result,"选题与政策")[0].summary,"指南建议");
  assert.match(group(result,"选题与政策")[0].source,/日期待核/);
  assert.equal(group(result,"学术会议").length,1);
  assert.match(group(result,"学术会议")[0].source,/2026-12-25 开会/);
  grant.exclusive=true;
  assert.match(group(await load(),"项目申报")[0].source,/已截止/);
  grant.needs_check=true;
  assert.match(group(await load(),"项目申报")[0].source,/时间待核/);
});

test("Unsafe URLs, weekly issues, discovery times, shared community pages and opt-in merged news",async()=>{
  const unsafe=["http://example.com","javascript:alert(1)","//host.org","https://bit.ly/short",
    "https://user:secret@example.org/x","https://127.0.0.1/x","https://localhost/x",
    "https://internal.local/x","https://host.org/?api_key=secret","https://host.org/%0a"];
  const post={title:"消息",url:"https://example.org/story",first_seen_at:at,ai_relevance_reason:"PRIVATE"};
  const issue={title:"周刊",url:"https://www.bestblogs.dev/zh/newsletter/issue12",site_id:"bestblogs",issue:12};
  const community={title:"更新甲",url:"https://waytoagi.feishu.cn/wiki/root"};
  const result=await reader().load({read:fixture({
    "latest-24h":{generated_at:at,items_ai:[post,issue,...unsafe.map(url=>({...post,url}))]},
    "waytoagi-7d":{updates_7d:[community,{...community,title:"更新乙"}],updates_today:[community]},
    "bestblogs-weekly":list(issue)
  })});
  assert.equal(group(result,"AI 资讯").length,1);
  assert.match(group(result,"AI 资讯")[0].source,/新发现/);
  assert.equal(group(result,"BestBlogs 周刊").length,1);
  assert.equal(group(result,"WaytoAGI").length,2);
  const paths=[];
  const all=await reader().loadAllNews({read:fixture({"latest-24h-all":{items_all:[post,issue],items_all_raw:[{...post,title:"PRIVATE"}]}},paths)});
  assert.deepEqual(paths,["../data/latest-24h-all.json"]);
  assert.equal(group(all,"全量资讯").length,1);
  assert.doesNotMatch(JSON.stringify([all,result]),/PRIVATE|secret/);
});

test("Inert document fragments preserve campus and notice context, including unresolved job dates",async()=>{
  const node=(dataset,selectors={},textContent="")=>({dataset,textContent,classList:{contains:()=>false},
    querySelectorAll:s=>selectors[s]||[],querySelector:s=>selectors[s]?.[0]||null});
  const value=s=>[node({}, {}, s)];
  const anchor=url=>[{getAttribute:()=>url}];
  const school=node({due:"2026-12-25",cut:"2026-12-25T00:00:00+08:00",precision:"date"},{
    "a.ext":anchor("https://www.moe.gov.cn/call"),"h3":value("学校"),"time":value("2026.12.25"),"p":value("提交说明")});
  const teaching=node({kind:"nominated"},{h2:value("教改"),".school":[school]});
  const job=node({kind:"staff",review:"true"},{h2:value("Nature"),".itemtop b":value("副主编"),
    ".refs a.ext":anchor("https://www.nature.com/job"),".edge time":value("PRIVATE")});
  const step=node({phase:"nomination"},{time:[{textContent:"12月20日",dateTime:"2026-12-20T00:00:00+08:00"}],div:value("单位推荐")});
  const award=node({place:"广东",awardYear:"2026"},{h2:value("科学技术奖"),".all-dates li":[step],
    "a.notice-link":anchor("https://gd.gov.cn/notice")});
  const keys=[];
  const document={createElement(tag){
    keys.push(tag);
    return {set innerHTML(page){this.content=node({},{
      "article.record.project, #directory .dir":[teaching],"article.record":[job],"article.notice":[award]
    })}};
  }};
  const result=await reader({document}).load({read:fixture({
    "../teaching/index.html":"teaching","../careers/index.html":"careers","../awards/index.html":"awards"
  })});
  assert.deepEqual(keys,["template","template","template"]);
  assert.match(group(result,"教改项目")[0].source,/仅限已推荐.*到期日，需复核/);
  assert.match(group(result,"科研职业")[0].source,/日期冲突，需复核/);
  assert.match(group(result,"科技奖励")[0].source,/广东.*往期通知/);
  assert.doesNotMatch(JSON.stringify(result),/PRIVATE|已截止/);
});
