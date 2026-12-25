/* Pass a live query only to the same-origin reading page, never to the server or history. */
(()=>{
  "use strict";
  const search=document.querySelector("[data-study-search]");
  if(!search)return;
  const css=new URL("study-links.css?v=20261225d",document.currentScript.src).href;
  if(new URLSearchParams(location.search).get("view")==="mobile"){
    for(const a of document.querySelectorAll(".study-portal a,.study-nav a")){
      const u=new URL(a.href);
      u.searchParams.set("view","mobile");
      a.href=u.href;
    }
  }
  function input(){
    const hub=document.getElementById("projectHub");
    if(hub&&!hub.hidden&&hub.shadowRoot)return hub.shadowRoot.querySelector("input[type=search]");
    const field=document.getElementById(search.dataset.studySearch);
    return field?.getClientRects().length?field:null;
  }
  const activate=e=>{
    const q=input()?.value.trim();
    if(!q||e.altKey||e.ctrlKey||e.metaKey||e.shiftKey||location.protocol==="file:")return;
    if(typeof HTMLDialogElement==="undefined"||new URL(search.href).origin!==location.origin)return;
    e.preventDefault();
    if(!Array.from(document.styleSheets).some(s=>s.href===css)){
      const link=document.createElement("link");link.rel="stylesheet";link.href=css;document.head.append(link);
    }
    const dialog=document.createElement("dialog");
    dialog.className="study-pop";dialog.setAttribute("aria-label","全站搜索");
    const back=document.createElement("button");
    back.className="study-return";back.type="button";back.textContent="返回当前栏目";
    const cross=document.createElement("span");cross.textContent="×";cross.setAttribute("aria-hidden","true");back.append(cross);
    const frame=document.createElement("iframe");
    frame.title="全站搜索结果";frame.src=search.href;
    frame.addEventListener("load",()=>{
      const doc=frame.contentDocument;
      const box=doc?.getElementById("siteQuery");
      if(!box){dialog.close(); location.assign(search.href);return}
      box.value=q;box.dispatchEvent(new Event("input",{bubbles:true}));box.focus();
    },{once:true});
    back.onclick=()=>dialog.close();
    dialog.addEventListener("close",()=>dialog.remove(),{once:true});
    dialog.append(back,frame);
    document.body.append(dialog);
    dialog.showModal();
  };
  search.addEventListener("click",activate);
  document.addEventListener("keydown",e=>{
    if(e.key==="Enter"&&!e.isComposing&&!e.defaultPrevented&&e.composedPath()[0]===input())activate(e);
  });
})();
