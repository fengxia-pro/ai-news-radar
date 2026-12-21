// Render the same reader as desktop and mobile at a fixed instant. No browser storage or network.
const {test}=require("node:test");
const assert=require("node:assert/strict");
const fs=require("node:fs"), path=require("node:path"), vm=require("node:vm");
const read=file=>fs.readFileSync(path.join(__dirname,"..",file),"utf8");
const data=JSON.parse(read("data/research-craft.json"));
const classic=data.classic_series;
const source=read("assets/research-craft.js");

function node(tag){
  return {tagName:tag.toUpperCase(),dataset:{},children:[],textContent:"",
    append(...parts){this.children.push(...parts)},
    replaceChildren(...parts){this.children=parts},
    setAttribute(k,v){this[k]=v},
    addEventListener(event,fn){this["on"+event]=fn},
    get text(){return this.textContent+this.children.map(n=>n.text).join("")}};
}
function render(facet="",query="",content=data,clock="2026-12-20T16:00:00Z"){
  const now=Date.parse(clock);
  class Clock extends Date {
    constructor(...args){if(args.length)super(...args);else super(now)}
    static now(){return now}
  }
  const context={window:{},document:{createElement:node},URL,Date:Clock};
  vm.runInNewContext(source,context);
  const api=context.window.RadarCraft, container=node("div"), count=node("span");
  const changes=[],saved=[];
  const rows=api.draw(container,count,content,null,facet,query,(...event)=>changes.push(event),(a,i)=>{
    saved.push([i,a.id]);return node("button");
  });
  const descendants=a=>[a,...a.children.flatMap(descendants)];
  const all=descendants(container);
  return {api,rows:Array.from(rows),count:count.textContent,changes,saved,text:container.text,all,
    articles:all.filter(x=>x.tagName==="ARTICLE").map(x=>x.dataset.reading),
    click:label=>all.find(x=>x.tagName==="BUTTON"&&x.textContent===label).onclick()};
}

test("Beijing Monday, rollover after the last theme, and local time before launch",()=>{
  const {selection}=render().api, week=7*86400000;
  const date=i=>new Date(Date.parse(classic.starts_on)+week*i).toISOString().slice(0,10);
  assert.equal(selection(classic,data.items,"2026",date(-1)),null);
  for(let i=0;i<=classic.rounds.length;i++){
    const s=selection(classic,data.items,date(i).slice(0,4),date(i));
    assert.equal(s.entry.id,classic.rounds[i%classic.rounds.length].id);
  }
  const first=render("","",data,"2026-12-27T15:59:59Z");
  const second=render("","",data,"2026-12-27T16:00:00Z");
  assert.deepEqual(first.articles.slice(0,2),classic.rounds[0].ids);
  assert.deepEqual(second.articles.slice(0,2),classic.rounds[1].ids);
  const january=render("all.classic","",data,"2027-01-04T01:00:00Z");
  assert.equal(january.articles.length,data.items.length);
  assert.deepEqual(january.articles.slice(0,2),classic.rounds[2].ids);
});

test("Each topic promotes two real guides, keeps visible and saved indices aligned, and returns to this week",()=>{
  const before=JSON.stringify(data);
  for(const mode of ["all","classic"]){
    const base=mode==="all"?"":"all.classic";
    let screen=render(base);
    for(const [i,group] of classic.rounds.entries()){
      assert.ok(screen.text.includes(group.theme)&&screen.text.includes(group.exercise));
      assert.deepEqual(screen.articles.slice(0,2),group.ids);
      assert.equal(screen.articles.length,mode==="all"?data.items.length:data.items.filter(a=>a.date<"2026").length);
      assert.equal(new Set(screen.articles).size,screen.articles.length);
      assert.deepEqual(screen.rows.map(a=>a.id),screen.articles);
      assert.deepEqual(screen.saved,screen.articles.map((id,i)=>[i,id]));
      if(i>0){
        screen.click("回到本周");
        assert.deepEqual(screen.changes.pop(),[base,"cycle"]);
      }
      screen.click("换一组");
      screen=render(screen.changes[0][0]);
    }
    assert.deepEqual(screen.articles.slice(0,2),classic.rounds[0].ids);
  }
  assert.equal(JSON.stringify(data),before);
});

test("The question index selects a topic without changing filters and opens only on request",()=>{
  const view=render("all.classic");
  const menu=view.all.find(n=>n.className==="craft-menu");
  const list=view.all.find(n=>n.className==="craft-topics");
  assert.equal(list.hidden,true);
  view.click("选题目录");
  assert.equal(menu["aria-expanded"],"true");
  assert.equal(list.hidden,false);
  assert.equal(list.children.length,classic.rounds.length);
  list.children.at(-1).onclick();
  const [path]=view.changes[0];
  assert.equal(path,"all.classic."+classic.rounds.at(-1).id);
  assert.deepEqual(render(path).articles.slice(0,2),classic.rounds.at(-1).ids);
  view.click("选题目录");
  assert.equal(list.hidden,true);
});

test("No spotlight in a single guide, task, search or recent record; older caches degrade gracefully",()=>{
  for (const [facet,query] of [["matrix",""],["reply",""],["figures",""],["design.classic",""],["all.year",""],
    ["latest",""],["all.all.slides","文献矩阵"],["","找不到的词5555"]]){
    const screen=render(facet,query);
    assert.equal(screen.all.some(n=>n.className==="craft-series"||n.className==="craft-exercise"),false);
    assert.equal(screen.all.some(n=>n.tagName==="BUTTON"&&["换一组","回到本周"].includes(n.text)),false);
  }
  assert.deepEqual(render("","文献矩阵").articles,["matrix"]);
  assert.ok(render("","10.1038/nmeth.2659").articles.includes("errorbars"));
  assert.deepEqual(render("classic").articles,render("all.classic").articles);
  const old={items:data.items.slice(0,8)};
  for(const c of [old,{...old,classic_series:classic},{...old,classic_series:{rounds:[]}}]){
    const result=render("","",c);
    assert.equal(result.articles[0],"reply");
    assert.doesNotMatch(result.text,/每周一换题|增补 11 篇/);
    assert.equal(result.all.some(n=>n.className==="craft-next"),false);
  }
  const incorrect={...classic,rounds:[{id:"bad",ids:["review","review"],theme:"x",exercise:"y"}]};
  assert.equal(render().api.selection(incorrect,data.items,"2026","2026-12-21"),null);
});

test("A current title may lead to a classic only on exact DOI + title; dead, changed or expired links disappear",()=>{
  const doi="10.1038/s41592-026-03362-w";
  const prompt=data.reading_prompts[doi];
  const make=(item={},items=data.items)=>({items,reading_prompts:{[doi]:prompt},discovery:{
    items:[{id:"new",date:"2026-12-01",title:prompt.title,doi,url:"https://www.nature.com/articles/s41592-026-03362-w",...item}]}});
  const ok=render("latest","",make());
  assert.match(ok.text,/仅收录题名和出处/);
  assert.ok(ok.all.some(n=>n.href==="#craft/color"));
  for(const payload of [make({title:"Changed"}),make({doi:"10.1038/other"}),make({},data.items.slice(0,8))]){
    assert.doesNotMatch(render("latest","",payload).text,/本站相关经典/);
  }
  assert.deepEqual(render("latest","",make(),"2026-12-29T15:00:00Z").articles,[]);
  const color=render("color");
  assert.ok(color.all.some(n=>n.href==="https://www.nature.com/articles/s41592-023-01974-0"));
  assert.ok(color.all.some(n=>n.href==="https://www.nature.com/articles/nmeth.1618"));
});

test("Both entry points and the installed reader load the same classic reader code and styling",()=>{
  for (const ext of ["js","css"]){
    const versions=["index.html","app/index.html","app/sw.js"].map(file=>
      read(file).match(new RegExp("research-craft\\."+ext+"\\?v=([\\w-]+)"))[1]);
    assert.equal(new Set(versions).size,1);
  }
});
