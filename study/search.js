/* Public index only. Terms stay in this page. */
((root)=>{
  "use strict";
  const normalize=s=>String(s||"").normalize("NFKC").toLowerCase().replace(/[\s·‐‑–—_-]+/g,"");
  const compact=node=>node?.textContent.trim().replace(/\s+/g," ")||"";
  function destinations(url){
    if(typeof url!=="string"||/[\x00-\x20\\]/.test(url))return false;
    if(/^(?:\.\.\/(?:app\/|index\.html|free-skills\/|study\/|teaching\/|careers\/|awards\/|journals\/)|#)/.test(url)){
      return !url.slice(3).includes("../");
    }
    try{
      const target=new URL(url);
      return /^https:\/\//i.test(url)&&!!target.hostname&&!target.username&&!target.password;
    }catch{return false}
  }
  function courses(html){
    const doc=new DOMParser().parseFromString(html,"text/html");
    const rows=[],table=JSON.parse(doc.getElementById("courseData").textContent);
    const add=(group,title,summary,keywords,source,id)=>{
      if(!/^[a-z\d-]+$/.test(id))return;
      rows.push({group,title,summary,keywords,source,url:"../free-skills/index.html?v=20261225d#"+id});
    };
    const schools={Stanford:"斯坦福大学",HKU:"香港大学 港大",CMU:"卡内基梅隆大学",Princeton:"普林斯顿大学"};
    for(const item of table){
      const school=schools[item.source]||item.source;
      const source=school.split(" ")[0]+(schools[item.source]?" · "+item.code:"")+" · "+item.term;
      const words=[item.titleEn,item.code,item.source,school,item.teacher,item.guide?.audience,item.guide?.reason,
        schools[item.source]?"高校公开课":"独立讲师"].join(" ");
      add("AI 公开课",item.title,item.intro,words,source+" · 收录 "+item.lessons.length+" 讲",item.id);
      item.lessons.forEach((l,i)=>{
        const number=i+1;
        const cs=item.code==="CS193T"?doc.getElementById("cs193t-"+number):null;
        const label=cs?"第 "+number+" 讲":l.label==="＋"?"补充课":"第 "+Number(l.label)+" 讲"+
          (item.lessons[i-1]?.label===l.label?"（续）":"");
        add("课程讲次",compact(cs?.querySelector("h3"))||l.title,
          compact(cs?.querySelector("p"))||l.takeaway||item.title+" · 速读、中文精读、原视频",
          [words,cs?.dataset.topics,l.title,item.title,label].join(" "),source+" · "+label,
          cs?cs.id:item.id+"-"+number);
      });
    }
    for(const [i,node] of doc.querySelectorAll("#syllabus li").entries()){
      add("慢老师课程",compact(node.querySelector("b")),compact(node.querySelector("p")),
        "智能体助力科研 科研课程 系统课程","智能体助力科研 · 第 "+(i+1)+" 模块","module"+(i+1));
    }
    for(const node of doc.querySelectorAll("#paidList article,#openList article")){
      const label={github:"GitHub",clawhub:"ClawHub",skool:"Skool"}[node.dataset.platform];
      add(label?"开源精选":"付费手册与技能",compact(node.querySelector("h3")),compact(node.querySelector("p:not(.pitch)")),
        [node.dataset.keywords,compact(node),node.dataset.kind].join(" "),label||"付费 · "+node.dataset.format,node.id);
    }
    return rows;
  }
  function curated(topics,daily){
    const rows=topics.map(t=>({group:"科研专题",title:t.title,summary:t.intro,source:t.name,
      keywords:[t.task,t.example,t.check,...t.rows,...t.links.flatMap(l=>l.slice(0,3))].join(" "),url:"#topics/"+t.id}));
    for(const key of ["items","weekly","journals"]){
      for(const [i,card] of (daily?.[key]||[]).entries()){
        rows.push({group:"AI 科研日报",source:[card.source,card.tag,card.date].filter(Boolean).join(" · "),
          title:card.title,summary:card.summary,keywords:[card.action,card.original,card.basis].join(" "),
          url:"#daily/"+key+"-"+i});
      }
    }
    return rows;
  }
  function index(rows){
    const seen=new Set(),out=[];
    for(const item of rows){
      if(!item?.title||!item.group||!destinations(item.url))continue;
      const key=item.url+"|"+item.group+"|"+item.title;
      if(seen.has(key))continue;
      seen.add(key);
      out.push({item,fields:[item.title,item.source,item.summary,item.keywords,item.group].map(normalize)});
    }
    return out;
  }
  function lookup(data,query){
    const terms=Array.from(new Set(query.trim().split(/\s+/).map(normalize).filter(Boolean)));
    if(!terms.length)return [];
    const hits=[];
    for(const {item,fields} of data){
      let score=0;
      for(const t of terms){
        let f=fields.findIndex(v=>v.includes(t));
        if(f!==-1&&(t==="nature"||t==="science")){
          // Keep English word boundaries even though normal searches also match across spaces.
          const word=t==="nature"?/(?:^|[^a-z])nature(?![a-z])/i:/(?:^|[^a-z])science(?![a-z])/i;
          f=[item.title,item.source,item.summary,item.keywords,item.group].findIndex(v=>word.test(String(v||"").normalize("NFKC")));
          if(f!==-1&&fields[1].startsWith(t+"第")&&item.group==="正刊选读")score+=180;
          else if(f!==-1&&fields[1].startsWith(t)&&item.group==="AI 科研日报")score+=110;
          else if(f!==-1&&item.url==="#topics/journals")score+=70;
        }
        if(f===-1){score=0;break}
        score+=fields[f]===t?[100,36,20,8,5][f]:[50,22,14,6,4][f];
      }
      if(score)hits.push({item,score});
    }
    return hits.sort((a,b)=>b.score-a.score).map(h=>h.item);
  }
  const api={courses,curated,index,lookup,destinations};
  if(typeof module!=="undefined"&&module.exports)module.exports=api;
  else root.StudySearch=api;
})(globalThis);
