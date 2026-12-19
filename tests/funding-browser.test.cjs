// Run offline with node --test tests/funding-browser.test.cjs .
const {test} = require("node:test");
const assert = require("node:assert/strict");
const {readFileSync} = require("node:fs");
const {resolve} = require("node:path");
const api = require("../assets/funding-browser.js");
const {classify, stageOf, monthEvents, matches, routed, policyItems, approved, ymd} = api;
const sample = require("../scripts/funding-reviewed.json").items;
const NOW = "2026-12-19 13:15";
const byId = id => sample.find(row => row.id===id);
const view = (id, unit="",now=NOW) => classify(byId(id),unit,now);
const undated = () => classify({id:"unknown",title:"待核实的项目",branch:"rd"},"",NOW);

test("Each programme has one path. Status, topics and geography are independent",()=>{
  const ids = Object.values(api.levels).flatMap(x=>x.paths);
  assert.equal(ids.length,new Set(ids).size);
  assert.deepEqual(routed("provfund.hb"),{level:"local",area:"hb",branch:"provfund"});
  assert.deepEqual(routed("rd"),{level:"national",area:"",branch:"rd"});
  assert.deepEqual(routed("local.gd"),{level:"local",area:"gd"});
  assert.deepEqual(routed("past"),{special:"past"});
  assert.deepEqual(routed("constructor"),{});
  assert.deepEqual(routed("__proto__"),{});
  for (const r of sample) {
    assert.ok(ids.includes(r.branch),r.title);
    assert.ok(approved(r.url), r.id);
    assert.equal(api.parent(r.branch),view(r.id).level);
  }
});

test("A campus closure affects the selected school only",()=>{
  assert.equal(view("hubei","cug").status,"校内已截止");
  assert.equal(view("hubei","cug").cutoff,"2026-12-17");
  assert.equal(view("hubei","cug").due,"2026-12-21");
  assert.equal(view("hubei","cug").soon,false);
  assert.equal(view("hubei","nwu").soon,true);
  assert.equal(view("hubei","").clock,"12:00");
  assert.equal(view("cycle","cug").cutoff,"2027-01-11");
  assert.equal(view("cycle","nwu").cutoff,"2027-01-06");
  assert.equal(view("cycle","ustb").status,"先问校内");
  assert.equal(view("cycle","ustb").bucket,"pending");
  assert.equal(view("cycle","nwu","2027-01-06 16:00").status,"校内已截止");
  assert.equal(view("cycle","","2027-01-11 16:00").status,"已截止");
});

test("Calendar labels keep the host, applicant and recommendation deadlines separate",()=>{
  const sequence=monthEvents([view("cycle","nwu")]);
  assert.deepEqual(sequence.map(x=>[x.day,x.type]),[
    ["2026-12-14","start"],["2027-01-06","campus"],["2027-01-11","apply"],["2027-01-15","recommend"]
  ]);
  assert.equal(monthEvents([view("cycle")]).filter(x=>x.type==="campus").length,0);
  assert.equal(monthEvents([undated()]).length,0);
  assert.equal(monthEvents([{...view("cycle"),needs_check:true}]).length,0);
  assert.equal(monthEvents([view("guangzhou")]).filter(x=>x.type==="apply").length,0);
  assert.equal(monthEvents([view("pharmacy")]).at(-1).action,"须在当日之前提交");
});

test("Unknown time, exclusive dates, rolling applications, dated closures and pre-applications",()=>{
  assert.equal(undated().phase,"pending");
  assert.equal(undated().soon,false);
  assert.equal(view("battery","","2027-01-05 09:00").clock,undefined);
  assert.equal(view("battery","","2027-01-06 00:00").phase,"past");
  assert.equal(view("pharmacy","","2026-12-25 00:00").phase,"past");
  assert.equal(view("hubei","","2026-12-21 11:59").phase,"open");
  assert.equal(view("hubei","","2026-12-21 12:00").phase,"past");
  assert.equal(view("guangzhou").phase,"rolling");
  assert.equal(view("guangzhou","","2027-01-01 00:00").phase,"pending");
  assert.equal(view("nsfc").phase,"pre");
  assert.equal(view("nsfc","","2027-02-10 00:00").phase,"past");
  assert.equal(ymd(Date.parse("2026-12-31T16:00Z")),"2027-01-01 00:00");
  assert.equal(ymd(Date.parse("2026-12-31T15:59Z")),"2026-12-31 23:59");
});

test("Do not count future starts as accepting applications today",()=>{
  assert.equal(stageOf(view("plco")),"upcoming");
  assert.equal(stageOf(view("plco","","2027-01-01 00:00")),"current");
  assert.equal(stageOf(undated()),"pending");
  assert.equal(stageOf(view("water")),"past");
  assert.equal(stageOf(view("cycle")),"current");
  const data = sample.map(r=>classify(r,"",NOW));
  assert.ok(data.every(r=>!r.soon || (r.bucket==="current"&&r.wait>=0&&r.wait<=7)));
  assert.ok(data.every(r=>stageOf(r)!=="current"||!r.start||r.start<=NOW.slice(0,10)));
});

test("Subject and school searches work across programmes and statuses",()=>{
  assert.ok(matches(view("cycle"),"资源化"));
  assert.ok(matches(view("cycle"),"西北大学 资源"));
  assert.ok(matches(view("battery"),"电化学 资源化"));
  assert.ok(matches(view("hubei"),"省自然 湖北"));
  assert.ok(matches(view("nsfc"),"合作 国自然"));
  assert.ok(matches(view("advt"),"国家重点研发"));
  assert.equal(matches(view("hubei"),"广东 省自然"),false);
  assert.equal(matches(view("cycle"),"完全不相关的检索"),false);
});

test("Only covered application links move out of policy, regardless of official mirror",()=>{
  const r=byId("cycle");
  const items=[r.url, r.url.replace("service2.","service."),r.other[0][1],r.schools.nwu.url,"https://service.most.gov.cn/kjjh_tztg_all/20261216/5968.html","https://www.nsfc.gov.cn/p1/3381/"].map(url=>({url}));
  assert.deepEqual(policyItems({items,calls:{items:[r]}}),items.slice(4));
  assert.deepEqual(policyItems({items}),items);
  assert.deepEqual(policyItems({items,calls:{items:[{...r,branch:"unsupported"}]}}),items);
});

test("Unexpected remote or inline URLs never become official links",()=>{
  for(const url of ["javascript:void(0)","https://example.invalid/","http://www.nsfc.gov.cn/","https://example.edu.cn:81/","https://example.edu.cn/?q=1","https://example.edu.cn.example.net/"]){
    assert.equal(approved(url),"");
  }
  for (const r of sample) {
    for(const x of Object.values(r.schools||{}))assert.ok(approved(x.url));
    for(const [,url] of r.other||[])assert.ok(approved(url));
  }
});

test("Two readers use the same assets, national chart and existing grant payload",()=>{
  const read = name=>readFileSync(resolve(__dirname,"..",name),"utf8");
  for (const file of ["index.html","app/index.html"]) {
    const markup=read(file);
    assert.match(markup,/id="projectHub"/);
    assert.match(markup,/funding-browser\.js/);
  }
  for (const file of ["assets/app.js","app/mobile.js"]) {
    assert.match(read(file),/RadarFunding.draw/);
    assert.match(read(file),/RadarFunding\?\.policyItems/);
    assert.match(read(file),/latest-grants-24h/);
  }
  const sw=read("app/sw.js");
  for(const ext of ["css","js"])assert.ok(sw.includes("funding-browser."+ext));
  const d = JSON.parse(read("data/latest-grants-24h.json"));
  assert.equal(new Set(d.calls.items.map(x=>x.id)).size,d.calls.items.length);
  assert.ok(d.calls.items.length>=sample.length);
  assert.ok(d.items.length>0);
});

test("All 31 regions and each discipline appear in the verified register",()=>{
  const {geography,disciplines,fieldsOf,byField}=api;
  const regionSet=new Set(Object.values(geography));
  assert.equal(regionSet.size,31);
  const {items,sources}=require("../data/latest-grants-24h.json").calls;
  const geographic=new Set(sources.filter(s=>["province","city"].includes(s.kind)).map(s=>s.region));
  assert.deepEqual(geographic,regionSet);
  for(const [key,name] of Object.entries(geography)) {
    assert.equal(routed("local."+key).area,key);
    assert.equal(routed("provsocial."+key).area,key);
    assert.equal(routed("rd."+key).area,"");
    assert.ok(geographic.has(name));
  }
  for (const k of Object.keys(disciplines)) if(k!=="unknown")assert.ok(items.some(r=>byField(r,k)),k);
  for(const it of items) {
    assert.ok(fieldsOf(it).length);
    assert.ok(fieldsOf(it).every(k=>Object.hasOwn(disciplines,k)));
    if(api.parent(it.branch)==="local")assert.ok(regionSet.has(it.region));
  }
  assert.equal(byField(view("hubei"),"resources"),false);
  assert.equal(byField(view("hubei"),"resources",true),true);
  assert.ok(byField(view("polar"),"resources")&&byField(view("polar"),"society"));
  assert.ok(byField(view("moe-humanities"),"arts"));
  assert.ok(byField(view("gs-prof"),"education"));
  assert.ok(byField({title:"关于征集化学与材料研究项目的通知"},"chemistry"));
  assert.deepEqual(fieldsOf({title:"省级项目申报指南"}),["unknown"]);
  assert.ok(matches(view("arts-year"),"国社科"));
  assert.ok(matches(view("polar"),"法学"));
});

test("Approved terms match together, retain literal hits and show why, without partial guesses",()=>{
  const pool=["cycle","water","battery","renew"].map(id=>view(id));
  const ids=(q,literal=false)=>api.searchRows(pool,q,literal).map(r=>r.id);
  for(const q of ["环境电化学","环境　电化学","电化学 环境","环境，电化学","环境、电化学"]){
    assert.deepEqual(ids(q),["cycle","water","battery"]);
  }
  assert.deepEqual(ids("环境电化学",true),[]);
  assert.deepEqual(ids("环境电化学 北京科技大学"),["cycle"]);
  assert.deepEqual(ids("电化学水处理"),["water"]);
  assert.deepEqual(ids("电池储能"),["battery"]);
  assert.deepEqual(ids("环境电化学未知"),[]);
  assert.deepEqual(ids("；"),[]);
  const candidates=api.searchRows([...pool,{title:"环境电化学",branch:"rd"}],"环境电化学");
  assert.deepEqual(candidates.map(x=>x.hit.exact),[false,false,false,true]);
  assert.match(candidates[0].hit.reason,/本站标签.*环境.*电化学/);
  assert.match(candidates[3].hit.reason,/题名/);
  assert.equal(pool.some(r=>r.hit),false);
  assert.equal(candidates.filter(r=>r.phase==="open").length,2);
  assert.equal(candidates.filter(r=>r.phase==="past").length,1);
});

test("An early form is actionable even before national online filing, and becomes a consultation",()=>{
  const early=view("rdobs","ustb");
  assert.equal(early.status,"先交简表");
  assert.equal(early.cutoff,"2026-12-24");
  assert.equal(early.cutoffBefore,true);
  assert.equal(early.soon,true);
  assert.equal(stageOf(early),"register");
  assert.equal(stageOf(view("rdobs")),"upcoming");
  assert.equal(view("renew","ustb","2026-12-22 23:59").status,"先交简表");
  const missed=view("renew","ustb","2026-12-23 00:00");
  assert.equal(missed.status,"先问校内");
  assert.equal(missed.bucket,"pending");
  assert.equal(missed.soon,false);
  assert.equal(missed.cutoff,"2027-01-24");
  assert.equal(view("renew","ustb","2027-01-24 17:00").status,"先问校内");
  assert.equal(view("renew","ustb","2027-01-25 00:00").status,"校内已截止");
  assert.equal(view("renew","other","2027-01-25 00:00").status,"申报中");
  assert.equal(view("renew","nwu").cutoff,"2027-01-21");
  assert.equal(view("renew","tjpu").cutoff,"2027-01-25");
  assert.equal(view("renew","scau","2026-12-21 16:59").status,"先报意向");
  assert.equal(view("renew","scau","2026-12-21 17:00").status,"先问校内");
  assert.equal(view("renew","scau","2027-01-20 00:00").status,"校内已截止");
  assert.equal(classify({...byId("renew"),needs_check:true},"ustb",NOW).status,"时间待核");
  const old={...byId("cycle"),schools:{ustb:{due:"2027-01-10",earlier:"原校内节点已过"}}};
  assert.equal(classify(old,"ustb",NOW).status,"先问校内");
});

test("Calendar retains early registration, school, system and recommending unit as four separate deadlines",()=>{
  const events=monthEvents([view("renew","scau")]);
  assert.deepEqual(events.map(e=>[e.type,e.day,e.time,e.exclusive]),[
    ["start","2026-12-17","08:00",false],["registration","2026-12-21","17:00",false],
    ["campus","2027-01-20","",true],["apply","2027-01-25","16:00",false],
    ["recommend","2027-01-29","16:00",false]
  ]);
  assert.match(events[1].action,/华南农业大学.*意向表/);
  assert.match(events[2].action,/不含当日/);
  assert.equal(monthEvents([view("renew","other")]).some(x=>x.type==="campus"||x.type==="registration"),false);
  assert.equal(monthEvents([view("renew","ustb")]).filter(x=>x.type==="registration")[0].exclusive,true);
  assert.ok(sample.every(r=>Object.values(r.schools||{}).every(s=>approved(s.url))));
});

test("The campus panel stays with the selected date and the currently opened project",()=>{
  const rows=["rdsat","renew","cycle","battery"].map(id=>view(id,"ustb"));
  const on=(list,day)=>api.campusForPanel(list,{agenda:monthEvents(list).filter(e=>e.day===day)});
  assert.equal(on(rows,"2026-12-21").id,"rdsat");
  assert.equal(on(rows,"2026-12-23").id,"renew");
  assert.equal(on(rows,"2027-01-24").id,"renew");
  assert.equal(on(rows,"2027-01-25"),null); // system deadline only
  assert.equal(on([view("renew","ecnu")],"2026-12-23"),null);
  assert.equal(api.campusForPanel(rows,{opened:rows[2]}).id,"cycle");
  assert.equal(api.campusForPanel(rows,{opened:rows[3]}),null);
});

test("Permission forms and intent-only notices keep unknown formal dates out of the campus calendar",()=>{
  const ecnu=view("renew","ecnu");
  assert.equal(ecnu.status,"先报意向");
  assert.equal(ecnu.clock,"12:00");
  assert.equal(ecnu.campus.due,undefined);
  assert.equal(ecnu.before,false);
  const steps=monthEvents([ecnu]);
  assert.deepEqual(steps.map(s=>s.type),["start","registration","apply","recommend"]);
  assert.match(steps[1].action,/院系科研秘书/);
  const closed=view("renew","ecnu","2026-12-21 12:00");
  assert.equal(closed.status,"先问校内");
  assert.equal(closed.cutoff,closed.due);
  assert.equal(closed.bucket,"pending");
  assert.equal(view("renew","bnu").status,"先开权限");
  assert.equal(view("renew","bnu","2026-12-24 00:00").status,"先问校内");
  assert.equal(view("renew","bnu","2027-01-20 00:00").status,"校内已截止");
  assert.equal(view("rdsat","ustb","2026-12-21 00:00").status,"先问校内");
});

test("Details retain the receiver, date precision and the relevant submission stage",()=>{
  const evt=(id)=>monthEvents([view(id)]);
  assert.equal(evt("polar").at(-1).action,"申请书送达截止");
  assert.equal(evt("polar").at(-1).day,"2026-12-25");
  assert.equal(view("polar").soon,true);
  assert.equal(view("polar","","2026-12-26 00:01").phase,"past");
  assert.equal(view("zj-humanities").clock,"17:00");
  assert.equal(view("gy-policy").clock,"17:00");
  assert.equal(evt("edu-year").at(-1).action,byId("edu-year").recommendLabel);
  assert.equal(evt("nsfc").at(-1).time,"00:00");
  assert.equal(view("gs-fl").phase,"past");
  assert.equal(view("gs-soc").phase,"past");
  assert.equal(view("social-year").phase,"past");
});
