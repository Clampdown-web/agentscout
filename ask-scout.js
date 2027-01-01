/* Ask AgentScout: rank the homepage tools.json catalog in the browser. */
(function (root) {
  "use strict";

  var STOP = {
    a: 1, an: 1, the: 1, for: 1, to: 1, of: 1, and: 1, or: 1, best: 1, which: 1,
    what: 1, ai: 1, that: 1, with: 1, in: 1, on: 1, my: 1, me: 1, i: 1, need: 1,
    want: 1, find: 1, looking: 1, is: 1, are: 1, how: 1, do: 1, does: 1, can: 1,
    please: 1, some: 1, any: 1, not: 1, real: 1, agent: 1, agents: 1, tool: 1,
    tools: 1, server: 1, servers: 1, app: 1, apps: 1, use: 1, using: 1, etc: 1
  };

  function stem(word) {
    var w = String(word || "");
    if (w.length >= 6 && /ies$/.test(w)) return w.slice(0, -3) + "y";
    if (w.length >= 7 && /ing$/.test(w)) return w.slice(0, -3);
    if (w.length >= 6 && /(?:ches|shes|sses|xes)$/.test(w)) return w.slice(0, -2);
    if (w === "postgres" || w === "vscode") return w;
    if (w.length >= 5 && /s$/.test(w) && !/(?:ss|us|is|os)$/.test(w)) return w.slice(0, -1);
    return w;
  }

  function wordsOf(q) {
    var text = String(q || "").toLowerCase()
      .replace(/visual studio code/g, "vscode")
      .replace(/vs\.?\s*code/g, "vscode");
    var seen = {};
    var out = [];
    text.split(/[^a-z0-9+]+/).forEach(function (word) {
      var term;
      if (!word || word.length < 2 || STOP[word]) return;
      term = stem(word);
      if (!term || STOP[term] || seen[term]) return;
      seen[term] = 1;
      out.push(term);
    });
    return out;
  }

  function normalizeHay(text) {
    return String(text || "").toLowerCase()
      .replace(/visual studio code/g, "vscode")
      .replace(/vs\.?\s*code/g, "vscode");
  }

  function hasTerm(text, term) {
    var hay = normalizeHay(text);
    if (!hay || !term) return false;
    if (hay.indexOf(term) !== -1) return true;
    return stem(term) !== term && hay.indexOf(stem(term)) !== -1;
  }

  function isSkipped(tool, health) {
    var slug = tool && tool.slug;
    var bag = health || {};
    if (!slug) return true;
    if (bag.hidden && bag.hidden[slug]) return true;
    if (bag.unavailable && bag.unavailable[slug]) return true;
    return false;
  }

  function scoreTool(tool, terms) {
    var name = tool.name || "";
    var cat = tool.category || "";
    var desc = tool.description || "";
    var uc = (tool.use_cases || []).join(" ");
    var score = 0;
    var nameHits = 0;
    var descHits = 0;
    var i, term;
    for (i = 0; i < terms.length; i++) {
      term = terms[i];
      if (hasTerm(name, term) || hasTerm(cat, term)) score += 8;
      if (hasTerm(uc, term)) score += 4;
      if (hasTerm(desc, term)) score += 2;
      if (hasTerm(name, term)) nameHits += 1;
      if (hasTerm(desc, term)) descHits += 1;
    }
    if (score > 0 && tool.verified) score += 1;
    var matched = 0;
    var weakOnly = 0;
    for (i = 0; i < terms.length; i++) {
      term = terms[i];
      var inName = hasTerm(name, term);
      var inCat = hasTerm(cat, term);
      var inUc = hasTerm(uc, term);
      var inDesc = hasTerm(desc, term);
      if (inName || inCat || inUc || inDesc) matched += 1;
      if (inDesc && !inName && !inCat && !inUc) weakOnly += 1;
    }
    if (terms.length > 1 && matched === terms.length) score += 24;
    if (matched === 1 && weakOnly === 1) score -= 4;
    return { score: score, nameHits: nameHits, descHits: descHits, matched: matched };
  }

  function phraseBonus(question, tool) {
    var raw = String(question || "").toLowerCase();
    var hay = normalizeHay([
      tool.name || "",
      tool.category || "",
      tool.description || "",
      (tool.use_cases || []).join(" ")
    ].join(" "));
    var phrases = [];
    if (/vs\.?\s*code|visual studio code|vscode/.test(raw)) phrases.push("vscode");
    if (/browser agent/.test(raw)) phrases.push("browser agent");
    if (/mcp server/.test(raw)) phrases.push("mcp server");
    if (/voice agent/.test(raw)) phrases.push("voice agent");
    var bonus = 0;
    var lead = normalizeHay(String(tool.description || "").slice(0, 180));
    phrases.forEach(function (phrase) {
      if (hay.indexOf(phrase) !== -1) bonus += 12;
      if (lead.indexOf(phrase) !== -1) bonus += 10;
    });
    if (phrases.indexOf("vscode") !== -1 && lead.indexOf("coding agent") !== -1 && lead.indexOf("vscode") !== -1) {
      bonus += 16;
    }
    if (/\bcoding\b/.test(raw) && phrases.indexOf("vscode") !== -1) {
      var about = normalizeHay(String(tool.description || "").slice(0, 220));
      var itself = /\bcoding agent that\b|\bcoding agent for\b|\bis an? .{0,48}\bcoding agent\b|\bcoding assistant\b|\bcode assistant\b/.test(about);
      var mentionsOthers = /\b(?:let|for|each|helps a|gives a) (?:ai )?coding agents?\b/.test(about);
      if (!itself || mentionsOthers) bonus -= 28;
    }
    return bonus;
  }

  function clipReason(text) {
    var value = String(text || "").replace(/\s+/g, " ").trim();
    if (value.length <= 60) return value;
    var cut = value.slice(0, 60);
    var space = cut.lastIndexOf(" ");
    if (space >= 24) cut = cut.slice(0, space);
    cut = cut.replace(/[.,;:]+$/, "");
    var drop = { a: 1, an: 1, the: 1, and: 1, or: 1, from: 1, to: 1, of: 1, for: 1, with: 1, that: 1 };
    var parts = cut.split(" ");
    while (parts.length > 3 && drop[parts[parts.length - 1].toLowerCase()]) parts.pop();
    return parts.join(" ");
  }

  function sentenceCase(text) {
    var value = String(text || "").replace(/\s+/g, " ").trim();
    if (!value) return "";
    return value.charAt(0).toUpperCase() + value.slice(1);
  }

  function sanitizeReason(reason, toolName) {
    var text = String(reason || "").replace(/\s+/g, " ").trim();
    var name = String(toolName || "").trim();
    var escaped;
    if (name) {
      escaped = name.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
      text = text.replace(new RegExp("^" + escaped + "\\s+is\\s+", "i"), "");
    }
    text = text
      .replace(/\b(?:a|an)\s+,/gi, "")
      .replace(/\s+([,.;:!?])/g, "$1")
      .replace(/\s+/g, " ")
      .replace(/^[\s,;:.-]+/, "")
      .trim();
    return sentenceCase(text);
  }

  function listingReason(tool) {
    var name = String((tool && tool.name) || "").trim();
    var desc = String((tool && tool.description) || "").replace(/\s+/g, " ").trim();
    var escaped = name.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
    if (escaped) {
      desc = desc.replace(new RegExp("^" + escaped + "\\s+(?:is|builds|helps|lets|gives|offers)\\s+(?:an?\\s+)?", "i"), "");
      desc = desc.replace(new RegExp("^" + escaped + "\\s*[–—:-]\\s*", "i"), "");
    }
    desc = desc.replace(/^[A-Z][\w.+-]*(?:\s+[A-Z][\w.+-]*){0,4}\s+(?:is|builds)\s+(?:an?\s+)?/, "");
    desc = desc
      .replace(/\bis\s+an?\s*,/gi, "is ")
      .replace(/\s+,/g, ",")
      .replace(/\s+/g, " ")
      .replace(/^[\s,;:-]+/, "")
      .trim();
    var clause = desc.split(/[.;]/)[0].trim();
    var use = tool && tool.use_cases && tool.use_cases[0] ? String(tool.use_cases[0]).trim() : "";
    var chosen = clause || use;
    if (name && chosen.toLowerCase().indexOf(name.toLowerCase()) === 0 && use) chosen = use;
    return clipReason(sentenceCase(chosen || desc || use));
  }

  function rankAskScout(question, tools, limit, health) {
    var terms = wordsOf(question);
    var cap = limit || 4;
    var scored = [];
    var i, tool, score;
    if (!terms.length || !tools || !tools.length) return [];
    for (i = 0; i < tools.length; i++) {
      tool = tools[i];
      if (!tool || isSkipped(tool, health)) continue;
      score = scoreTool(tool, terms);
      if (score.score > 0) score.score += phraseBonus(question, tool);
      if (score.score > 0) {
        scored.push([score.score, score.nameHits, score.descHits, String(tool.name || "").toLowerCase(), tool]);
      }
    }
    scored.sort(function (a, b) {
      return b[0] - a[0] || b[1] - a[1] || b[2] - a[2] || (a[3] < b[3] ? -1 : a[3] > b[3] ? 1 : 0);
    });
    return scored.slice(0, cap).map(function (item) {
      var picked = item[4];
      return {
        name: picked.name,
        slug: picked.slug,
        category: picked.category,
        reason: listingReason(picked),
        description: picked.description || "",
        url: "tools/" + picked.slug + ".html",
        score: item[0]
      };
    });
  }

  function escapeHtml(value) {
    return String(value == null ? "" : value)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  var SAVE_KEY = "ask-scout-answer";

  function parseSavedAnswer(raw) {
    var data, picks, i, pick, question;
    if (typeof raw !== "string" || !raw) return null;
    try {
      data = JSON.parse(raw);
    } catch (err) {
      return null;
    }
    if (!data || typeof data !== "object" || data.v !== 1) return null;
    question = typeof data.question === "string" ? data.question.trim().slice(0, 200) : "";
    if (!question || !Array.isArray(data.picks) || data.picks.length !== 4) return null;
    picks = [];
    for (i = 0; i < 4; i++) {
      pick = data.picks[i];
      if (!pick || typeof pick !== "object") return null;
      if (typeof pick.name !== "string" || !pick.name.trim()) return null;
      if (typeof pick.slug !== "string" || !/^[a-z0-9]+(?:-[a-z0-9]+)*$/.test(pick.slug)) return null;
      if (typeof pick.reason !== "string" || !pick.reason.trim()) return null;
      if (pick.url !== "tools/" + pick.slug + ".html") return null;
      picks.push({
        name: pick.name.slice(0, 120),
        slug: pick.slug,
        reason: pick.reason.slice(0, 90),
        url: pick.url
      });
    }
    return { question: question, picks: picks };
  }

  root.AskScoutRank = {
    wordsOf: wordsOf,
    rankAskScout: rankAskScout,
    listingReason: listingReason,
    sentenceCase: sentenceCase,
    sanitizeReason: sanitizeReason,
    escapeHtml: escapeHtml,
    parseSavedAnswer: parseSavedAnswer,
    saveKey: SAVE_KEY
  };

  if (typeof module !== "undefined" && module.exports) {
    module.exports = root.AskScoutRank;
  }

  if (typeof document === "undefined") return;

  function ready(fn) {
    if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", fn);
    else fn();
  }

  ready(function () {
    try {
      var box = document.getElementById("ask-scout");
      if (!box) return;
      var form = document.getElementById("ask-scout-form");
      var input = document.getElementById("ask-scout-q");
      var status = document.getElementById("ask-scout-status");
      var result = document.getElementById("ask-scout-result");
      var again = document.getElementById("ask-scout-again");
      var busy = false;

      function setStatus(text, kind) {
        status.hidden = !text;
        status.textContent = text || "";
        status.dataset.kind = kind || "";
      }

      function clearAnswer() {
        result.hidden = true;
        result.innerHTML = "";
        setStatus("", "");
        box.classList.remove("is-answered", "is-loading", "is-error");
      }

      function readSavedAnswer() {
        var raw = "";
        try {
          raw = sessionStorage.getItem(SAVE_KEY) || "";
        } catch (err) {
          return null;
        }
        var saved = parseSavedAnswer(raw);
        if (!saved && raw) {
          try { sessionStorage.removeItem(SAVE_KEY); } catch (dropErr) {}
        }
        return saved;
      }

      function writeSavedAnswer(question, picks) {
        try {
          sessionStorage.setItem(SAVE_KEY, JSON.stringify({
            v: 1,
            question: question,
            picks: picks.map(function (pick) {
              return {
                name: pick.name,
                slug: pick.slug,
                reason: pick.reason,
                url: pick.url
              };
            })
          }));
        } catch (err) {}
      }

      function dropSavedAnswer() {
        try { sessionStorage.removeItem(SAVE_KEY); } catch (err) {}
      }

      function loadHomepageTools() {
        if (root.ASTools && root.ASTools.length) {
          return Promise.resolve(root.ASTools);
        }
        return new Promise(function (resolve, reject) {
          var started = Date.now();
          (function tick() {
            if (root.ASTools && root.ASTools.length) {
              resolve(root.ASTools);
              return;
            }
            if (typeof root.loadCatalog === "function") {
              root.loadCatalog().then(function () {
                if (root.ASTools && root.ASTools.length) resolve(root.ASTools);
                else reject(new Error("catalog"));
              }).catch(reject);
              return;
            }
            if (Date.now() - started > 8000) {
              reject(new Error("catalog"));
              return;
            }
            setTimeout(tick, 50);
          })();
        });
      }

      function shortDesc(text) {
        var value = String(text || "").replace(/\s+/g, " ").trim();
        if (value.length <= 180) return value;
        return value.slice(0, 177).replace(/\s+\S*$/, "") + "...";
      }

      function keywordPicks(ranked) {
        return ranked.slice(0, 4).map(function (pick) {
          return {
            name: pick.name,
            slug: pick.slug,
            reason: sanitizeReason(pick.reason, pick.name),
            url: pick.url
          };
        });
      }

      function askWorker(question, ranked) {
        var candidates = ranked.slice(0, 25).map(function (pick) {
          var tool = (root.ASTools || []).find(function (row) { return row.slug === pick.slug; }) || {};
          return {
            slug: pick.slug,
            name: pick.name,
            category: pick.category || tool.category || "",
            description: shortDesc(pick.description || tool.description || ""),
            use_cases: tool.use_cases || []
          };
        });
        var ctrl = typeof AbortController !== "undefined" ? new AbortController() : null;
        var timer = setTimeout(function () { if (ctrl) ctrl.abort(); }, 8000);
        return fetch("/api/ask-scout", {
          method: "POST",
          headers: { "content-type": "application/json" },
          body: JSON.stringify({ question: question, candidates: candidates }),
          signal: ctrl ? ctrl.signal : undefined
        }).then(function (res) {
          clearTimeout(timer);
          if (!res.ok) throw new Error("worker");
          return res.json();
        }).then(function (data) {
          var picks = data && data.picks;
          if (!Array.isArray(picks) || picks.length !== 4) throw new Error("invalid");
          var allowed = {};
          candidates.forEach(function (row) { allowed[row.slug] = row; });
          return picks.map(function (pick) {
            var cand = allowed[pick && pick.slug];
            if (!cand || !pick.reason) throw new Error("invalid");
            return {
              name: cand.name,
              slug: cand.slug,
              reason: sanitizeReason(String(pick.reason).slice(0, 90), cand.name),
              url: "tools/" + cand.slug + ".html"
            };
          });
        }).catch(function (err) {
          clearTimeout(timer);
          throw err;
        });
      }

      function logoFor(slug) {
        var tool = (root.ASTools || []).find(function (row) { return row.slug === slug; }) || {};
        if (typeof root.asListingLogo === "function") return root.asListingLogo(tool.logo);
        var logo = String(tool.logo || "");
        return /\.png$/i.test(logo) ? logo.replace(/\.png$/i, ".webp") : logo;
      }

      function logoMarkup(pick) {
        var letter = String(pick.name || "?").charAt(0).toUpperCase();
        var logo = logoFor(pick.slug);
        var img = logo
          ? '<img src="' + escapeHtml(logo) + '" alt="' + escapeHtml(pick.name) + ' logo" width="40" height="40" loading="lazy" decoding="async" onerror="ASimgErr(this)">'
          : "";
        return '<span class="ico ask-scout-logo"><span aria-hidden="true" data-l="' + escapeHtml(letter) + '"></span>' + img + "</span>";
      }

      function renderPicks(question, picks) {
        var cards = picks.map(function (pick) {
          return (
            '<article class="ask-scout-card">' +
              '<div class="ask-scout-title">' + logoMarkup(pick) + "<h3>" + escapeHtml(pick.name) + "</h3></div>" +
              "<p><span>" + escapeHtml(sanitizeReason(pick.reason, pick.name)) + "</span></p>" +
              '<a class="ask-scout-pill" href="' + escapeHtml(pick.url) + '">View listing</a>' +
            "</article>"
          );
        }).join("");
        result.innerHTML =
          '<hr class="ask-scout-rule">' +
          '<p class="ask-scout-intro">Here are ' + picks.length + " picks for " + escapeHtml(question) + "</p>" +
          '<div class="ask-scout-grid">' + cards + "</div>" +
          '<div class="ask-scout-foot">' +
            "<span>Answers come from AgentScout's <br class=\"ask-scout-foot-break\">AI and verified listings.</span>" +
            '<button type="button" class="ask-scout-again" id="ask-scout-again" aria-label="Clear all">Clear all</button>' +
          "</div>";
        result.hidden = false;
        box.classList.add("is-answered");
        again = document.getElementById("ask-scout-again");
        if (again) again.addEventListener("click", onAgain);
        writeSavedAnswer(question, picks);
      }

      function onAgain() {
        dropSavedAnswer();
        clearAnswer();
        input.value = "";
        input.focus();
      }

      function restoreSavedAnswer() {
        var saved = readSavedAnswer();
        if (!saved || busy) return;
        input.value = saved.question;
        loadHomepageTools().then(function () {
          var latest = readSavedAnswer();
          if (!latest || busy) return;
          input.value = latest.question;
          setStatus("", "");
          box.classList.remove("is-loading", "is-error");
          renderPicks(latest.question, latest.picks);
        }).catch(function () {
          var latest = readSavedAnswer();
          if (!latest || busy) return;
          input.value = latest.question;
          setStatus("", "");
          box.classList.remove("is-loading", "is-error");
          renderPicks(latest.question, latest.picks);
        });
      }

      function ask() {
        var question = String(input.value || "").trim().slice(0, 200);
        input.value = question;
        if (!question) {
          clearAnswer();
          input.focus();
          return;
        }
        if (busy) return;
        dropSavedAnswer();
        busy = true;
        box.classList.add("is-loading");
        box.classList.remove("is-answered", "is-error");
        result.hidden = true;
        setStatus("Finding tools…", "loading");
        loadHomepageTools().then(function (tools) {
          var ranked = rankAskScout(question, tools, 25, root.ASHealth || {});
          if (!ranked.length) {
            busy = false;
            box.classList.remove("is-loading");
            box.classList.add("is-error");
            setStatus("Couldn't find a match, try different words", "empty");
            return;
          }
          var fallback = keywordPicks(ranked);
          return askWorker(question, ranked).then(function (picks) {
            busy = false;
            box.classList.remove("is-loading");
            setStatus("", "");
            renderPicks(question, picks);
          }).catch(function () {
            busy = false;
            box.classList.remove("is-loading");
            setStatus("", "");
            renderPicks(question, fallback);
          });
        }).catch(function () {
          busy = false;
          box.classList.remove("is-loading");
          box.classList.add("is-error");
          setStatus("Ask AgentScout is busy, try again in a moment", "error");
        });
      }

      form.addEventListener("submit", function (event) {
        event.preventDefault();
        ask();
      });
      input.addEventListener("keydown", function (event) {
        if (event.key === "Enter") {
          event.preventDefault();
          ask();
        }
      });
      if (again) again.addEventListener("click", onAgain);
      restoreSavedAnswer();
      window.addEventListener("pageshow", function () {
        restoreSavedAnswer();
      });
    } catch (err) {
      /* The homepage must keep working if Ask AgentScout fails to start. */
    }
  });
})(typeof window !== "undefined" ? window : globalThis);

// Keep /#ask-scout landing on the Ask box even if content above it shifts after load (e.g. live metrics).
(function () {
  if (typeof window === "undefined" || !window.document) return;
  function reanchor() {
    if (stop || location.hash !== "#ask-scout") return;
    var el = document.getElementById("ask-scout");
    if (!el) return;
    var top = el.getBoundingClientRect().top;
    var want = parseFloat(getComputedStyle(el).scrollMarginTop) || 0;
    if (Math.abs(top - want) > 8) el.scrollIntoView({ block: "start" });
  }
  var stop = false;
  ["touchstart", "wheel", "keydown"].forEach(function (ev) { window.addEventListener(ev, function () { stop = true; }, { once: true, passive: true }); });
  var tries = [150, 600, 1200, 2500];
  function run() {
    var nav = performance.getEntriesByType && performance.getEntriesByType("navigation")[0];
    var navType = nav && nav.type;
    if (navType === "reload" || navType === "back_forward") return;
    tries.forEach(function (t) { setTimeout(reanchor, t); });
  }
  if (document.readyState === "complete") run(); else window.addEventListener("load", run);
})();
