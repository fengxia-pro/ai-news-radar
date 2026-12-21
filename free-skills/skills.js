(() => {
  const view = new URLSearchParams(location.search).get("view");
  if (view === "mobile") {
    for (const link of document.querySelectorAll("[data-radar]")) {
      link.href = "../app/index.html" + link.hash;
    }
  }

  // Only explicitly listed local packages may appear. No external download URLs.
  const entries = JSON.parse(document.querySelector("#catalog").textContent);
  const list = document.querySelector("#downloads");
  const status = document.querySelector("#status");
  const guide = document.querySelector("#guide");
  if (!entries.length) return;

  function append(parent, tag, text) {
    const node = document.createElement(tag);
    node.textContent = text;
    parent.append(node);
    return node;
  }

  for (const item of entries) {
    if (!/^[a-z0-9][a-z0-9._-]*\.(zip|skill)$/i.test(item?.file)) continue;
    const card = document.createElement("article");
    const info = document.createElement("div");
    append(info, "h2", item.name);
    append(info, "small", [item.tool, item.version, item.date].join(" · "));
    append(info, "p", item.purpose);
    const details = append(info, "details", "");
    append(details, "summary", "怎么使用");
    append(details, "p", item.usage);
    card.append(info);
    const link = append(card, "a", "免费下载");
    link.href = "files/" + item.file;
    link.download = item.file;
    link.setAttribute("aria-label", "免费下载" + item.name);
    list.append(card);
  }
  if (!list.childElementCount) return;
  status.textContent = "可下载 " + list.childElementCount + " 份技能";
  guide.textContent = "先核对适用工具，展开“怎么使用”查看操作步骤。";
  list.hidden = false;
})();
