// Decorative motion should never block the data reader or require a third-party script.
(() => {
  "use strict";
  if (!Element.prototype.animate || !window.matchMedia) return;
  const reduced = window.matchMedia("(prefers-reduced-motion: reduce)");
  const playing = new Map();

  function move(el, y, delay = 0, ms = 310, fade = false) {
    if (reduced.matches || !el || !el.isConnected || !el.getClientRects().length) return;
    playing.get(el)?.cancel();
    const first = {transform: "translateY(" + y + "px)"};
    const last = {transform: "translateY(0)"};
    if (fade) {
      first.opacity = 0.82;
      last.opacity = 1;
    }
    const animation = el.animate([first, last], {
      duration: ms, delay, easing: "cubic-bezier(.2,.7,.25,1)", fill: "backwards"
    });
    playing.set(el, animation);
    const remove = () => { if (playing.get(el) === animation) playing.delete(el); };
    animation.onfinish = remove;
    animation.oncancel = remove;
  }

  function animateGroup(selector, max, y, stagger, fade) {
    if (reduced.matches) return;
    Array.from(document.querySelectorAll(selector)).slice(0,max)
      .forEach((el,i) => move(el,y,Math.min(i*stagger,140),280,fade));
  }
  reduced.addEventListener?.("change", () => {
    if (reduced.matches) for (const item of playing.values()) item.cancel();
  });
  document.addEventListener("aiRadar:ready", () => {
    animateGroup(".hero-headline, .hero-sub, .hero-meta, .stat", 9, 9, 18, false);
    animateGroup(".section-tab, .section-summary, .primary-controls, .advanced-panel", 24, 6, 12, false);
  }, {once:true});
  document.addEventListener("aiRadar:briefRendered", () => {
    move(document.querySelector(".bole-picks-wrap"), 8);
    animateGroup(".top-story-card, .story-row, .bole-row", 24, 0, 12, true);
  });
  document.addEventListener("aiRadar:listRendered", () => {
    animateGroup(".intel-card, .news-card", 30, 7, 12, true);
  });
  if (window.IntersectionObserver) {
    const seen = new IntersectionObserver(entries => {
      for (const entry of entries) if (entry.isIntersecting) {
        move(entry.target, 8, 0, 320);
        seen.unobserve(entry.target);
      }
    }, {threshold:0.08});
    document.querySelectorAll(".bole-picks-wrap, .waytoagi-wrap, .list-wrap").forEach(el=>seen.observe(el));
  }
})();
