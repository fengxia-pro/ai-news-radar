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
  const tasks = {projects: "project", papers: "paper", patents: "patent"};
  const taskWords = new Map([
    ["项目", "project"], ["项目申报", "project"], ["论文写作", "paper"], ["专利撰写", "patent"], ["项目类", "project"], ["论文", "paper"], ["文章", "paper"],
    ["论文类", "paper"], ["文章类", "paper"], ["专利", "patent"], ["专利类", "patent"]
  ]);
  const categories = {
    paid: "付费技能", free: "免费技能", open: "开源精选", github: "GitHub", clawhub: "ClawHub",
    projects: "项目", papers: "论文", patents: "专利"
  };
  const current = () => {
    const key = location.hash.slice(1);
    return Object.prototype.hasOwnProperty.call(categories, key) ? key : "paid";
  };
  const isOpen = key => ["open", "github", "clawhub"].includes(key);
  let active = current();
  const cards = [...document.querySelectorAll("article")].map(node => {
    const type = node.dataset.platform || (node.closest("#downloads") ? "free" : "paid");
    const words = [...node.querySelectorAll("h3, p, small, .meta:not(.stats)")].map(n => n.textContent);
    const kind = node.dataset.kind || node.closest(".open-group")?.querySelector(".group-label").textContent || "";
    const name = node.querySelector("h3").textContent;
    const group = node.closest(".track")?.querySelector(".group-label")?.textContent || "";
    words.push(group, kind, node.dataset.keywords || "", {paid:"慢老师付费技能", free:"慢老师免费技能"}[type] || "开源精选");
    return {node, type, name, kind, task: node.dataset.task, words: normalize(words.join("|"))};
  });
  const paid = cards.filter(card => card.type === "paid");
  const dialog = $("skillDetail");
  const defaultNotice = $("detailNotice").textContent;
  const guide = document.querySelector(".access");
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
    $("detailKind").textContent = "慢老师的付费技能 · " + kind;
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
    const access = $("detailAccess");
    access.hidden = true;
    const help = append(links, "button", "获取说明", "help");
    help.type = "button";
    help.setAttribute("aria-controls", "detailAccess");
    help.setAttribute("aria-expanded", "false");
    help.addEventListener("click", () => {
      if (!access.firstChild) {
        const content = guide.querySelector(".access-body").cloneNode(true);
        content.querySelector("p:last-child").textContent = "购买前请核对技能版本、费用和交付方式。";
        access.append(content);
      }
      access.hidden = !access.hidden;
      help.setAttribute("aria-expanded", String(!access.hidden));
      help.textContent = access.hidden ? "获取说明" : "收起说明";
      if (!access.hidden) dialog.scrollTop = dialog.scrollHeight;
    });
    const action = node.querySelector(".action").cloneNode(true);
    action.append(forward.cloneNode(true));
    links.append(action);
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

  function render(searching = false) {
    const terms = query.value.trim().split(/\s+/).map(normalize).filter(Boolean);
    const counts = {paid:0, free:0, github:0, clawhub:0, project:0, paper:0, patent:0};
    for (const card of cards) {
      card.found = terms.every(term => matches(card, term));
      if (card.found) {
        counts[card.type]++;
        if (card.type === "paid") counts[card.task]++;
      }
    }
    counts.open = counts.github + counts.clawhub;
    const count = key => counts[tasks[key] || key];
    if (!terms.length) active = current();
    else if (searching && !count(active)) {
      active = ["paid","free","open"].find(key => count(key)) || current();
    }
    const external = isOpen(active);
    const ownPaid = !external && active !== "free";
    const emptyFree = active === "free" && !terms.length && !counts.free;
    for (const card of cards) {
      const inGroup = card.type === active || (active === "open" && isOpen(card.type))
        || (card.type === "paid" && card.task === tasks[active]);
      card.node.hidden = !card.found || !inGroup;
    }
    for (const group of document.querySelectorAll(".open-group, .track")) {
      group.hidden = !group.querySelector("article:not([hidden])");
    }
    for (const badge of document.querySelectorAll("[data-count]")) {
      badge.textContent = counts[badge.dataset.count];
    }

    // Unfold the pairs into a continuous grid when the result set is filtered.
    $("map").classList.toggle("filtered", active !== "paid" || !!terms.length);
    $("paidTools").hidden = !ownPaid;
    $("mobilePlatforms").hidden = !external;
    $("external").classList.toggle("selected-source", external);
    for (const a of document.querySelectorAll("#filters a, #tasks a, #mobilePlatforms a")) {
      const selected = a.hash === "#" + active || (ownPaid && a.hash === "#paid" && a.closest("#prices"));
      if (selected) a.setAttribute("aria-current","true");
      else a.removeAttribute("aria-current");
    }
    $("paidList").hidden = !ownPaid || !count(active);
    $("freeList").hidden = active !== "free" || !(counts.free || emptyFree);
    $("downloads").hidden = !counts.free;
    $("emptyFree").hidden = !emptyFree;
    $("openList").hidden = !external || !count(active);
    $("clear").hidden = !query.value;
    $("searchBox").querySelector("kbd").hidden = !!query.value;
    $("noResults").hidden = !!count(active) || emptyFree;
    const counter = $("counter");
    counter.replaceChildren();
    if (terms.length) {
      append(counter, "span", categories[active] + "中找到 " + count(active) + " 项");
      for (const key of ["paid", "free", "open"]) {
        if (!count(key) || key === active) continue;
        if ((key === "paid" && ownPaid) || (key === "open" && external)) {
          if (count(key) === count(active)) continue;
        }
        const more = append(counter, "a", categories[key] + " " + count(key) + " 项");
        more.href = "#" + key;
      }
    }
  }

  const choose = () => {
    if (dialog.open) dialog.close();
    guide.open = false;
    active = current();
    render();
    if ($("library").getBoundingClientRect().top < -30) $("library").scrollIntoView({block:"start"});
  };
  document.querySelector(".skip").addEventListener("click", event => {
    event.preventDefault();
    $("library").focus();
    $("library").scrollIntoView({block:"start"});
  });
  window.addEventListener("hashchange", choose);
  // A search may change the active source while the saved URL stays intact.
  for (const nav of [$("filters"), $("tasks"), $("mobilePlatforms"), $("counter")]) {
    nav.addEventListener("click", event => {
      if (event.target.closest("a")?.hash === location.hash) choose();
    });
  }
  query.addEventListener("input", () => render(true));
  window.addEventListener("keydown", event => {
    if (dialog.open || event.isComposing || event.altKey || event.metaKey || event.ctrlKey) return;
    if (event.key === "/" && document.activeElement !== query) {
      event.preventDefault();
      query.focus();
      query.select();
    }
  });
  for (const button of [$("reset"), $("clear")]) {
    button.addEventListener("click", () => {
      query.value = "";
      choose();
      query.focus();
    });
  }
  render(true);
  for (const title of document.querySelectorAll(".fallback")) title.hidden = true;
  $("filters").hidden = $("tasks").hidden = $("searchBox").hidden = false;
})();
