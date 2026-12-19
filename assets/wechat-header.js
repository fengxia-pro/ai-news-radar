// Local image, no third-party widgets or analytics. The link also works without JS.
(() => {
  const dialog = document.getElementById("wechatDialog");
  const opener = document.getElementById("wechatOpen");
  if (!dialog || !opener || typeof dialog.showModal !== "function") return;
  const feedback = document.getElementById("wechatFeedback");
  const name = document.getElementById("wechatName");
  let lastControl;
  for (const link of document.querySelectorAll("#wechatOpen, .wechat-appeal")) {
    link.addEventListener("click", event => {
      if (event.defaultPrevented || event.button || event.ctrlKey || event.metaKey || event.altKey || event.shiftKey) return;
      lastControl = link;
      feedback.textContent = "";
      if (!dialog.open) dialog.showModal();
      event.preventDefault();
    });
  }
  document.getElementById("wechatClose").addEventListener("click", () => dialog.close());
  dialog.addEventListener("click", event => {
    if (event.target !== dialog) return;
    const r = dialog.getBoundingClientRect();
    if (event.clientX < r.left || event.clientX > r.right || event.clientY < r.top || event.clientY > r.bottom) dialog.close();
  });
  dialog.addEventListener("close", () => lastControl?.focus({preventScroll:true}));
  document.getElementById("wechatCopy").addEventListener("click", async () => {
    try {
      await navigator.clipboard.writeText(name.textContent.trim());
      feedback.textContent = "已复制，请到微信搜索公众号。";
    } catch {
      const range = document.createRange();
      range.selectNodeContents(name);
      const selection = window.getSelection();
      selection?.removeAllRanges();
      selection?.addRange(range);
      feedback.textContent = "请手动复制上方选中的公众号名，到微信里搜索。";
    }
  });
})();
