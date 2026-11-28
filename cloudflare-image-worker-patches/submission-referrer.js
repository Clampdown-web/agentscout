/**
 * External referrer on POST /submit for the agentscout-image worker.
 *
 * The live tool-submission handler (handleSubmit in index.js) is not in this
 * repo. Copy this file next to that handler and call it when the KV record
 * and the notification email are built. prompt-submit.js already does that
 * for type "prompt". Turnstile, origin checks, rate limits, and every
 * existing field check stay where they are. A missing or invalid referrer
 * is stored as "" and never rejects the submission.
 *
 * An older worker that only copies known keys ignores this extra JSON field
 * the same way it already ignores newsletter_optin and company. Shipping the
 * form first does not change those responses.
 */

export const REFERRER_MAX = 300;

function hostName(hostname) {
  return String(hostname || "").toLowerCase().replace(/\.$/, "");
}

/** True for agentscouthq.com, www, and any subdomain. Empty host counts as ours. */
export function isOwnReferrerHost(hostname) {
  const host = hostName(hostname);
  if (!host) return true;
  if (host === "agentscouthq.com" || host === "www.agentscouthq.com") return true;
  if (host.endsWith(".agentscouthq.com")) return true;
  return false;
}

/**
 * http(s) only, no userinfo, no hash, not our host, at most 300 characters.
 * Anything else, including a non-string, is "".
 */
export function sanitizeReferrer(value) {
  let raw = typeof value === "string" ? value.replace(/[\u0000-\u001f\u007f]/g, "").trim() : "";
  if (!raw) return "";
  if (raw.length > 2000) raw = raw.slice(0, 2000);
  let url;
  try { url = new URL(raw); } catch { return ""; }
  if (url.protocol !== "http:" && url.protocol !== "https:") return "";
  if (isOwnReferrerHost(url.hostname)) return "";
  url.username = "";
  url.password = "";
  url.hash = "";
  let out = url.toString();
  if (out.length > REFERRER_MAX) out = out.slice(0, REFERRER_MAX);
  if (/[\r\n]/.test(out)) return "";
  try {
    const again = new URL(out);
    if (again.protocol !== "http:" && again.protocol !== "https:") return "";
    if (isOwnReferrerHost(again.hostname)) return "";
  } catch {
    return "";
  }
  return out;
}

/** Copy every existing field and set referrer from the request body. */
export function attachSubmissionReferrer(record, body) {
  const next = record && typeof record === "object" && !Array.isArray(record) ? { ...record } : {};
  const source = body && typeof body === "object" && !Array.isArray(body) ? body.referrer : "";
  next.referrer = sanitizeReferrer(source);
  return next;
}

/** One plain-text line for the submission notification email. */
export function referrerEmailLine(value) {
  return `Referrer: ${sanitizeReferrer(value)}`;
}

/**
 * Add that line once. A body that already has a Referrer: line is unchanged,
 * so calling this twice does not duplicate it.
 */
export function appendReferrerEmailLine(text, value) {
  const line = referrerEmailLine(value);
  const body = String(text ?? "").replace(/\s+$/, "");
  const rows = body ? body.split("\n") : [];
  if (rows.some((row) => row.startsWith("Referrer:"))) return body;
  return body ? `${body}\n${line}` : line;
}
