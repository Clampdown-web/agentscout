/* Placement preview lightbox for paid packages on submit.html. */
(function () {
  var MAPS = {
    home: {
      src: "assets/placement-previews/placement-overview-homepage.webp",
      fallback: "assets/placement-previews/placement-overview-homepage.png",
      alt: "Homepage placement map with red outlines marking paid placements"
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
      maps: ["home", "latest"]
    },
    featured_49: {
      title: "Where your $49 Category Pin appears",
      maps: ["home", "latest"]
    },
    sponsor_99: {
      title: "Where your $99/wk Sitewide Sponsor appears",
      maps: ["home", "latest"]
    },
    sidespot_59: {
      title: "Where your $59/mo Side Spot appears",
      maps: ["home"]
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
    img.src = map.src;
    img.alt = map.alt;
    img.onerror = function () {
      img.onerror = null;
      img.src = map.fallback;
    };
    var tabBtns = tabs.querySelectorAll("[data-map]");
    for (var i = 0; i < tabBtns.length; i++) {
      var on = tabBtns[i].getAttribute("data-map") === key;
      tabBtns[i].setAttribute("aria-selected", on ? "true" : "false");
      tabBtns[i].tabIndex = on ? 0 : -1;
    }
  }

  function openPreview(pkg, opener) {
    var spec = PACKAGES[pkg];
    if (!spec) return;
    lastFocus = opener || document.activeElement;
    currentMaps = spec.maps.slice();
    titleEl.textContent = spec.title;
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
