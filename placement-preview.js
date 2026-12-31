/* Placement preview lightbox for paid packages on submit.html. */
(function () {
  var VER = "20261231b";
  var MAPS = {
    home: {
      src: "assets/placement-previews/placement-overview-homepage.webp",
      fallback: "assets/placement-previews/placement-overview-homepage.png",
      light: "assets/placement-previews/placement-overview-homepage-light.webp",
      lightFallback: "assets/placement-previews/placement-overview-homepage-light.png",
      alt: "Homepage placement map: Ask box, $99 card between the hero and New today, $49 Featured block below the feed, and Side Spots under the top 10"
    },
    homePhone: {
      src: "assets/placement-previews/placement-overview-homepage-phone.webp",
      fallback: "assets/placement-previews/placement-overview-homepage-phone.png",
      light: "assets/placement-previews/placement-overview-homepage-phone-light.webp",
      lightFallback: "assets/placement-previews/placement-overview-homepage-phone-light.png",
      alt: "Phone homepage placement map with Side Spots as full-width cards in the feed"
    },
    latest: {
      src: "assets/placement-previews/placement-new-and-category.webp",
      fallback: "assets/placement-previews/placement-new-and-category.png",
      alt: "Latest tools and category page placement map with red outlines marking paid placements"
    }
  };
  var PACKAGES = {
    fast_29: {
      title: "Where your $15 Fast-Track appears",
      maps: ["latest"]
    },
    rail_39: {
      title: "Where your $39/mo Sponsor Rail appears",
      maps: ["home", "latest"],
      note: "The $39 rail is the scrolling strip under the header and at the bottom of every page, including this new homepage."
    },
    featured_49: {
      title: "Where your $49 Category Pin appears",
      maps: ["home", "latest"],
      note: "The $49 pin shows in the Featured block below the New today feed, plus Latest tools and the category page."
    },
    sponsor_99: {
      title: "Where your $99/wk Sitewide Sponsor appears",
      maps: ["home", "latest"],
      note: "The $99 spot is one Sponsored card between the hero and New today on the homepage, and the bar under the header on other pages."
    },
    sidespot_59: {
      title: "Where your $59/mo Side Spot appears",
      maps: ["home", "homePhone"],
      note: "A Side Spot sits under the top 10 on desktop and as a full-width card in the phone feed. Homepage only."
    }
  };

  var root = document.getElementById("placement-lightbox");
  if (!root) return;

  var dialog = root.querySelector(".plb-dialog");
  var titleEl = document.getElementById("plb-title");
  var tabs = root.querySelector(".plb-tabs");
  var img = document.getElementById("plb-img");
  var closeBtn = root.querySelector(".plb-close");
  var lastFocus = null;
  var currentMaps = [];
  var currentMap = "home";

  function focusables() {
    return Array.prototype.slice.call(
      dialog.querySelectorAll('button:not([hidden]):not([disabled]), [href], [tabindex]:not([tabindex="-1"])')
    ).filter(function (el) {
      return el.offsetParent !== null || el === closeBtn;
    });
  }

  function setMap(key) {
    var map = MAPS[key] || MAPS.latest;
    currentMap = key;
    var light = document.documentElement.getAttribute("data-theme") === "light";
    var src = light && map.light ? map.light : map.src;
    var fallback = light && map.lightFallback ? map.lightFallback : map.fallback;
    img.src = src + "?v=" + VER;
    img.alt = map.alt;
    img.onerror = function () {
      img.onerror = null;
      img.src = fallback + "?v=" + VER;
    };
    var tabBtns = tabs.querySelectorAll("[data-map]");
    for (var i = 0; i < tabBtns.length; i++) {
      var mapKey = tabBtns[i].getAttribute("data-map");
      var shown = currentMaps.indexOf(mapKey) !== -1;
      tabBtns[i].hidden = !shown;
      var on = shown && mapKey === key;
      tabBtns[i].setAttribute("aria-selected", on ? "true" : "false");
      tabBtns[i].tabIndex = on ? 0 : -1;
    }
  }

  function openPreview(pkg, opener) {
    var spec = PACKAGES[pkg];
    if (!spec) return;
    lastFocus = opener || document.activeElement;
    currentMaps = spec.maps.slice();
    var words = String(spec.title || "").split(" ");
    var last = words.pop();
    titleEl.innerHTML = words.join(" ") + ' <span class="hl">' + last + "</span>";
    var note = root.querySelector(".plb-note");
    if (note) note.textContent = spec.note || "Each red outline marks a paid placement. Close the preview to return to the same package.";
    var multi = currentMaps.length > 1;
    tabs.hidden = !multi;
    setMap(currentMaps[0]);
    root.hidden = false;
    document.documentElement.classList.add("plb-open");
    document.body.classList.add("plb-open");
    closeBtn.focus();
  }

  function closePreview() {
    if (root.hidden) return;
    root.hidden = true;
    document.documentElement.classList.remove("plb-open");
    document.body.classList.remove("plb-open");
    img.removeAttribute("src");
    if (lastFocus && typeof lastFocus.focus === "function") lastFocus.focus();
  }

  document.addEventListener("click", function (e) {
    var btn = e.target.closest("[data-placement-preview]");
    if (btn) {
      e.preventDefault();
      openPreview(btn.getAttribute("data-placement-preview"), btn);
      return;
    }
    if (!root.hidden && (e.target === root || e.target.hasAttribute("data-plb-close"))) {
      closePreview();
    }
  });

  closeBtn.addEventListener("click", closePreview);

  tabs.addEventListener("click", function (e) {
    var tab = e.target.closest("[data-map]");
    if (tab) setMap(tab.getAttribute("data-map"));
  });

  tabs.addEventListener("keydown", function (e) {
    if (e.key !== "ArrowRight" && e.key !== "ArrowLeft") return;
    if (currentMaps.length < 2) return;
    e.preventDefault();
    var i = currentMaps.indexOf(currentMap);
    var next = e.key === "ArrowRight" ? (i + 1) % currentMaps.length : (i - 1 + currentMaps.length) % currentMaps.length;
    setMap(currentMaps[next]);
    var active = tabs.querySelector('[data-map="' + currentMaps[next] + '"]');
    if (active) active.focus();
  });

  document.addEventListener("keydown", function (e) {
    if (root.hidden) return;
    if (e.key === "Escape") {
      e.preventDefault();
      closePreview();
      return;
    }
    if (e.key !== "Tab") return;
    var nodes = focusables();
    if (!nodes.length) return;
    var first = nodes[0];
    var last = nodes[nodes.length - 1];
    if (e.shiftKey && document.activeElement === first) {
      e.preventDefault();
      last.focus();
    } else if (!e.shiftKey && document.activeElement === last) {
      e.preventDefault();
      first.focus();
    }
  });
})();
