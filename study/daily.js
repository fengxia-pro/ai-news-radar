/* Read only the public snapshots. No requests, generated claims or reader history. */
((root) => {
  "use strict";
  const node = typeof module !== "undefined" && module.exports;
  const related = node ? require("../assets/related-search.js") : root.RadarRelated;
  const day = 86400000;
  const text = value => typeof value === "string" ? value.replace(/\s+/g," ").trim() : "";
  const calendar = zone => new Intl.DateTimeFormat("sv-SE",{timeZone:zone}).format;
  const beijing = calendar("Asia/Shanghai"), newYork = calendar("America/New_York");
  function validDate(s) {
    return typeof s === "string" && /^\d{4}-\d\d-\d\d$/.test(s) &&
      Number.isFinite(Date.parse(s)) && new Date(s).toISOString().slice(0,10) === s;
  }
  function stamp(s) {
    return typeof s === "string" && validDate(s.slice(0,10)) &&
      /^.{10}T(?:[01]\d|2[0-3]):[0-5]\d(?::[0-5]\d(?:\.\d+)?)?(?:Z|[+-]\d\d:\d\d)$/.test(s)
      ? Date.parse(s) : NaN;
  }
  function publicLink(value) {
    if (typeof value !== "string" || !/^https:\/\/[^/]/i.test(value) || /[\x00-\x20\\]/.test(value)) return null;
    try {
      const u = new URL(value);
      if (u.username || u.password || u.port || !u.hostname.includes(".") ||
          [...u.searchParams.keys()].some(k=>/token|api[_-]?key|secret|signature|password/i.test(k))) return null;
      return u;
    } catch { return null; }
  }
  const key = u => u.hostname.replace(/^www\./,"") + u.pathname.replace(/\/$/,"");
  const titleKey = s => s.normalize("NFKC").toLowerCase().replace(/[^\p{L}\p{N}]+/gu,"");

  // These are reading questions and exercises for a task, never a summary of
  // unseen source text. Mere mentions of AI, research or a model do not qualify.
  const tasks = [
    {
      tag:"引文核查", match:/参考文献|虚构引文|引用.{0,16}(?:不存在|虚构|论文|核对)|\b(?:citations?|bibliograph\w*|fabricated references)\b/i,
      summary:"论文交稿前，怎样发现题名写错、文章查不到或引文不支持结论的情况？",
      action:"挑一句最关键的判断，用题名和作者找到原文，把支持它的原句和页码记在旁边。",
      boundary:"一次检索没找到，先记为待核。换用作者、年份和期刊再查一次。"
    },
    {
      tag:"文献筛选", match:/文献(?:检索|综述|筛选|管理|阅读|去重)|系统综述|论文检索|预印本|学术搜索|literature (?:search|review|screening)|systematic review|\b(?:zotero|pubmed|preprints?)\b/i,
      summary:"做综述时，怎样看出检索漏了什么、哪些文章说的是同一项研究？",
      action:"从手头选三篇应当能检出的论文，记录哪些查到了，并把预印本和正式版本放在一起核对。",
      boundary:"只凭题名相似，无法判断两篇研究能否合并。还要比对样本、时间和方法。"
    },
    {
      tag:"资料溯源", match:/检索增强生成|原文定位|文献问答|引文溯源|证据溯源|资料溯源|检索偏差|\bNotebookLM\b|retrieval.augmented generation|search smuggling/i,
      summary:"给 AI 一组文献后，它有可能只挑支持某个判断的段落吗？",
      action:"准备两篇结论不一致的公开论文，让 AI 分别列出支持和反对的原句，再按页码核对。",
      boundary:"核对引用片段的前后文，尤其留意被省去的实验条件和作者的限制说明。"
    },
    {
      tag:"论文数据核查", match:/随机数.{0,14}论文|论文.{0,12}(?:随机数|欺诈|数据造假|数据异常|可疑数据)|(?:筛查|标记|识别).{0,14}可疑.{0,10}论文|\bflag\w*\b.{0,60}\b(?:research papers|suspicious studies)\b/i,
      summary:"读到一篇被标记的论文，怎样区分需要复查的线索和已经证实的错误？",
      action:"先查原始图表、数据说明和期刊更正记录，分开记下筛查工具的提示与作者或期刊已经确认的事实。",
      boundary:"自动标记只能帮助选择核对对象。单凭标记无法认定数据造假。"
    },
    {
      tag:"数据与复现", match:/实验设计|数据分析|数据清洗|分析代码|科研编程|复现实验|结果复现|统计检验|图表提取|科研绘图|数据泄漏|reproducib|data (?:analysis|cleaning|extraction|leakage)|scientific computing/i,
      summary:"用 AI 处理实验数据时，哪一步会改变图里的数值？",
      action:"拿一份可公开的小样表，先独立算出一个结果，再对照 AI 生成的表格和图。",
      boundary:"逐项核对单位、缺失值和样本数。图画得清楚也可能用错了数据。"
    },
    {
      tag:"写作与审稿", match:/同行评[议审]|审稿人|论文(?:写作|翻译|润色|署名|撤稿)|学术(?:写作|不端|诚信)|研究诚信|peer.review|academic writing|research integrity|paper mills?/i,
      summary:"改稿时，哪些词一变就会改变证据能支持的结论？",
      action:"把一段公开论文的原句和改写句并排，圈出比较对象、限定词和因果动词。",
      boundary:"核对文章类型、适用范围和期刊原始说明，个别作者的做法不能代替期刊要求。"
    },
    {
      tag:"项目申请", match:/科研资助|课题申报|资助申请|基金申请|研究经费|research grants?|grant (?:applications?|applicants?|proposals?)/i,
      summary:"申请研究资助前，哪些条件需要提前和合作者确认？",
      action:"找到资助方发布的原始说明，标出适用对象、申请期限和成果使用条件。",
      boundary:"媒体摘要可能省略适用范围。提交前请依照当期正式文件核实。"
    },
    {
      tag:"原始材料辨读", match:/研究(?:人员|团队).{0,12}(?:AI|人工智能).{0,8}(?:辨认|解读|识别|转录)|古籍识别|手稿转录|transcrib\w* (?:archives?|manuscripts?)/i,
      summary:"AI 读出的一段文字，哪些地方最需要人回到原件确认？",
      action:"取一页公开扫描件，把数字、符号和模糊字逐个对到原图，保留无法辨认的标记。",
      boundary:"先查原研究用什么材料做了验证，再判断这套方法是否适合自己的记录。"
    },
    {
      tag:"科研分工", match:/AI (?:for science|in scientific research)|科学家.{0,10}(?:使用|用上|如何用) ?AI|AI.{0,10}帮助科学家|科研人员.{0,8}用(?:上)? ?AI|(?:scientists|researchers).{0,18}(?:use|using) AI\b/i,
      summary:"同行把研究中的哪一步交给了 AI，又怎样检验它的工作？",
      action:"在自己的研究流程里找一项可复核的工作，写清输入、输出和一条独立复核的方法。",
      boundary:"先看原文描述的是个案、问卷还是对照实验，再判断结论可以推广到哪里。"
    },
    {
      tag:"智能体协作", match:/跨项目(?:消息|互发|通信|协作)|智能体.{0,10}(?:预算|权限隔离|任务交接)|科研智能体|research agents?|agent(?:ic|s)?.{0,20}(?:budget|permissions?|handoff)/i,
      summary:"把科研任务交给多个智能体时，怎样及时发现它们越过了任务范围？",
      action:"用一份公开样例试跑，事先写下可以读取的文件、允许的花费和需要停下确认的步骤。",
      boundary:"先查清支持的版本、权限和限制，试用时避开未公开的论文、审稿材料与数据。"
    }
  ];
  const academic = /^(?:www\.)?(?:nature\.com|science\.org|arxiv\.org|doi\.org|pnas\.org|acm\.org|ieee\.org)$/;
  function headlines(news,brief,end,seen,notices) {
    const featured = new Set();
    if (brief && (!Array.isArray(brief.items) || stamp(brief.generated_at)!==end))
      notices.push("资讯与简报的采集批次不一致，本次只按资讯选取线索。");
    else for (const story of brief?.items || []) {
      const u=publicLink(story?.primary_url || story?.url);
      if (u) featured.add(key(u));
    }
    const candidates=[];
    const months=new Set([beijing(end),beijing(end-day),new Date(end-day).toISOString()].map(d=>d.slice(0,7)));
    for (const item of news.items) {
      const time=stamp(item?.published_at);
      if (!Number.isFinite(time) || time<end-day || time>end || item.retained_at || item.ai_is_related===false) continue;
      const url=publicLink(item.url), title=text(item.title_zh)||text(item.title);
      if (!url || !title || title.length>140 || !text(item.source || item.site_name) ||
          /^(?:www\.)?(?:techmeme\.com|news\.ycombinator\.com|reddit\.com|t\.co|x\.com)$/.test(url.hostname)) continue;
      // A recent forum submission can link an old article. Exclude dated
      // archive links outside the issue window, even with a fresh feed stamp.
      const month=url.pathname.match(/\/(20\d\d)[/-](0[1-9]|1[012])(?:[/-]|$)/);
      if (month && !months.has(month[1]+"-"+month[2])) continue;
      const task=tasks.find(t=>t.match.test(title+" "+text(item.title)));
      if (!task) continue;
      const score=(academic.test(url.hostname)?8:0)+(item.source_tier==="official" || item.site_id==="official_ai"?4:0)+
        (featured.has(key(url))?2:0)+(item.source_tier==="discussion"?0:1);
      candidates.push({task,title,url,time,score,item});
    }
    const tags=new Set(),titles=new Set(),cards=[];
    candidates.sort((a,b)=>b.score-a.score || b.time-a.time);
    for (const {task,title,url,time,item} of candidates) {
      const k=key(url), normalized=titleKey(title);
      if (seen.has(k) || titles.has(normalized) || tags.has(task.tag)) continue;
      seen.add(k); titles.add(normalized); tags.add(task.tag);
      const source=text(item.source)||text(item.site_name);
      cards.push({id:"news-"+(text(item.id)||k),title,original:text(item.title_original)||text(item.title),
        source:source==="www.nature.com"?"Nature":source==="www.science.org"?"Science":source,
        date:beijing(time),url:url.href,
        tag:task.tag,summary:task.summary,action:task.action,boundary:task.boundary,
        basis:"依据来源标题筛选。日期取自资讯源，原文可能更早。问题和练习由本站提供，具体结论请回原文核对。"});
      if (cards.length===4) break;
    }
    return cards;
  }

  function practices(weekly,now,seen,notices) {
    if (!Array.isArray(weekly?.items)) {
      notices.push("科研实践周选暂时无法读取。");
      return [];
    }
    const today=newYork(now);
    const recent=d=>validDate(d) && d<=today && Date.parse(today)-Date.parse(d)<7*day;
    if (!recent(weekly.reviewed_at)) {
      notices.push("科研实践周选的核查日期已过期或待确认。");
      return [];
    }
    const result=[],tags=new Set();
    const rows=weekly.items.filter(x=>x?.reviewed===true && recent(x.published_date) && x.published_date<=weekly.reviewed_at);
    rows.sort((a,b)=>b.published_date.localeCompare(a.published_date)||(a.priority??100)-(b.priority??100));
    for (const row of rows) {
      const url=publicLink(row.url), tag=text(row.task);
      if (!url || !/^(?:www\.)?(?:nature\.com|science\.org)$/.test(url.host) ||
          seen.has(key(url)) || tags.has(tag) || ![tag,row.journal,row.title_zh,row.summary,row.application,row.boundary,row.evidence_level].every(text)) continue;
      seen.add(key(url)); tags.add(tag);
      result.push({id:"weekly-"+(text(row.id)||key(url)),title:text(row.title_zh),original:text(row.title),
        source:text(row.journal),date:row.published_date,url:url.href,tag,
        summary:text(row.summary),action:text(row.application),boundary:text(row.boundary),basis:text(row.evidence_level)});
      if (result.length===2) break;
    }
    if (!result.length) notices.push("近七个纽约自然日暂无可选的已核实科研实践。");
    return result;
  }

  function issuePicks(journals,now,seen,notices) {
    if (!Array.isArray(journals?.items) || !related?.currentIssues) {
      notices.push("正刊目录暂时无法核实。");
      return [];
    }
    const batch=related.currentIssues({...journals,items:journals.items.filter(Boolean)},now);
    const picks=[];
    for (const journal of ["Nature","Science"]) {
      const issue=batch.issues[journal];
      if (!issue) {
        notices.push(journal+" 卷期信息不完整或距上次核对已超过 36 小时。");
        continue;
      }
      const eligible=[];
      for (const row of batch.items) {
        if (row.journal!==journal || row.published_date>beijing(now) || row.type==="更正" ||
            ![row.title,row.title_zh,row.summary,row.reader_note,row.basis,row.doi].every(text)) continue;
        const expected=journal==="Nature" ? "https://www.nature.com/articles/"+row.doi.split("/")[1] : "https://www.science.org/doi/"+row.doi;
        if (!(journal==="Nature"?/^10\.1038\/[a-z0-9.-]+$/i:/^10\.1126\/science\.[a-z0-9]+$/i).test(row.doi) ||
            expected!==row.url || seen.has(key(new URL(expected)))) continue;
        const topic=text(row.title_zh)+" "+text(row.title);
        if (!/\bAI\b|人工智能|机器学习|大模型|智能体|深度学习|machine learning|artificial intelligence/i.test(topic)) continue;
        const score=Number(/(?:分析|写作|代码|推理|候选|实验|核查|投稿|论文|研究方法|材料)/.test(row.title_zh));
        eligible.push({row,score});
      }
      const row=eligible.sort((a,b)=>b.score-a.score||b.row.published_date.localeCompare(a.row.published_date))[0]?.row;
      if (!row) continue;
      seen.add(key(new URL(row.url)));
      picks.push({id:"issue-"+(text(row.id)||row.doi),title:text(row.title_zh),original:text(row.title),source:journal,
        date:row.published_date,url:row.url,tag:issue.volume+" 卷 "+issue.issue+" 期 · "+text(row.type),
        summary:text(row.summary),action:text(row.reader_note),boundary:"刊期为 "+issue.date+"，请区分在线发表日和刊期。",basis:text(row.basis)});
    }
    if (!picks.length && Object.keys(batch.issues).length) notices.push("已核对的正刊中暂无带导读的 AI 选读。");
    return picks;
  }

  function build({news,brief,weekly,journals,now=Date.now()}={}) {
    const notices=[],seen=new Set();
    const end=stamp(news?.generated_at), time=Number(now);
    const valid=Number.isFinite(time) && Number.isFinite(end) && end<=time+300000;
    const date=valid?beijing(end):"";
    const result={date,generatedAt:valid?news.generated_at:"",summary:"",status:"unavailable",notices,items:[],weekly:[],journals:[]};
    if (!Number.isFinite(time)) {
      result.summary="当前时间无法确认，请核对设备日期。";
      return result;
    }
    // Prefer the richer reviewed cards to a second mention of the same URL.
    result.weekly=practices(weekly,time,seen,notices);
    result.journals=issuePicks(journals,time,seen,notices);
    if (!valid || !Array.isArray(news.items) || (news.window_hours!=null && news.window_hours!==24)) {
      result.summary="资讯或采集时间暂时无法核实，请稍后再看。";
    } else if (time-end>day) {
      result.status="stale";
      result.summary="上次采集在 "+date+"，已超过 24 小时，等待下一批资讯。";
    } else {
      result.items=headlines(news,brief,end,seen,notices);
      result.status=result.items.length?"ok":"empty";
      result.summary=result.items.length
        ? "从本批 "+news.items.length+" 条资讯中选出 "+result.items.length+" 条，涉及"+result.items.map(x=>x.tag).join("、")+"。"
        : "本批资讯中暂无适合科研工作的新增线索。";
    }
    return result;
  }
  if (node) module.exports={build};
  else root.RadarDaily=Object.freeze({build});
})(globalThis);
