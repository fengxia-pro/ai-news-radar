(() => {
  const $ = id => document.getElementById(id);
  function append(parent, tag, text, className = "") {
    const node = document.createElement(tag);
    node.textContent = text;
    if (className) node.className = className;
    parent.append(node);
    return node;
  }

  // Only explicitly listed local packages may have a download button.
  for (const item of JSON.parse($("catalog").textContent)) {
    if (!/^[a-z0-9][a-z0-9._-]*\.(zip|skill)$/i.test(item?.file)) continue;
    const card = append($("downloads"), "article", "");
    const info = append(card, "div", "", "info");
    append(info, "h3", item.name);
    append(info, "p", item.purpose);
    append(info, "small", [item.tool, item.version, item.date].join(" · "));
    const details = append(info, "details", "");
    append(details, "summary", "怎么使用");
    append(details, "p", item.usage);
    const link = append(card, "a", "免费下载", "action");
    link.href = "files/" + item.file;
    link.download = item.file;
    link.setAttribute("aria-label", "免费下载" + item.name);
  }

  const query = $("query");
  if(new URLSearchParams(location.search).get("view")==="mobile"){
    document.querySelectorAll("[data-radar]").forEach(link=>link.href="../app/index.html"+link.hash);
  }
  const normalize = text => text.normalize("NFKC").toLowerCase().replace(/\s+/g, "");

  const tasks={projects:'project',papers:'paper',patents:'patent',degrees:'degree'};
  const taskWords=new Map([["项目","project"],["项目申报","project"],["论文写作","paper"],["专利撰写","patent"],["项目类","project"],["专利","patent"],["学位论文","degree"]]);
  const platforms={github:"GitHub",clawhub:"ClawHub",skool:"Skool"};
  const schools={stanford:"斯坦福大学",cmu:"卡内基梅隆大学",princeton:"普林斯顿大学",hku:"香港大学",authors:"独立讲师"};
  const categories={all:"总览",courses:"系统课程",manslow:"慢老师的课",university:"AI 公开课",...schools,paid:"付费手册与技能",free:"免费技能",open:"开源精选",...platforms,projects:"项目申报",papers:"论文发表",patents:"专利成果",degrees:"学位论文"};
  const current=()=>Object.prototype.hasOwnProperty.call(categories,location.hash.slice(1))?location.hash.slice(1):"all";
  const isOpen = key => key==="open" || Object.prototype.hasOwnProperty.call(platforms,key);
  let active = current();
  const cards = [...document.querySelectorAll("article")].map(node => {
    const type = node.dataset.platform || (node.closest("#freeList") ? "free" : "paid");
    const words = [...node.querySelectorAll("h3, p, small, .edition, .meta:not(.stats)")].map(n => n.textContent);
    const kind = node.dataset.kind || node.closest(".open-group")?.querySelector(".group-label").textContent || "";
    const name = node.querySelector("h3").textContent;
    const group = node.closest(".track")?.querySelector(".group-label")?.textContent || "";
    words.push(group, kind, node.dataset.keywords || "", {paid:"慢老师付费技能", free:"慢老师免费技能"}[type] || "开源精选");
    return {node, type, name, kind, task: node.dataset.task, words: normalize(words.join("|"))};
  });
  const paid = cards.filter(card => card.type === "paid");
  const dialog = $("skillDetail");
  const defaultNotice = $("detailNotice").textContent;

  const forward = document.querySelector(".back svg").cloneNode(true);
  forward.classList.add("forward");
  const canPreview = typeof dialog.showModal === "function";

  // The card, search result and detailed view all share one source entry.
  function preview(card) {
    const {node, kind} = card;
    // A review belongs to the research group without being a project's paired paper.
    const partner = node.dataset.counterpart;
    const counterpart = partner && paid.find(item => item.node.dataset.skill === partner);
    // Keep the optional word break from the card without changing its searchable name.
    const title = node.querySelector("h3").cloneNode(true);
    $("detailTitle").replaceChildren(...title.childNodes);
    $("detailKind").textContent = "付费 · " + node.dataset.format + " · " + kind;
    $("detailNotice").textContent = node.dataset.readingNote || defaultNotice;
    const info = $("detailInfo");
    const example = node.querySelector(".info details");
    info.replaceChildren(node.querySelector(".info > p:not(.pitch)").cloneNode(true));
    if (example) {
      const block = append(info, "div", "", "example");
      append(block, "h3", "使用举例");
      for (const child of example.querySelectorAll("p, a")) block.append(child.cloneNode(true));
    }
    const meta = node.querySelector(".meta");
    if (meta) {
      const source = meta.cloneNode(true);
      for (const tag of source.querySelectorAll("span")) {
        if (tag.textContent === "付费技能") tag.remove();
      }
      info.append(source);
    }

    const pair = $("detailPair");
    pair.replaceChildren();
    if (counterpart) {
      const other = append(pair, "button", "", "related");
      other.type = "button";
      append(other, "span", counterpart.task === "project" ? "对应项目" : "对应论文");
      append(other, "strong", counterpart.name);
      other.append(forward.cloneNode(true));
      other.addEventListener("click", () => preview(counterpart));
    }
    const links = $("detailLinks");
    links.replaceChildren();
    const help=append(links,"button","微信咨询","help wechat-action");
    help.type="button";
    help.setAttribute("aria-haspopup","dialog");
    help.setAttribute("aria-controls","wechatDialog");
    help.onclick=()=>ask(card.name);
    const primary = node.querySelector(".action");
    if(primary){
      const action = primary.cloneNode(true);
      action.append(forward.cloneNode(true));
      links.append(action);
    }
    if(node.dataset.module) {
      const back=append(pair,"button","相关课程 · 智能体助力科研第"+node.dataset.module+"模块","lesson-back");
      back.type="button";
      back.onclick=()=>{dialog.close();query.value="";goLesson(node.dataset.module)};
    }
    if (!dialog.open) dialog.showModal();
    dialog.scrollTop = 0;
    $("closeDetail").focus({preventScroll:true});
  }

  if (canPreview) {
    for (const card of paid) {
      const button = append(card.node, "button", "", "show-skill");
      button.type = "button";
      button.setAttribute("aria-label", "查看" + card.name + "的用途、举例和获取方式");
      button.setAttribute("aria-haspopup", "dialog");
      button.append(forward.cloneNode(true));
      button.addEventListener("click", () => preview(card));
    }
    $("map").classList.add("interactive");
    $("closeDetail").addEventListener("click", () => dialog.close());
    dialog.addEventListener("click", event => {
      if (event.target !== dialog) return;
      const b = dialog.getBoundingClientRect();
      if (event.clientX < b.left || event.clientX > b.right || event.clientY < b.top || event.clientY > b.bottom) dialog.close();
    });
  }

  function matches(card, term) {
    if (card.type === "paid" && taskWords.has(term)) return card.task === taskWords.get(term);
    // Exclude the prefix of "scientific" when the journal index is requested.
    return term === "sci" ? /(^|[^a-z])sci(?![a-z])/.test(card.words) : card.words.includes(term);
  }

  const lesson=$("lesson");
  const university=$("universityCourses");
  const lectures=$("csLectures"), work=$("csWork");
  const courseData=JSON.parse($("courseData").textContent);
  const featured=courseData.find(c=>c.code==="CS193T");
  function externalLink(parent,url,text,label,style=""){
    const link=append(parent,"a",text,style);
    link.href=url;
    link.target="_blank";
    link.rel="noopener noreferrer";
    link.setAttribute("aria-label",label+" · "+text);
  }
  // The source can repeat or skip lecture numbers. Links use a one-based
  // position within the course, while readers see the original numbering.
  const lectureId=(course,position)=>course.id+"-"+position;
  function lectureLabel(course,index){
    if(course===featured)return "第 "+(index+1)+" 讲";
    const label=course.lessons[index].label;
    if(label==="＋")return "补充";
    return label+(course.lessons[index-1]?.label===label?" 续":"");
  }
  function courseGuide(parent,course){
    const {audience,first,reason}=course.guide;
    const item=course.lessons[first-1];
    const guide=append(parent,"div","","selection-guide");
    append(guide,"b","适合谁");
    append(guide,"span",audience);
    append(guide,"b","先看");
    const start=append(guide,"div","");
    const label=lectureLabel(course,first-1);
    const number=/^\d+$/.test(label)?"第 "+Number(label)+" 讲":label;
    const link=append(start,"a",number+" · "+item.title);
    link.href="#"+lectureId(course,first);
    append(start,"span",reason);
  }
  function readingLinks(row,parent,item){
    const links=document.createDocumentFragment();
    if(item.summary){
      externalLink(links,item.summary,"速读",item.title,"digest-brief");
    }else{
      const note=append(row,"p","","local-brief");
      append(note,"b","本站速读");
      note.append(item.takeaway);
      note.id=row.id+"-brief";
      note.hidden=true;
      const button=append(links,"button","速读","digest-brief");
      button.type="button";
      button.setAttribute("aria-label",item.title+" · 本站速读");
      button.setAttribute("aria-controls",note.id);
      button.setAttribute("aria-expanded","false");
      button.onclick=()=>{
        note.hidden=!note.hidden;
        button.setAttribute("aria-expanded",String(!note.hidden));
      };
    }
    externalLink(links,item.url,"中文精读",item.title,"digest-reading");
    parent.prepend(links);
  }
  // Match the existing Stanford materials by video, including the guest session.
  courseGuide($("stanfordGuide"),featured);
  externalLink($("stanfordGuide"),featured.url,"在 Digest 看课程目录",featured.code);
  const lectureIndex=[...lectures.querySelectorAll("li")].map((node,i)=>{
    node.querySelector(".lecture-date").id=lectureId(featured,i+1);
    const item=featured.lessons.find(l=>l.youtube===node.querySelector(".play").href);
    if(item)readingLinks(node,node.querySelector(".lecture-links"),item);
    return {node,words:normalize([node.textContent,node.dataset.topics,item?.title,"Lecture "+(i+1),"第"+"一二三四五六七八九"[i]+"讲"].join("|"))};
  });
  const workWords=normalize(work.textContent);
  function courseCard(course,school){
    const node=append($("courseList"),"details","","catalog-course");
    const summary=append(node,"summary","");
    const info=append(summary,"span","","catalog-info");
    const byline=school==="authors"?course.teacher:schools[school]+" · "+course.code;
    append(info,"small",byline+" · "+course.term);
    append(info,"strong",course.title);
    append(info,"span",course.intro);
    append(summary,"span",course.lessons.length+" 讲","catalog-count");
    const details=append(node,"div","","catalog-links");
    append(details,"span",[course.titleEn,school==="authors"?"":course.teacher].filter(Boolean).join(" · "));
    externalLink(details,course.url,"Digest 课程页",course.code);
    append(details,"a","本课直达").href="#"+course.id;
    courseGuide(node,course);
    const list=append(node,"ol","","catalog-lessons");
    return {node,rows:course.lessons.map((item,i)=>{
      const li=append(list,"li","");
      li.id=lectureId(course,i+1);
      const permalink=append(append(li,"span",""),"a",lectureLabel(course,i));
      permalink.href="#"+li.id;
      permalink.setAttribute("aria-label","定位到本讲 · "+item.title);
      append(li,"strong",item.title);
      const links=append(li,"div","");
      readingLinks(li,links,item);
      externalLink(links,item.youtube,"看视频",item.title,"watch");
      const number=item.label==="＋"?"补充":"第"+Number(item.label)+"讲|Lecture "+Number(item.label);
      return {li,words:normalize([item.title,number,item.takeaway].join("|"))};
    })};
  }
  const publicCourses=courseData.map(course=>{
    const key=course.source.toLowerCase();
    const school=Object.hasOwn(schools,key)?key:"authors";
    const {node,rows}=course===featured?{node:lectures.closest(".public-course"),rows:[]}:courseCard(course,school);
    node.id=course.id;
    const words=normalize([course.titleEn,course.title,course.code,course.source,course.teacher,course.term,
      schools[school],school==="authors"?"独立讲师":"高校公开课",school==="hku"?"港大":"",
      "AI 公开课 公开课程 系统课程 视频 YouTube Digest 中文导读",node.textContent,node.dataset.keywords,
      ...(course===featured?lectureIndex.map(l=>l.words):rows.map(r=>r.words))].join("|"));
    return {node,school,words,rows,size:course.lessons.length};
  });
  const freeTab=document.querySelector('#filters a[href="#free"]');
  const publishedFree=cards.some(c=>c.type==="free");
  const unitLinks=[
    /检索|模型|原理/,/设备|电脑|花费/,/搭建|建项目|项目记录|权限/,/制作技能|开源|挑选|试跑/,/综述|review/,/sci|论文|图表|对照/
  ];
  const meta=normalize([lesson.textContent, ...Array.from(lesson.querySelectorAll("a[title]"),a=>a.title),
    "慢老师原创 系统课程 学习路径 智能体课程 科研课程 课件 课程介绍 视频 课时 课程表 报名 开课 学习指南 综述写作 文献综述 大综述 review 论文写作 SCI论文 图表 112节 录播 课程咨询"].join("|"));
  function modules(on){
    $("syllabus").hidden=!on;
    $("unfold").setAttribute("aria-expanded",String(on));
    $("unfold").firstChild.textContent=on?"收起六个模块":"看六个模块";
  }
  const chat=$("wechatDialog");
  function ask(name,course=false){
    $("wechatTitle").textContent="添加慢老师微信";
    $("wechatTip").textContent=course?"申请好友时，请注明“"+name+"”。":"请备注“"+name+"”。";
    $("wechatNote").textContent=course?"课程费用、学习方式和配套资料可直接向慢老师咨询。":"手册需单独购买，知识星球会员可向慢老师咨询专属优惠。";
    chat.showModal();
    chat.scrollTop=0;
  }
  $("unfold").onclick=()=>modules($("syllabus").hidden);
  $("consult").onclick=()=>ask("智能体助力科研课程",true);
  $("askSkills").onclick=()=>ask("手册与技能咨询");
  $("closeWechat").onclick=()=>chat.close();
  chat.onclick=e=>{
    if(e.target!==chat)return;
    const b=chat.getBoundingClientRect();
    if(e.clientX<b.left||e.clientX>b.right||e.clientY<b.top||e.clientY>b.bottom)chat.close();
  };
  for(const button of lesson.querySelectorAll("[data-preview]")){
    button.onclick=()=>preview(paid.find(c=>c.node.dataset.skill===button.dataset.preview));
  }
  function goLesson(number){
    const key="module"+number;
    if(location.hash==="#"+key) choose();
    else location.hash=key;
  }
  function render(selectedCourse){
    freeTab.hidden=!publishedFree&&active!=="free";
    const terms=query.value.trim().split(/\s+/).map(normalize).filter(Boolean);
    const counts={manslow:Number(terms.every(t=>meta.includes(t))),university:0,paid:0,free:0,open:0,project:0,paper:0,patent:0,degree:0};
    for(const key of Object.keys(platforms))counts[key]=0;
    for(const card of cards){
      card.found=terms.every(term=>matches(card,term));
      if(card.found){
        counts[card.type]++;
        if(isOpen(card.type))counts.open++;
        if(card.task)counts[card.task]++;
      }
    }
    const all=active==="all";
    const bothCourses=all||active==="courses";
    const inSchool=Object.hasOwn(schools,active);
    const showPublic=bothCourses||active==="university"||inSchool;
    const overview=all&&!terms.length;
    let visibleCourses=0,visibleLessons=0;
    for(const course of publicCourses){
      const found=terms.every(t=>course.words.includes(t));
      if(found)counts.university++;
      const visible=found&&showPublic&&(!inSchool||course.school===active);
      if(visible){visibleCourses++;visibleLessons+=course.size}
      course.node.hidden=!visible||(overview&&course.rows.length>0);
      if(course.rows.length){
        let matched=false;
        for(const row of course.rows){
          const hit=visible&&terms.some(t=>t.length>1&&t!=="ai"&&row.words.includes(t));
          row.li.classList.toggle("matched",hit);
          if(hit)matched=true;
        }
        course.node.open=visible&&(course===selectedCourse||matched);
      }
    }
    counts.course=counts.manslow+counts.university;
    university.hidden=!visibleCourses;
    $("browseCourses").hidden=!overview;
    $("schools").hidden=overview||!!terms.length;
    $("courseTotal").textContent=(terms.length?"匹配 ":"已收录 ")+visibleCourses+" 门 · "+visibleLessons+" 讲";
    const showFeatured=!lectures.closest(".public-course").hidden;
    const findLecture=terms.length && showFeatured && lectureIndex.find(item=>terms.some(t=>item.words.includes(t)));
    if(terms.length){
      lectures.open=!!findLecture;
      work.open=showFeatured && !findLecture && terms.some(t=>workWords.includes(t));
    }
    $("filters").classList.toggle("with-courses",showPublic||active==="manslow");
    const own=all||active==="paid"||!!tasks[active];
    const showFree=all||active==="free";
    const open=isOpen(active)||(all&&terms.length>0);
    const hasLesson=(bothCourses||active==="manslow")&&counts.manslow>0;
    let shown=Number(hasLesson)+visibleCourses;
    lesson.hidden=!hasLesson;
    for(const card of cards){
      const show=card.found&&((own&&card.type==="paid"&&(!tasks[active]||card.task===tasks[active]))||
       (open&&isOpen(card.type)&&(all||active==="open"||card.type===active))||
       (showFree&&card.type==="free"));
      card.node.hidden=!show;
      if(show)shown++;
    }
    for(const group of document.querySelectorAll(".open-group, .track"))group.hidden=!group.querySelector("article:not([hidden])");
    for(const badge of document.querySelectorAll("[data-count]"))badge.textContent=counts[badge.dataset.count];
    $("map").classList.toggle("filtered",!!terms.length||!!tasks[active]);
    $("map").classList.toggle("one",!!tasks[active]&&counts[tasks[active]]===1);
    $("paidTools").hidden=!own||(all&&!!terms.length&&!counts.paid);
    $("paidList").hidden=!own||!document.querySelector("#paidList article:not([hidden])");
    $("mobilePlatforms").hidden=!isOpen(active);
    $("external").classList.toggle("selected-source",isOpen(active));
    for(const a of document.querySelectorAll("#filters a,#tasks a,#mobilePlatforms a,#schools a")){
      const on=a.hash==="#"+active || (a.hash==="#university"&&(a.closest("#schools")?active==="courses":inSchool)) ||
        (a.hash==="#paid"&&((a.closest("#tasks")&&all)||(a.closest("#prices")&&!!tasks[active])));
      if(on)a.setAttribute("aria-current","true");else a.removeAttribute("aria-current");
    }
    $("freeList").hidden=!showFree||(!counts.free&&(all||!!terms.length));
    $("downloads").hidden=!$("downloads").querySelector("article:not([hidden])");
    $("emptyFree").hidden=publishedFree||!!terms.length;
    $("openList").hidden=!open||!document.querySelector("#openList article:not([hidden])");
    $("openTitle").hidden=$("openList").hidden;
    $("clear").hidden=!query.value;
    $("searchBox").querySelector("kbd").hidden=!!query.value;
    $("noResults").hidden=!!shown||(active==="free"&&!terms.length);
    const counter=$("counter");
    counter.replaceChildren();
    if(terms.length){
      append(counter,"span","找到 "+shown+" 项");
      if(findLecture){
        const row=findLecture.node;
        const jump=append(counter,"a","斯坦福 · "+row.querySelector(".lecture-date a").textContent);
        jump.href="#"+row.id;
      }else if(work.open&&!university.hidden){
        append(counter,"a","斯坦福 · 作业与项目").href="#cs193t-work";
      }
      if(hasLesson){
        const idx=unitLinks.findIndex(re=>terms.some(t=>re.test(t)));
        if(idx!==-1){
          const label=lesson.querySelectorAll("li b")[idx].textContent;
          const link=append(counter,"a","第 "+(idx+1)+" 模块 · "+label);
          link.href="#module"+(idx+1);
        }
      }
      if(!all){
        const more=append(counter,"a","查找全部分类");more.href="#all";
      }
    }
  }
  function choose(){
    if(chat.open)chat.close();
    if(dialog.open)dialog.close();
    const mod=location.hash.match(/^#module([1-6])$/);
    const session=location.hash.match(/^#(?:stanford-)?cs193t-([1-9]|work)$/);
    const practice=session?.[1]==="work";
    const anchor=$(location.hash.slice(1));
    const linkedSkill=anchor?.closest("#openList article[data-platform], #paidList article[data-skill]");
    const linkedLecture=anchor?.matches(".catalog-lessons > li")?anchor:null;
    const courseNode=linkedLecture?.closest(".catalog-course")||anchor;
    const linkedCourse=publicCourses.find(c=>c.node===courseNode);
    if(mod||session||linkedSkill||linkedCourse)query.value="";
    active=mod?"manslow":session||linkedCourse?"university":linkedSkill?(linkedSkill.dataset.platform||"paid"):current();
    lectures.open=!!session&&!practice||linkedCourse?.node===lectures.closest(".public-course");
    work.open=practice;
    modules(active==="manslow");
    for(const li of lesson.querySelectorAll("li"))li.classList.remove("highlight");
    lectureIndex.forEach(({node},i)=>node.classList.toggle("linked",String(i+1)===session?.[1]));
    render(linkedCourse);
    if(linkedSkill){
      linkedSkill.tabIndex=-1;
      linkedSkill.focus({preventScroll:true});
      linkedSkill.scrollIntoView({block:"center"});
    }else if(linkedCourse){
      const target=linkedLecture||linkedCourse.node;
      target.tabIndex=-1;
      target.focus({preventScroll:true});
      target.scrollIntoView({block:linkedLecture?"center":"start"});
    }else if(session){
      const target=practice?work:lectureIndex[Number(session[1])-1].node;
      target.tabIndex=-1;
      target.focus({preventScroll:true});
      target.scrollIntoView({block:practice?"start":"center"});
    }else if(mod&&!lesson.hidden){
      const li=lesson.querySelectorAll("li")[Number(mod[1])-1];
      li.classList.add("highlight");
      li.tabIndex=-1;li.focus({preventScroll:true});
      li.scrollIntoView({block:"center"});
    }else if($("library").getBoundingClientRect().top< -16)$("library").scrollIntoView({block:"start"});
  }
  window.addEventListener("hashchange",choose);
  document.addEventListener("click",e=>{
    const a=e.target.closest('a[href^="#"]');
    if(!a||a.classList.contains("skip"))return;
    if(a.closest("#filters,#schools,#syllabus"))query.value="";
    if(a.hash===location.hash)choose();
  });
  document.querySelector(".skip").onclick=e=>{e.preventDefault();$("library").focus();$("library").scrollIntoView()};
  query.oninput=()=>{
    if(!query.value){choose();return;}
    active="all";modules(false);render()
  };
  window.addEventListener("keydown",e=>{
    if(chat.open||dialog.open||e.isComposing||e.altKey||e.metaKey||e.ctrlKey)return;
    if(e.key==="/"&&document.activeElement!==query){e.preventDefault();query.focus();query.select()}
  });
  for(const b of [$("reset"),$("clear")])b.onclick=()=>{query.value="";choose();query.focus()};
  for(const title of document.querySelectorAll(".fallback"))title.hidden=true;
  $("filters").hidden=$("tasks").hidden=$("searchBox").hidden=false;
  choose();

})();
