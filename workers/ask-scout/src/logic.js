/* Pure Ask Scout helpers. No Cloudflare bindings, so unit tests can mock AI. */

export const MODEL = "@cf/ibm-granite/granite-4.0-h-micro";
export const DAILY_CAP = 800;
export const MAX_QUESTION = 200;
export const MAX_CANDIDATES = 30;
export const MAX_REASON = 90;

const ALLOWED_HOSTS = new Set([
  "agentscouthq.com",
  "www.agentscouthq.com",
  "localhost",
  "127.0.0.1",
]);

export function utcDay(now = new Date()) {
  return now.toISOString().slice(0, 10);
}

export function normalizeQuestion(question) {
  return String(question || "")
    .toLowerCase()
    .replace(/\s+/g, " ")
    .trim()
    .slice(0, MAX_QUESTION);
}

export function hostAllowed(value) {
  if (!value) return false;
  try {
    const host = new URL(value).hostname.toLowerCase();
    return ALLOWED_HOSTS.has(host);
  } catch {
    return false;
  }
}

export function originAllowed(request) {
  const origin = request.headers.get("Origin");
  const referer = request.headers.get("Referer");
  if (origin) return hostAllowed(origin);
  if (referer) return hostAllowed(referer);
  return false;
}

export function cleanCandidate(raw) {
  if (!raw || typeof raw !== "object") return null;
  const slug = String(raw.slug || "").trim().toLowerCase();
  const name = String(raw.name || "").trim();
  if (!/^[a-z0-9][a-z0-9-]{0,80}$/.test(slug) || !name) return null;
  const useCases = Array.isArray(raw.use_cases)
    ? raw.use_cases.map((item) => String(item || "").trim()).filter(Boolean).slice(0, 8)
    : [];
  return {
    slug,
    name: name.slice(0, 120),
    category: String(raw.category || "").trim().slice(0, 80),
    description: String(raw.description || "").trim().slice(0, 240),
    use_cases: useCases,
  };
}

export function parseBody(body) {
  const question = normalizeQuestion(body && body.question);
  if (!question) return { error: "empty-question" };
  if (String((body && body.question) || "").length > MAX_QUESTION) return { error: "question-too-long" };
  const incoming = Array.isArray(body && body.candidates) ? body.candidates : [];
  if (!incoming.length) return { error: "no-candidates" };
  if (incoming.length > MAX_CANDIDATES) return { error: "too-many-candidates" };
  const seen = new Set();
  const candidates = [];
  for (const raw of incoming) {
    const row = cleanCandidate(raw);
    if (!row || seen.has(row.slug)) continue;
    seen.add(row.slug);
    candidates.push(row);
  }
  if (candidates.length < 4) return { error: "no-candidates" };
  return { question, candidates };
}

export function cacheKey(question, candidates) {
  const slugs = candidates.map((row) => row.slug).slice().sort().join(",");
  return `https://ask-scout.cache/${encodeURIComponent(question)}/${encodeURIComponent(slugs)}`;
}

export function buildPrompt(question, candidates) {
  const lines = candidates.map((row, index) => {
    const uses = row.use_cases.length ? ` Uses: ${row.use_cases.join(", ")}.` : "";
    return `${index + 1}. slug=${row.slug} | ${row.name} | ${row.category} | ${row.description}${uses}`;
  });
  return [
    "Pick the 4 best tools for the question.",
    "Use ONLY the candidates below. Do not invent tools or slugs.",
    "For each pick write one plain reason, at most 90 characters.",
    "The reason must stay within that candidate's description or use cases. No hype.",
    'Reply with JSON only: {"picks":[{"slug":"...","reason":"..."}]}',
    `Question: ${question}`,
    "Candidates:",
    ...lines,
  ].join("\n");
}

export function stripModelNoise(text) {
  return String(text || "")
    .replace(/<think>[\s\S]*?<\/think>/gi, " ")
    .replace(/<\/?think>/gi, " ")
    .replace(/<reasoning>[\s\S]*?<\/reasoning>/gi, " ")
    .replace(/<\/?reasoning>/gi, " ");
}

export function cleanReason(reason) {
  return stripModelNoise(reason)
    .replace(/\b(?:MIT|Apache-2\.0|Apache 2\.0|BSD-3(?:-Clause)?|BSD-2|GPL-3\.0|AGPL-3\.0)(?:-licensed)?\b/gi, "")
    .replace(/\bopen[- ]source(?:\s+library|\s+framework)?\b/gi, "")
    .replace(/\s+/g, " ")
    .replace(/^[\s,;:.-]+|[\s,;:.-]+$/g, "")
    .trim();
}

export function sanitizeReason(reason, toolName) {
  let text = cleanReason(reason);
  const name = String(toolName || "").trim();
  if (name) {
    const escaped = name.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
    text = text.replace(new RegExp("^" + escaped + "\\s+is\\s+", "i"), "");
  }
  text = text
    .replace(/\b(?:a|an)\s+,/gi, "")
    .replace(/\s+([,.;:!?])/g, "$1")
    .replace(/\s+/g, " ")
    .replace(/^[\s,;:.-]+/, "")
    .trim();
  if (!text) return "";
  return text.charAt(0).toUpperCase() + text.slice(1);
}

export function extractJson(text) {
  const raw = stripModelNoise(text);
  const start = raw.indexOf("{");
  const end = raw.lastIndexOf("}");
  if (start < 0 || end <= start) return null;
  try {
    return JSON.parse(raw.slice(start, end + 1));
  } catch {
    return null;
  }
}

function reasonOk(reason, candidate) {
  const text = cleanReason(reason);
  if (!text || text.length > MAX_REASON) return "";
  const hay = `${candidate.description} ${candidate.use_cases.join(" ")} ${candidate.category} ${candidate.name}`.toLowerCase();
  const words = text.toLowerCase().split(/[^a-z0-9+]+/).filter((word) => word.length > 3);
  const grounded = words.filter((word) => hay.includes(word)).length;
  if (words.length && grounded === 0) return "";
  const cleaned = sanitizeReason(text, candidate.name);
  if (!cleaned || cleaned.length > MAX_REASON) return "";
  return cleaned;
}

export function collectPicks(modelText, candidates) {
  const parsed = extractJson(modelText);
  const rows = parsed && Array.isArray(parsed.picks) ? parsed.picks : [];
  const bySlug = new Map(candidates.map((row) => [row.slug, row]));
  const picks = [];
  const seen = new Set();
  for (const row of rows) {
    const slug = String((row && row.slug) || "").trim().toLowerCase();
    const candidate = bySlug.get(slug);
    if (!candidate || seen.has(slug)) continue;
    const reason = reasonOk(row && row.reason, candidate);
    if (!reason) continue;
    seen.add(slug);
    picks.push({
      slug: candidate.slug,
      name: candidate.name,
      reason,
      url: `/tools/${candidate.slug}.html`,
    });
    if (picks.length === 4) break;
  }
  return picks;
}

export function validatePicks(modelText, candidates) {
  const picks = collectPicks(modelText, candidates);
  return picks.length === 4 ? picks : null;
}

function clipKeywordReason(text) {
  const value = cleanReason(text);
  if (!value) return "";
  if (value.length <= MAX_REASON) return value;
  const cut = value.slice(0, MAX_REASON);
  const space = cut.lastIndexOf(" ");
  return (space >= 24 ? cut.slice(0, space) : cut).replace(/[.,;:]+$/, "").trim();
}

export function keywordReason(candidate) {
  const desc = String((candidate && candidate.description) || "").replace(/\s+/g, " ").trim();
  const use = candidate && candidate.use_cases && candidate.use_cases[0] ? String(candidate.use_cases[0]).trim() : "";
  const clause = desc.split(/[.;]/)[0].trim();
  const reason = sanitizeReason(clause || use || desc || (candidate && candidate.category) || (candidate && candidate.name) || "", candidate && candidate.name);
  if (!reason || reason.length <= MAX_REASON) return reason;
  const cut = reason.slice(0, MAX_REASON);
  const space = cut.lastIndexOf(" ");
  return (space >= 24 ? cut.slice(0, space) : cut).replace(/[.,;:]+$/, "").trim();
}

function messageText(message) {
  if (!message) return "";
  if (typeof message === "string") return message;
  if (typeof message.content === "string") return message.content;
  if (Array.isArray(message.content)) {
    return message.content.map((part) => (typeof part === "string" ? part : part && part.text) || "").join(" ");
  }
  return "";
}

export function modelText(result) {
  if (!result) return "";
  if (typeof result === "string") return stripModelNoise(result);
  if (typeof result.response === "string") return stripModelNoise(result.response);
  if (result.result && typeof result.result.response === "string") return stripModelNoise(result.result.response);
  const choice = result.choices && result.choices[0];
  const fromChoice = messageText(choice && choice.message) || (choice && choice.text) || "";
  if (fromChoice) return stripModelNoise(fromChoice);
  return "";
}
