/* Shared 12-per-page numbered pagination (TASK-28, Dec 11 2026).
   One component for every listing page. Modelled on the homepage pager
   (index.html, PR #346): same .pager markup/classes, same pageItems
   windowing, 12 items per page, First/Previous/Next/Last, Page X of N,
   Go to page. Pages opt in with data-pg on the list container and
   data-pg-item naming the items (default: direct children). The pager
   paginates only the items other scripts have not hidden (filters use
   the hidden attribute), and resets to page 1 when a filter changes.
   No-JS: the pager is built by this script, so every item stays visible. */
(function () {
  "use strict";
  var PAGE_SIZE = 12;
  var _uid = 0;

  /* Windowed page numbers, copied from the homepage pager. */
  function pageItems(c, n) {
    if (n <= 7) return Array.from({ length: n }, function (_, i) { return i + 1; });
    var set = new Set([1, n, c - 1, c, c + 1]);
    if (c <= 3) [2, 3, 4].forEach(function (x) { set.add(x); });
    if (c >= n - 2) [n - 1, n - 2, n - 3].forEach(function (x) { set.add(x); });
    var a = Array.from(set).filter(function (x) { return x >= 1 && x <= n; }).sort(function (x, y) { return x - y; });
    var o = [];
    a.forEach(function (x, i) {
      if (i) {
        var p = a[i - 1];
        if (x - p === 2) o.push(p + 1);
        else if (x - p > 2) o.push("\u2026");
      }
      o.push(x);
    });
    return o;
  }

  function el(tag, cls, text) {
    var n = document.createElement(tag);
    if (cls) n.className = cls;
    if (text != null) n.textContent = text;
    return n;
  }

  /* An item counts when no other script hid it. Filters on this site hide
     with the hidden attribute (catfilter.js, bot-templates, leaderboard);
     computed display covers class-based hiding too. Items this pager hid
     itself (off-page) still count: they are available, just on another
     page — without the _pgOff carve-out, a re-render after any filter
     change would see only the 12 visible items and hide the pager. */
  function isShown(item) {
    if (item.hidden) return false;
    if (item._pgOff) return true;
    try {
      if (getComputedStyle(item).display === "none") return false;
    } catch (e) { /* fall through */ }
    return true;
  }

  function initBox(box) {
    var itemSel = box.getAttribute("data-pg-item") || ":scope > *";
    var label = box.getAttribute("data-pg-label") || "Pages";
    var page = 1;
    var nav = null, ofEl = null, numsEl = null, jumpEl = null, jumpIn = null;
    var firstBtn = null, prevBtn = null, nextBtn = null, lastBtn = null;

    function allItems() {
      var found;
      try {
        found = box.querySelectorAll(itemSel);
      } catch (e) {
        found = box.children;
      }
      return Array.prototype.slice.call(found);
    }
    function shownItems() {
      return allItems().filter(isShown);
    }

    function buildNav() {
      nav = el("nav", "pager");
      nav.setAttribute("aria-label", label);
      nav.hidden = true;
      ofEl = el("span", "pg-of");
      ofEl.setAttribute("aria-live", "polite");
      nav.appendChild(ofEl);
      var top = el("div", "pg-top");
      firstBtn = el("button", "btn pg-step", "\u00AB First");
      firstBtn.type = "button";
      prevBtn = el("button", "btn pg-step", "\u2039 Previous");
      prevBtn.type = "button";
      nextBtn = el("button", "btn pg-step", "Next \u203A");
      nextBtn.type = "button";
      lastBtn = el("button", "btn pg-step", "Last \u00BB");
      lastBtn.type = "button";
      top.appendChild(firstBtn);
      top.appendChild(prevBtn);
      top.appendChild(nextBtn);
      top.appendChild(lastBtn);
      nav.appendChild(top);
      numsEl = el("ul", "pg-nums");
      nav.appendChild(numsEl);
      jumpEl = el("form", "pg-jump");
      jumpEl.setAttribute("novalidate", "");
      var lab = el("label", null, "Go to page");
      jumpIn = el("input", null, null);
      jumpIn.type = "number";
      jumpIn.setAttribute("inputmode", "numeric");
      jumpIn.min = "1";
      jumpIn.step = "1";
      jumpIn.setAttribute("placeholder", "Page");
      var uid = "pg-in-" + (++_uid);
      jumpIn.id = uid;
      lab.htmlFor = uid;
      var go = el("button", "btn", "Go");
      go.type = "submit";
      jumpEl.appendChild(lab);
      jumpEl.appendChild(jumpIn);
      jumpEl.appendChild(go);
      nav.appendChild(jumpEl);
      /* Pager sits right after its list; inside <main>/<section> it goes last. */
      var tag = box.tagName;
      if (tag === "MAIN" || tag === "SECTION") box.appendChild(nav);
      else if (box.parentNode) box.parentNode.insertBefore(nav, box.nextSibling);
      else box.appendChild(nav);

      nav.addEventListener("click", function (e) {
        var b = e.target.closest("button");
        if (!b || b.disabled) return;
        if (b.dataset.pg) goPage(+b.dataset.pg, true);
        else if (b === firstBtn) goPage(1, true);
        else if (b === prevBtn) goPage(page - 1, true);
        else if (b === nextBtn) goPage(page + 1, true);
        else if (b === lastBtn) goPage(totalPages(), true);
      });
      jumpEl.addEventListener("submit", function (e) {
        e.preventDefault();
        var v = parseInt(jumpIn.value, 10);
        if (!isFinite(v)) { jumpIn.focus(); return; }
        jumpIn.value = "";
        goPage(v, true);
      });
    }

    function totalPages() {
      return Math.max(1, Math.ceil(shownItems().length / PAGE_SIZE));
    }

    function render() {
      var items = shownItems();
      var n = Math.max(1, Math.ceil(items.length / PAGE_SIZE));
      page = Math.min(Math.max(1, page), n);
      var st = (page - 1) * PAGE_SIZE;
      var visible = items.slice(st, st + PAGE_SIZE);
      /* Show only this page's items; everything else keeps its own state.
         Mark pager-hidden items _pgOff so isShown() still counts them. */
      allItems().forEach(function (it) {
        if (visible.indexOf(it) >= 0) { it.style.display = ""; it._pgOff = false; }
        else { it.style.display = "none"; it._pgOff = true; }
      });
      if (!nav) buildNav();
      if (n <= 1) { nav.hidden = true; numsEl.innerHTML = ""; ofEl.textContent = ""; return; }
      nav.hidden = false;
      ofEl.textContent = "Page " + page + " of " + n;
      firstBtn.disabled = prevBtn.disabled = page <= 1;
      nextBtn.disabled = lastBtn.disabled = page >= n;
      jumpIn.max = n;
      numsEl.innerHTML = pageItems(page, n).map(function (x) {
        if (x === "\u2026") return '<li class="pg-gap" aria-hidden="true">\u2026</li>';
        return '<li><button type="button" class="btn pg-n" data-pg="' + x + '" aria-label="Page ' + x + '"' +
          (x === page ? ' aria-current="page"' : "") + '>' + x + "</button></li>";
      }).join("");
    }

    function goPage(n, userDriven) {
      var total = totalPages();
      page = Math.max(1, Math.min(total, Math.floor(n) || 1));
      render();
      if (userDriven) {
        try { box.scrollIntoView({ block: "start" }); } catch (e) { /* no scroll */ }
        var cur = numsEl ? numsEl.querySelector("[aria-current]") : null;
        if (cur) cur.focus({ preventScroll: true });
      }
    }

    /* Filters (and tab switches) change hidden attributes or reorder the
       list; that resets to page 1, the same as the homepage pager does. */
    var pending = false;
    function schedule() {
      if (pending) return;
      pending = true;
      setTimeout(function () {
        pending = false;
        page = 1;
        render();
      }, 0);
    }
    var obs = new MutationObserver(function (muts) {
      for (var i = 0; i < muts.length; i++) {
        var m = muts[i];
        if (m.target && m.target.closest && m.target.closest(".pager")) continue;
        if (m.type === "childList" || (m.type === "attributes" && m.attributeName === "hidden")) {
          schedule();
          return;
        }
      }
    });
    obs.observe(box, { childList: true, subtree: true, attributes: true, attributeFilter: ["hidden"] });
    /* A filter on another part of the page (or a tab switch) hides this
       list's items without touching the list itself. */
    if (!initBox.docObs) {
      initBox.docObs = new MutationObserver(function (muts) {
        for (var i = 0; i < muts.length; i++) {
          var m = muts[i];
          if (m.type === "attributes" && m.attributeName === "hidden" &&
              !(m.target.closest && m.target.closest(".pager"))) {
            /* Bare data-pg only: pager number buttons carry data-pg="N"
               and are not boxes. */
            document.querySelectorAll('[data-pg=""]').forEach(function (b) {
              if (b._pgReset) b._pgReset();
            });
            return;
          }
        }
      });
      initBox.docObs.observe(document.documentElement, { attributes: true, subtree: true, attributeFilter: ["hidden"] });
    }
    box._pgReset = schedule;

    render();
  }

  function init() {
    /* Bare data-pg only: pager number buttons carry data-pg="N" and must
       never be treated as boxes. */
    document.querySelectorAll('[data-pg=""]').forEach(function (box) {
      if (box._pgInit) return;
      box._pgInit = true;
      initBox(box);
    });
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", init);
  } else {
    init();
  }
})();
