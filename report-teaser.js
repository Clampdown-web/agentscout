/* Free teaser form on the paid report pages. Turnstile stays in submit-turnstile.js. */
(function (root) {
  var SUBMIT_URLS = [
    "https://api.agentscouthq.com/submit",
    "https://agentscout-image.agentscouthq.workers.dev/submit"
  ];
  var EMAIL_RE = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;
  var DOMAIN_RE = /^(?=.{1,253}$)(?!-)[a-z0-9-]{1,63}(?<!-)(\.(?!-)[a-z0-9-]{1,63}(?<!-))+$/;

  function $(id) {
    return document.getElementById(id);
  }

  function val(id) {
    var el = $(id);
    return el ? String(el.value || "").trim() : "";
  }

  function publicHost(host) {
    var name = String(host || "").toLowerCase().replace(/\.$/, "");
    if (!name || name === "localhost" || name.slice(-10) === ".localhost" || name.slice(-6) === ".local") return false;
    if (name.indexOf(":") >= 0 || /^\d+\.\d+\.\d+\.\d+$/.test(name)) return false;
    return DOMAIN_RE.test(name);
  }

  function parseUrl(raw) {
    var value = String(raw || "").trim();
    if (!value) return null;
    if (!/^https?:\/\//i.test(value)) value = "https://" + value;
    try {
      var url = new URL(value);
      if (url.protocol !== "http:" && url.protocol !== "https:") return null;
      if (url.username || url.password) return null;
      return url;
    } catch (e) {
      return null;
    }
  }

  function mcpTargetOk(raw) {
    if (!raw || raw.length > 300) return false;
    var url = parseUrl(raw);
    if (!url) return false;
    var host = url.hostname.replace(/^www\./, "").toLowerCase();
    if (host === "github.com") {
      var parts = url.pathname.split("/").filter(Boolean);
      return parts.length >= 2;
    }
    return publicHost(url.hostname);
  }

  function visibilityTargetOk(raw) {
    if (!raw || raw.length > 300) return false;
    var host = raw.toLowerCase();
    if (/^[a-z][a-z0-9+.-]*:\/\//i.test(raw) || raw.indexOf("/") >= 0) {
      var url = parseUrl(raw);
      if (!url) return false;
      host = url.hostname;
    }
    host = host.replace(/^www\./, "").replace(/\.$/, "");
    return publicHost(host);
  }

  function clientError() {
    var email = val("teaser-email");
    var report = val("teaser-report");
    var target = val("teaser-target");
    if (val("company")) return "Could not accept that request.";
    if (!email) return "Please add your email.";
    if (email.length > 120 || !EMAIL_RE.test(email)) return "Please add a valid email.";
    if (!report) return "Please pick a report type.";
    if (report !== "mcp" && report !== "visibility") return "Please pick MCP or AI visibility.";
    if (!target) {
      return report === "mcp" ? "Please add the MCP server URL or GitHub repo." : "Please add the website domain.";
    }
    if (report === "mcp" && !mcpTargetOk(target)) return "Please add a public MCP server URL or a github.com repo.";
    if (report === "visibility" && !visibilityTargetOk(target)) return "Please add a public website domain, such as example.com.";
    return "";
  }

  function setTargetLabel() {
    var report = val("teaser-report");
    var label = $("teaser-target-label");
    var input = $("teaser-target");
    if (!label || !input) return;
    if (report === "visibility") {
      label.textContent = "Website domain";
      input.placeholder = "example.com";
    } else {
      label.textContent = "MCP server URL or GitHub repo";
      input.placeholder = "https://example.com/mcp or https://github.com/org/repo";
    }
  }

  function start() {
    var form = $("sf");
    if (!form || form.dataset.teaserBound) return;
    form.dataset.teaserBound = "1";
    if (root.AgentScoutTurnstile) root.AgentScoutTurnstile.start();
    var report = $("teaser-report");
    if (report) report.addEventListener("change", setTargetLabel);
    setTargetLabel();
    form.addEventListener("submit", function (event) {
      event.preventDefault();
      var err = $("serr");
      var bad = clientError();
      if (err) err.textContent = bad;
      if (bad) return;
      var ts = root.AgentScoutTurnstile ? root.AgentScoutTurnstile.readToken() : "";
      if (!ts) {
        if (err) err.textContent = root.AgentScoutTurnstile ? root.AgentScoutTurnstile.missingTokenText() : "Please complete the quick check above, then press Submit.";
        try { root.AgentScoutTurnstile && root.AgentScoutTurnstile.reveal(); } catch (e) {}
        return;
      }
      var btn = $("sbtn");
      if (btn) btn.disabled = true;
      var body = JSON.stringify({
        type: "teaser",
        report: val("teaser-report"),
        target: val("teaser-target"),
        email: val("teaser-email"),
        company: val("company"),
        referrer: document.referrer || "",
        turnstileToken: ts
      });
      root.AgentScoutTurnstile.postJson(SUBMIT_URLS, body).then(function () {
        form.hidden = true;
        var done = $("teaser-done");
        if (done) done.hidden = false;
      }).catch(function (failure) {
        if (btn) btn.disabled = false;
        if (err) err.textContent = root.AgentScoutTurnstile ? root.AgentScoutTurnstile.submitFailureText(failure && failure.message) : "We could not send it right now.";
        try { root.AgentScoutTurnstile && root.AgentScoutTurnstile.invalidate(); } catch (e) {}
      });
    });
  }

  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", start);
  else start();

  root.AgentScoutTeaser = {
    clientError: clientError,
    mcpTargetOk: mcpTargetOk,
    visibilityTargetOk: visibilityTargetOk
  };
})(typeof globalThis !== "undefined" ? globalThis : this);
