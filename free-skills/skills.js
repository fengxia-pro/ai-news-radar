(() => {
  const $ = id => document.getElementById(id);
  if (new URLSearchParams(location.search).get("view") === "mobile") {
    for (const link of document.querySelectorAll("[data-radar]")) {
      link.href = "../app/index.html" + link.hash;
    }
  }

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
  const normalize = text => text.normalize("NFKC").toLowerCase().replace(/\s+/g, "");
  const cards = [...document.querySelectorAll(".rows article")].map(node => {
    const type = node.dataset.platform || (node.closest("#downloads") ? "free" : "paid");
    const words = [...node.querySelectorAll("h3, p, small, .meta:not(.stats)")].map(n => n.textContent);
    words.push(node.dataset.keywords || "", {paid:"慢老师付费技能", free:"慢老师免费技能"}[type] || "开源精选");
    return {node, type, words: normalize(words.join("|"))};
  });
  const categories = {paid:"付费技能", free:"免费技能", open:"开源精选", github:"GitHub", clawhub:"ClawHub"};
  const current = () => Object.prototype.hasOwnProperty.call(categories, location.hash.slice(1)) ? location.hash.slice(1) : "paid";
  let active = current();
  const isOpen = key => ["open", "github", "clawhub"].includes(key);

  function render(searching = false) {
    const terms = query.value.trim().split(/\s+/).map(normalize).filter(Boolean);
    const counts = {paid:0, free:0, github:0, clawhub:0};
    for (const card of cards) {
      // SCI is the journal index in this catalogue, not a prefix of "scientific".
      card.found = terms.every(term => term === "sci"
        ? /(^|[^a-z])sci(?![a-z])/.test(card.words)
        : card.words.includes(term));
      if (card.found) counts[card.type]++;
    }
    counts.mine = counts.paid + counts.free;
    counts.open = counts.github + counts.clawhub;

    // Search all sources without overwriting a link the visitor may have bookmarked.
    if (searching && terms.length && !counts[active]) {
      active = ["paid", "free", "open"].find(key => counts[key]) || current();
    }
    if (!terms.length) active = current();
    const external = isOpen(active);
    const emptyFree = active === "free" && !terms.length && !counts.free;
    for (const {node, type, found} of cards) {
      node.hidden = !found || !(active === type || (active === "open" && isOpen(type)));
    }
    for (const badge of document.querySelectorAll("[data-count]")) {
      badge.textContent = counts[badge.dataset.count];
    }
    $("prices").hidden = external;
    $("platforms").hidden = !external;
    $("mine").href = active === "free" ? "#free" : "#paid";
    $("external").href = external ? "#" + active : "#open";
    for (const link of $("filters").querySelectorAll("a")) {
      if (link.hash === "#" + active) link.setAttribute("aria-current", "true");
      else link.removeAttribute("aria-current");
    }
    $("paidList").hidden = active !== "paid" || !counts.paid;
    $("freeList").hidden = active !== "free" || !(counts.free || emptyFree);
    $("downloads").hidden = !counts.free;
    $("emptyFree").hidden = !emptyFree;
    $("openList").hidden = !external || !counts[active];
    $("clear").hidden = !query.value;
    $("noResults").hidden = !!counts[active] || emptyFree;
    $("counter").textContent = terms.length ? categories[active] + "匹配 " + counts[active] + " 项" : "";
  }

  const choose = () => { active = current(); render(); };
  window.addEventListener("hashchange", choose);
  // A search can temporarily display a different group without changing the URL.
  $("filters").addEventListener("click", event => {
    if (event.target.closest("a")?.hash === location.hash) choose();
  });
  query.addEventListener("input", () => render(true));
  for (const button of [$("reset"), $("clear")]) {
    button.addEventListener("click", () => {
      query.value = "";
      choose();
      query.focus();
    });
  }
  render(true);
  for (const title of document.querySelectorAll(".fallback")) title.hidden = true;
  $("filters").hidden = $("searchBox").hidden = false;
})();
