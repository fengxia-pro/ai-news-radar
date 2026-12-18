/* Bookmarks never leave the device unless the reader explicitly exports a file. */
((root)=>{
  "use strict";
  const MAX_BYTES=5*1024*1024, MAX_ROWS=5000, format="ai-news-radar/saved/1";
  const fields=("id url site_id title title_zh title_en title_original site_name source journal summary application boundary article_type task author "+
    "published_at first_seen_at published_date date_label issue guide lang reader scene question doi group date retained_at").split(" ");
  function portable(x) {
    if (!x || typeof x!=="object" || Array.isArray(x) || !RadarReader.link(x.url)) return null;
    const v={};
    for(const name of fields) {
      const raw=x[name];
      if(name==="issue"&&Number.isInteger(raw)&&raw>0){v.issue=raw;continue;}
      if(typeof raw==="string"&&raw.length<=12000) v[name]=raw;
    }
    if(!v.url || !(v.title_zh||v.title||"").trim()) return null;
    return v;
  }
  function pack(rows) {
    const items=rows.map(portable);
    if(items.includes(null)||items.length>MAX_ROWS) throw Error("部分收藏缺少有效标题或链接，原收藏仍保留。");
    const file=new Blob([JSON.stringify({format,exported_at:new Date().toISOString(),items},null,2)],{type:"application/json"});
    if(file.size>MAX_BYTES)throw Error("文件超过 5 MB，请先整理收藏。");
    return file;
  }
  function merge(data, existing, key) {
    if (data?.format!==format || !Array.isArray(data.items)||data.items.length>MAX_ROWS) throw Error("请选择本网站导出的收藏文件。");
    const keys=new Set(existing.map(key));
    const rows=[];
    let invalid=0,duplicates=0;
    for (const raw of data.items) {
      const item=portable(raw);
      if (!item) {invalid++;continue;}
      const id=key(item);
      if(keys.has(id)){duplicates++;continue;}
      keys.add(id); rows.push(item);
    }
    return {rows,duplicates,invalid};
  }
  // Same publisher, ID, URL and exact original title are all required. Only project the title.
  function headlines(rows) {
    const index=new Map();
    for(const x of rows){
      if(!x?.id || !x.site_id || !x.url || !x.title || x.title!==x.title_en ||
         typeof x.title_zh!=="string" || !/[\u3400-\u9fff]/.test(x.title_zh))continue;
      index.set(x.id,index.has(x.id)?null:
        {site_id:x.site_id,url:x.url,title:x.title,title_zh:x.title_zh});
    }
    return entry=>{
      const match=index.get(entry.id);
      if(!match || entry.url!==match.url || entry.site_id!==match.site_id || entry.title!==match.title)return entry;
      return {...entry,title_en:match.title,title_zh:match.title_zh};
    };
  }
  function display(visible) {
    document.querySelector("#savedTools").hidden=!visible;
    document.querySelector("#saveExport").disabled=!saved.length;
  }
  function setup() {
    const notice=document.querySelector("#notice");
    const input=document.querySelector("#savedFile");
    document.querySelector("#saveExport").onclick=()=>{
      try {
        const file=pack(saved);
        const a=document.createElement("a");
        a.href=URL.createObjectURL(file);
        a.download="科研雷达-收藏-"+new Date().toISOString().slice(0,10)+".json";
        document.body.append(a);a.click();a.remove();
        setTimeout(()=>URL.revokeObjectURL(a.href),60000);
        notice.textContent="已生成 "+saved.length+" 条收藏的备份。请将文件保存到自己的设备。";
      } catch(e){notice.textContent=e.message||"导出失败，请稍后重试。";}
    };
    document.querySelector("#saveImport").onclick=()=>input.click();
    input.onchange=async()=>{
      const file=input.files[0];input.value="";
      if (!file) return;
      if(file.size>MAX_BYTES){notice.textContent="只支持 5 MB 以内的收藏备份。";return;}
      try {
        const obj=JSON.parse((await file.text()).replace(/^\uFEFF/,""));
        if(tab!==6) return;
        const {rows,duplicates,invalid}=merge(obj,saved,key);
        const note="重复 "+duplicates+" 条，无效 "+invalid+" 条。";
        if(!rows.length){notice.textContent="没有新增收藏。"+note;return;}
        if(!confirm("将新增 "+rows.length+" 条收藏，保留现有内容。"+note+"确认导入吗？"))return;
        const next=[...rows,...saved];
        try {localStorage.setItem("radarSaved",JSON.stringify(next));}
        catch {notice.textContent="设备空间不足或浏览器禁止保存，原有收藏未改动。";return;}
        saved=next;
        document.querySelector("#query").value="";
        limit=15;items=savedItems();draw();display(true);
        notice.textContent="已合并 "+rows.length+" 条收藏。"+note;
      } catch {notice.textContent="无法读取该文件。请选择本站导出的 JSON 收藏备份，原有收藏未改动。";}
    };
  }
  root.RadarSaved=Object.freeze({setup,display,merge,pack,portable,headlines});
})(globalThis);
