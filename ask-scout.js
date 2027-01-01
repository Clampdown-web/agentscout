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
    return { score: score, nameHits: nameHits, descHits: descHits };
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
        reason: picked.description || "",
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

  root.AskScoutRank = {
    wordsOf: wordsOf,
    rankAskScout: rankAskScout,
    escapeHtml: escapeHtml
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
            reason: pick.reason,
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
            description: shortDesc(pick.reason || tool.description || ""),
            use_cases: tool.use_cases || []
          };
        });
        var ctrl = typeof AbortController !== "undefined" ? new AbortController() : null;
        var timer = setTimeout(function () { if (ctrl) ctrl.abort(); }, 4000);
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
              reason: String(pick.reason).slice(0, 90),
              url: "tools/" + cand.slug + ".html"
            };
          });
        }).catch(function (err) {
          clearTimeout(timer);
          throw err;
        });
      }

      function renderPicks(question, picks) {
        var cards = picks.map(function (pick) {
          return (
            '<article class="ask-scout-card">' +
              "<h3>" + escapeHtml(pick.name) + "</h3>" +
              "<p>" + escapeHtml(pick.reason) + "</p>" +
              '<a class="ask-scout-pill" href="' + escapeHtml(pick.url) + '">View listing</a>' +
            "</article>"
          );
        }).join("");
        result.innerHTML =
          '<hr class="ask-scout-rule">' +
          '<p class="ask-scout-intro">Here are ' + picks.length + " picks for " + escapeHtml(question) + "</p>" +
          '<div class="ask-scout-grid">' + cards + "</div>" +
          '<div class="ask-scout-foot">' +
            "<span>Answers come from AgentScout's verified listings.</span>" +
            '<button type="button" class="ask-scout-again" id="ask-scout-again">Ask another</button>' +
          "</div>";
        result.hidden = false;
        box.classList.add("is-answered");
        again = document.getElementById("ask-scout-again");
        if (again) again.addEventListener("click", onAgain);
      }

      function onAgain() {
        clearAnswer();
        input.focus();
        input.select();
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
    } catch (err) {
      /* The homepage must keep working if Ask AgentScout fails to start. */
    }
  });
})(typeof window !== "undefined" ? window : globalThis);
