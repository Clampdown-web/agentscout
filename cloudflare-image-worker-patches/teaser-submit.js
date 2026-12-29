import { sanitizeReferrer } from "./submission-referrer.js";
import { validateUrlShape } from "../cloudflare-api-worker/src/ssrf.js";
import { verifyTurnstileFailClosed } from "./security.js";

/**
 * Free teaser requests for the agentscout-image worker (api.agentscouthq.com).
 *
 * The worker source is not in this repo (see README.md). Copy this module next
 * to the entry file and call handleTeaserSubmit() from handleSubmit() BEFORE
 * prompt and tool validation. POST /submit is already origin-checked and
 * rate-limited by protect() in security.js.
 *
 * Automatic scoring is not available on this worker: there is no MCP protocol
 * tester and no visibility scorer in the image worker, and this module does
 * not add a mail provider or secret. A valid request is stored in the same
 * submissions KV as tool listings (`teaser:` keys) and forwarded to
 * support@agentscouthq.com so the team can email a basic score and one
 * finding within 2 business days.
 *
 * Turnstile is fail-closed here. protect() verifies teaser tokens even when
 * TURNSTILE_ENABLED is unset, then sets TEASER_TURNSTILE_OK so this module
 * does not spend the single-use token twice. A direct call without that flag
 * siteverifies again and rejects a missing token, a missing secret, or a
 * failed verify.
 */

export const TEASER_TYPES = ["mcp", "visibility"];
export const TEASER_SUBJECT = "Free teaser request";
export const TEASER_KEY_PREFIX = "teaser:";
export const TEASER_NOTIFY_TO = "support@agentscouthq.com";
export const TEASER_TTL_SECONDS = 90 * 24 * 60 * 60;
export const TEASER_DELIVERY = "Delivered within 2 business days";

const MAX_EMAIL = 120;
const MAX_TARGET = 300;
const MAX_TOKEN = 2048;
const EMAIL_RE = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;
const DOMAIN_RE = /^(?=.{1,253}$)(?!-)[a-z0-9-]{1,63}(?<!-)(\.(?!-)[a-z0-9-]{1,63}(?<!-))+$/;

function text(value) {
  return typeof value === "string" ? value.trim() : "";
}

function tooLong(value, max) {
  return value.length > max;
}

function bad(error) {
  return { ok: false, status: 400, error };
}

export function isTeaserSubmission(body) {
  return !!body && typeof body === "object" && !Array.isArray(body) && body.type === "teaser";
}

function publicHost(host) {
  const name = String(host || "").toLowerCase().replace(/\.$/, "");
  if (!name || name === "localhost" || name.endsWith(".localhost") || name.endsWith(".local")) return false;
  if (name.includes(":") || /^\d+\.\d+\.\d+\.\d+$/.test(name)) return false;
  return DOMAIN_RE.test(name);
}

function githubRepo(url) {
  const host = url.hostname.replace(/^www\./, "");
  if (host !== "github.com") return false;
  const parts = url.pathname.split("/").filter(Boolean);
  return parts.length >= 2 && /^[A-Za-z0-9_.-]+$/.test(parts[0]) && /^[A-Za-z0-9_.-]+$/.test(parts[1]);
}

export function normalizeMcpTarget(raw) {
  const value = text(raw);
  if (!value) return { error: "Please add the MCP server URL or GitHub repo." };
  if (tooLong(value, MAX_TARGET)) return { error: "The MCP server URL or repo is too long." };
  const shaped = validateUrlShape(value);
  if (shaped.error) return { error: "Please add a public MCP server URL or a github.com repo." };
  const url = shaped.url;
  if (!publicHost(url.hostname) && url.hostname.replace(/^www\./, "") !== "github.com") {
    return { error: "Please add a public MCP server URL or a github.com repo." };
  }
  if (url.hostname.replace(/^www\./, "") === "github.com" && !githubRepo(url)) {
    return { error: "Please add a github.com repo URL with an owner and a repository name." };
  }
  return { target: url.toString() };
}

export function normalizeVisibilityTarget(raw) {
  const value = text(raw);
  if (!value) return { error: "Please add the website domain." };
  if (tooLong(value, MAX_TARGET)) return { error: "The website domain is too long." };
  let host = value.toLowerCase();
  if (/^[a-z][a-z0-9+.-]*:\/\//i.test(value) || value.includes("/")) {
    const shaped = validateUrlShape(value);
    if (shaped.error) return { error: "Please add a public website domain, such as example.com." };
    host = shaped.url.hostname;
  }
  host = host.replace(/^www\./, "").replace(/\.$/, "");
  if (!publicHost(host)) return { error: "Please add a public website domain, such as example.com." };
  return { target: host };
}

export function validateTeaserSubmission(body, now = Date.now()) {
  if (!isTeaserSubmission(body)) return bad("Not a teaser request.");
  if (text(body.company)) return bad("Could not accept that request.");
  const email = text(body.email);
  if (!email) return bad("Please add your email.");
  if (tooLong(email, MAX_EMAIL) || !EMAIL_RE.test(email)) return bad("Please add a valid email.");
  const report = text(body.report).toLowerCase();
  if (!report) return bad("Please pick a report type.");
  if (!TEASER_TYPES.includes(report)) return bad("Please pick MCP or AI visibility.");
  const targetRaw = text(body.target);
  if (!targetRaw) {
    return bad(report === "mcp" ? "Please add the MCP server URL or GitHub repo." : "Please add the website domain.");
  }
  const normalized = report === "mcp" ? normalizeMcpTarget(targetRaw) : normalizeVisibilityTarget(targetRaw);
  if (normalized.error) return bad(normalized.error);
  const token = typeof body.turnstileToken === "string" ? body.turnstileToken : "";
  if (!token) return { ok: false, status: 403, error: "Bot check failed." };
  if (token.length > MAX_TOKEN) return { ok: false, status: 403, error: "Bot check failed." };
  return {
    ok: true,
    record: {
      type: "teaser",
      subject: TEASER_SUBJECT,
      ts: Math.floor(now / 1000),
      report,
      target: normalized.target,
      email,
      referrer: sanitizeReferrer(body.referrer),
      delivery: TEASER_DELIVERY,
      fulfill: "Email a basic score and one finding.",
    },
  };
}

export function teaserStorageKey(id) {
  return `${TEASER_KEY_PREFIX}${id}`;
}

function escapeHtml(value) {
  return String(value)
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#39;");
}

function reportLabel(report) {
  return report === "mcp" ? "MCP Server Test Report" : "AI Visibility Check";
}

export function buildTeaserNotificationEmail(record, key) {
  const lines = [
    ["Report", reportLabel(record.report)],
    ["Target", record.target],
    ["Requester email", record.email],
    ["Referrer", sanitizeReferrer(record.referrer)],
    ["Stored key", key],
    ["Submitted (unix)", String(record.ts)],
    ["Fulfill", record.fulfill],
    ["Delivery", record.delivery],
  ];
  const textBody = lines.map(([label, value]) => `${label}: ${value}`).join("\n");
  const rows = lines
    .map(([label, value]) => `<tr><th align="left">${escapeHtml(label)}</th><td>${escapeHtml(String(value))}</td></tr>`)
    .join("");
  const html = `<p>A free teaser was requested. Email a basic score and one finding to the requester within 2 business days.</p><table>${rows}</table>`;
  return { to: TEASER_NOTIFY_TO, subject: TEASER_SUBJECT, text: textBody, html };
}

export function buildTeaserReceiptEmail(record) {
  const label = reportLabel(record.report);
  const textBody = [
    `We received your free teaser request for the ${label}.`,
    `Target: ${record.target}`,
    "We will email a basic score and one finding within 2 business days.",
    "This is not an instant result.",
    "Questions: support@agentscouthq.com",
  ].join("\n");
  const html = `<p>We received your free teaser request for the ${escapeHtml(label)}.</p>`
    + `<p>Target: ${escapeHtml(record.target)}</p>`
    + "<p>We will email a basic score and one finding within 2 business days. This is not an instant result.</p>"
    + "<p>Questions: support@agentscouthq.com</p>";
  return { to: record.email, subject: "AgentScout teaser request received", text: textBody, html };
}

function newId() {
  if (typeof crypto !== "undefined" && typeof crypto.randomUUID === "function") {
    return crypto.randomUUID();
  }
  return `t-${Date.now().toString(36)}-${Math.floor(Math.random() * 0xffffffffffff).toString(36)}`;
}

export async function storeTeaserSubmission(kv, record, id = newId()) {
  if (!kv || typeof kv.put !== "function") throw new Error("teaser KV binding missing");
  const key = teaserStorageKey(id);
  await kv.put(key, JSON.stringify(record), { expirationTtl: TEASER_TTL_SECONDS });
  return key;
}

async function rejectTurnstile(body, env, request) {
  if (env && env.TEASER_TURNSTILE_OK === true) return null;
  if (!request) return { status: 403, error: "Bot check failed." };
  const blocked = await verifyTurnstileFailClosed(request, env || {});
  if (!blocked) return null;
  let error = "Bot check failed.";
  try {
    const data = await blocked.json();
    if (data && typeof data.error === "string" && data.error) error = data.error;
  } catch {
    /* keep the fail-closed message */
  }
  return { status: blocked.status || 403, error };
}

/**
 * Call at the top of handleSubmit, before prompt and tool validation:
 *
 *   const teaser = await handleTeaserSubmit(body, env.<submissions-KV>, Date.now(), sendMail, env, request);
 *   if (teaser.handled) return Response.json(teaser.body, { status: teaser.status });
 *
 * sendMail is the same helper tool submissions already use. No new secret.
 * Tool, update, and prompt submissions return { handled: false }.
 */
export async function handleTeaserSubmit(body, kv, now = Date.now(), mailer = null, env = null, request = null) {
  if (!isTeaserSubmission(body)) return { handled: false };
  const turnstile = await rejectTurnstile(body, env, request);
  if (turnstile) {
    return { handled: true, status: turnstile.status, body: { error: turnstile.error } };
  }
  const validated = validateTeaserSubmission(body, now);
  if (!validated.ok) {
    return { handled: true, status: validated.status, body: { error: validated.error } };
  }
  let key;
  try {
    key = await storeTeaserSubmission(kv, validated.record);
  } catch {
    return { handled: true, status: 503, body: { error: "Teaser storage is not configured." } };
  }
  let emailSent = false;
  let receiptSent = false;
  if (typeof mailer === "function") {
    try {
      await mailer(buildTeaserNotificationEmail(validated.record, key));
      emailSent = true;
    } catch {
      emailSent = false;
    }
    try {
      await mailer(buildTeaserReceiptEmail(validated.record));
      receiptSent = true;
    } catch {
      receiptSent = false;
    }
  }
  return {
    handled: true,
    status: 200,
    body: {
      ok: true,
      type: "teaser",
      key,
      report: validated.record.report,
      emailSent,
      receiptSent,
      delivery: TEASER_DELIVERY,
    },
  };
}
