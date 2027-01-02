(() => {
  "use strict";
  const links = [...document.querySelectorAll("nav a, .shelf a")];
  const shelf = document.querySelector(".shelf");
  const stories = document.querySelectorAll("article");
  const mobile = new URLSearchParams(location.search).get("view") === "mobile";
  if (mobile) {
    for (const link of document.querySelectorAll("[data-home]")) {
      link.href = "../app/" + link.hash;
    }
  }

  function show() {
    const chosen = links.find(link => link.hash === location.hash) || links[0];
    const reading = [...shelf.querySelectorAll("a")].some(book => book.hash === chosen.hash);
    shelf.hidden = !reading;
    for (const link of links) {
      const active = shelf.contains(link)
        ? reading && link.hash === chosen.hash
        : link === (reading ? links[0] : chosen);
      if (active) link.setAttribute("aria-current", "page");
      else link.removeAttribute("aria-current");
    }
    for (const story of stories) story.hidden = story.id !== "note-" + chosen.hash.slice(1);
  }

  for (const link of links) {
    link.addEventListener("click", event => {
      if (event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
      event.preventDefault();
      if (location.hash !== link.hash) history.pushState(null, "", link.hash);
      show();
      window.scrollTo(0, 0);
    });
  }
  window.addEventListener("popstate", show);
  window.addEventListener("hashchange", show);
  show();
})();
