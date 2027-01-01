/* Ask Scout model routing. Pure helpers plus a bounded fallback chain. */

import { buildPrompt, collectPicks, keywordReason, modelText } from "./logic.js";

export const DEFAULTS = {
  simpleModel: "@cf/ibm-granite/granite-4.0-h-micro",
  hardModel: "@cf/deepseek-ai/deepseek-v4.1-flash-1214",
  fallbackModel: "@cf/openai/gpt-oss-20b",
  dailyCap: 800,
  paidCap: 500,
  simpleMaxWords: 6,
  simpleMaxChars: 50,
  strongScore: 8,
  totalTimeoutMs: 4000,
  hardTimeoutMs: 1600,
  fallbackTimeoutMs: 1200,
  simpleTimeoutMs: 3600,
};

const STOP = new Set([
  "a", "an", "the", "for", "to", "of", "and", "or", "best", "which", "what",
  "ai", "that", "with", "in", "on", "my", "me", "i", "need", "want", "find",
  "tool", "tools", "agent", "agents",
]);

export function readConfig(env = {}) {
  const num = (value, fallback) => {
    const n = Number(value);
    return Number.isFinite(n) && n > 0 ? n : fallback;
  };
  return {
    simpleModel: String(env.ASK_MODEL_SIMPLE || DEFAULTS.simpleModel),
    hardModel: String(env.ASK_MODEL_HARD || DEFAULTS.hardModel),
    fallbackModel: String(env.ASK_MODEL_FALLBACK || DEFAULTS.fallbackModel),
    dailyCap: num(env.ASK_DAILY_CAP, DEFAULTS.dailyCap),
    paidCap: num(env.ASK_PAID_CAP, DEFAULTS.paidCap),
    simpleMaxWords: num(env.ASK_SIMPLE_MAX_WORDS, DEFAULTS.simpleMaxWords),
    simpleMaxChars: num(env.ASK_SIMPLE_MAX_CHARS, DEFAULTS.simpleMaxChars),
    strongScore: num(env.ASK_STRONG_SCORE, DEFAULTS.strongScore),
    totalTimeoutMs: num(env.ASK_TIMEOUT_MS, DEFAULTS.totalTimeoutMs),
    hardTimeoutMs: num(env.ASK_TIMEOUT_HARD_MS, DEFAULTS.hardTimeoutMs),
    fallbackTimeoutMs: num(env.ASK_TIMEOUT_FALLBACK_MS, DEFAULTS.fallbackTimeoutMs),
    simpleTimeoutMs: num(env.ASK_TIMEOUT_SIMPLE_MS, DEFAULTS.simpleTimeoutMs),
  };
}

export function queryTerms(question) {
  const text = String(question || "").toLowerCase()
    .replace(/visual studio code/g, "vscode")
    .replace(/vs\.?\s*code/g, "vscode");
  const seen = new Set();
  const terms = [];
  for (const word of text.split(/[^a-z0-9+]+/)) {
    if (!word || word.length < 2 || STOP.has(word) || seen.has(word)) continue;
    seen.add(word);
    terms.push(word);
  }
  return terms;
}

export function candidateScore(question, candidate) {
  const terms = queryTerms(question);
  const fold = (value) => String(value || "").toLowerCase()
    .replace(/visual studio code/g, "vscode")
    .replace(/vs\.?\s*code/g, "vscode");
  const name = fold(candidate.name);
  const cat = fold(candidate.category);
  const desc = fold(candidate.description);
  const uses = fold((candidate.use_cases || []).join(" "));
  let score = 0;
  let matched = 0;
  for (const term of terms) {
    const inName = name.includes(term) || cat.includes(term);
    const inUse = uses.includes(term);
    const inDesc = desc.includes(term);
    if (inName) score += 8;
    if (inUse) score += 4;
    if (inDesc) score += 2;
    if (inName || inUse || inDesc) matched += 1;
  }
  if (terms.length > 1 && matched === terms.length) score += 12;
  return { score, matched, terms: terms.length };
}

export function keywordStrength(question, candidates, strongScore = DEFAULTS.strongScore) {
  const ranked = candidates
    .map((candidate) => candidateScore(question, candidate))
    .sort((a, b) => b.score - a.score);
  const top = ranked[0] || { score: 0, matched: 0, terms: 0 };
  const second = ranked[1] || { score: 0 };
  const allTerms = top.terms > 0 && top.matched === top.terms;
  const clearLead = top.score >= second.score + 4 || second.score === 0;
  return { top: top.score, second: second.score, allTerms, clearLead, strong: top.score >= strongScore && allTerms };
}

export function isMultiRequirement(question) {
  const text = String(question || "").toLowerCase();
  if (/[,;]/.test(text)) return true;
  if (/\b(and|or|plus|also|without)\b/.test(text)) return true;
  return queryTerms(text).length > 3;
}

export function isSimpleQuestion(question, candidates, config = DEFAULTS) {
  const text = String(question || "").trim();
  const words = text.split(/\s+/).filter(Boolean);
  if (words.length > config.simpleMaxWords || text.length > config.simpleMaxChars) return false;
  if (isMultiRequirement(text)) return false;
  return keywordStrength(text, candidates, config.strongScore).strong;
}

export function paidModel(model, config) {
  return model === config.hardModel || model === config.fallbackModel;
}

export function resolveOverride(request, env, config) {
  const secret = String((env && env.ASK_OVERRIDE_TOKEN) || "");
  if (!secret) return "";
  const token = request.headers.get("X-Ask-Token") || "";
  if (!token || token.length !== secret.length) return "";
  let diff = 0;
  for (let i = 0; i < secret.length; i++) diff |= token.charCodeAt(i) ^ secret.charCodeAt(i);
  if (diff !== 0) return "";
  const asked = String(request.headers.get("X-Ask-Model") || "").trim();
  const aliases = {
    simple: config.simpleModel,
    granite: config.simpleModel,
    hard: config.hardModel,
    deepseek: config.hardModel,
    fallback: config.fallbackModel,
    gpt: config.fallbackModel,
    oss: config.fallbackModel,
  };
  if (aliases[asked]) return aliases[asked];
  if (asked === config.simpleModel || asked === config.hardModel || asked === config.fallbackModel) return asked;
  return "";
}

export function planModels(question, candidates, config, options = {}) {
  const paidCapped = Boolean(options.paidCapped);
  const override = options.override || "";
  if (override) {
    const chain = [override];
    if (override !== config.fallbackModel && paidModel(override, config)) chain.push(config.fallbackModel);
    if (override !== config.simpleModel) chain.push(config.simpleModel);
    return { kind: "override", chain: unique(chain) };
  }
  if (paidCapped) {
    return { kind: "paid-cap", chain: [config.simpleModel] };
  }
  if (isSimpleQuestion(question, candidates, config)) {
    return { kind: "simple", chain: [config.simpleModel, config.fallbackModel] };
  }
  return { kind: "hard", chain: [config.hardModel, config.fallbackModel, config.simpleModel] };
}

export function rankKeywordPicks(question, candidates, limit = 4) {
  const ranked = (candidates || [])
    .map((candidate, index) => ({
      candidate,
      index,
      score: candidateScore(question, candidate).score,
    }))
    .sort((a, b) => b.score - a.score || a.index - b.index);
  const picks = [];
  for (const row of ranked) {
    const candidate = row.candidate;
    if (!candidate || !candidate.slug) continue;
    const reason = keywordReason(candidate);
    if (!reason) continue;
    picks.push({
      slug: candidate.slug,
      name: candidate.name,
      reason,
      url: `/tools/${candidate.slug}.html`,
    });
    if (picks.length === limit) break;
  }
  return picks;
}

export function topUpPicks(existing, question, candidates) {
  const picks = Array.isArray(existing) ? existing.slice(0, 4) : [];
  const seen = new Set(picks.map((row) => row.slug));
  for (const extra of rankKeywordPicks(question, candidates, (candidates || []).length)) {
    if (seen.has(extra.slug)) continue;
    picks.push(extra);
    seen.add(extra.slug);
    if (picks.length === 4) break;
  }
  return picks.length === 4 ? picks : null;
}

function unique(items) {
  return items.filter((item, index) => item && items.indexOf(item) === index);
}

export function modelRequest(model, question, candidates, config) {
  const body = {
    messages: [
      { role: "system", content: "You rank directory listings and reply with JSON only. Do not include reasoning tags." },
      { role: "user", content: buildPrompt(question, candidates) },
    ],
    temperature: 0.1,
    max_tokens: 280,
  };
  if (model === config.hardModel) body.reasoning_effort = "none";
  if (model === config.fallbackModel) {
    body.reasoning_effort = "low";
    body.max_tokens = 400;
  }
  return body;
}

export function timeoutFor(model, config, remainingMs) {
  let budget = config.simpleTimeoutMs;
  if (model === config.hardModel) budget = config.hardTimeoutMs;
  if (model === config.fallbackModel) budget = config.fallbackTimeoutMs;
  return Math.max(200, Math.min(budget, remainingMs));
}

export async function withTimeout(promise, ms) {
  let timer;
  try {
    return await Promise.race([
      promise,
      new Promise((_, reject) => {
        timer = setTimeout(() => reject(new Error("timeout")), ms);
      }),
    ]);
  } finally {
    clearTimeout(timer);
  }
}

export async function runModelChain(options) {
  const { ai, question, candidates, config, chain, reservePaid } = options;
  const started = Date.now();
  const errors = [];
  let paidReserved = false;
  for (const model of chain) {
    const remaining = config.totalTimeoutMs - (Date.now() - started);
    if (remaining < 200) break;
    if (paidModel(model, config) && reservePaid) {
      if (!paidReserved) {
        const allowed = await reservePaid(model);
        if (!allowed) continue;
        paidReserved = true;
      }
    }
    try {
      const result = await withTimeout(
        ai.run(model, modelRequest(model, question, candidates, config)),
        timeoutFor(model, config, remaining),
      );
      const found = collectPicks(modelText(result), candidates);
      if (found.length === 4) return { picks: found, model, errors, source: "ai" };
      if (found.length > 0) {
        const topped = topUpPicks(found, question, candidates);
        if (topped) return { picks: topped, model, errors, source: "ai" };
      }
      errors.push({ model, error: "invalid-ai" });
    } catch (err) {
      errors.push({ model, error: String((err && err.message) || "ai-failed") });
    }
  }
  const fallback = topUpPicks([], question, candidates);
  if (fallback) return { picks: fallback, model: "", errors, source: "keyword" };
  return { picks: null, model: "", errors, source: "" };
}
