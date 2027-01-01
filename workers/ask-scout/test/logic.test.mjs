import test from "node:test";
import assert from "node:assert/strict";
import {
  cacheKey,
  cleanReason,
  originAllowed,
  parseBody,
  sanitizeReason,
  validatePicks,
} from "../src/logic.js";

const candidates = [
  { slug: "cline", name: "Cline", category: "coding", description: "Open-source coding agent that runs as a VS Code extension.", use_cases: ["write code"] },
  { slug: "kilo-code", name: "Kilo Code", category: "coding", description: "Open-source coding agent for VS Code, JetBrains, and the command line.", use_cases: ["write code"] },
  { slug: "roo-code", name: "Roo Code", category: "coding", description: "Coding agent for VS Code that plans and edits a project.", use_cases: ["write code"] },
  { slug: "continue", name: "Continue", category: "coding", description: "Open-source coding assistant for VS Code and JetBrains.", use_cases: ["write code"] },
  { slug: "scrapling", name: "Scrapling", category: "browser/computer use", description: "Python web-scraping framework.", use_cases: ["research the web"] },
];

test("parseBody caps question length and candidate count", () => {
  assert.equal(parseBody({ question: "x".repeat(201), candidates }).error, "question-too-long");
  assert.equal(parseBody({ question: "coding agent", candidates: candidates.concat(candidates, candidates, candidates, candidates, candidates, candidates) }).error, "too-many-candidates");
  const ok = parseBody({ question: "  Coding Agent for VS Code ", candidates });
  assert.equal(ok.question, "coding agent for vs code");
  assert.equal(ok.candidates.length, 5);
});

test("validatePicks keeps only candidate slugs and grounded reasons", () => {
  const text = JSON.stringify({
    picks: [
      { slug: "made-up", reason: "Invented tool" },
      { slug: "cline", reason: "Coding agent that runs as a VS Code extension." },
      { slug: "kilo-code", reason: "Coding agent for VS Code and the command line." },
      { slug: "roo-code", reason: "Coding agent for VS Code that plans and edits." },
      { slug: "continue", reason: "Coding assistant for VS Code and JetBrains." },
    ],
  });
  const picks = validatePicks(text, candidates);
  assert.equal(picks.length, 4);
  assert.deepEqual(picks.map((row) => row.slug), ["cline", "kilo-code", "roo-code", "continue"]);
  assert.ok(picks.every((row) => row.url === `/tools/${row.slug}.html`));
});

test("validatePicks capitalizes a lowercase reason", () => {
  const text = JSON.stringify({
    picks: [
      { slug: "cline", reason: "coding agent that runs as a VS Code extension." },
      { slug: "kilo-code", reason: "Coding agent for VS Code and the command line." },
      { slug: "roo-code", reason: "Coding agent for VS Code that plans and edits." },
      { slug: "continue", reason: "Coding assistant for VS Code and JetBrains." },
    ],
  });
  const picks = validatePicks(text, candidates);
  assert.equal(picks[0].reason, "Coding agent that runs as a VS Code extension");
});

test("Anarlog listing words such as open-source stay in the reason", () => {
  const description = "Anarlog is an open-source, local-first app for AI meeting notes, offered as an alternative to Granola. It takes notes without sending a bot into the call: it listens to your device audio, can transcribe on your machine, and keeps the notes in a local database. It runs on macOS, with Linux and Windows builds in beta. Its MCP server lets AI agents search your notes, summaries and transcripts, and a local API, command line and webhooks are included. The free plan covers local notes, and a paid Pro plan adds hosted transcription and collaboration.";
  assert.match(cleanReason(description), /open-source/);
  const reason = sanitizeReason(description.split(".")[0], "Anarlog");
  assert.match(reason, /open-source/);
  assert.equal(reason.startsWith("Anarlog"), false);
  assert.equal(sanitizeReason("Anarlog is an , local-first app for AI meeting notes", "Anarlog"), "Local-first app for AI meeting notes");
});

test("validatePicks drops hype that is not in the listing", () => {
  const text = JSON.stringify({
    picks: [
      { slug: "cline", reason: "The undisputed galaxy-brain champion of everything." },
      { slug: "kilo-code", reason: "Coding agent for VS Code and the command line." },
      { slug: "roo-code", reason: "Coding agent for VS Code that plans and edits." },
      { slug: "continue", reason: "Coding assistant for VS Code and JetBrains." },
    ],
  });
  assert.equal(validatePicks(text, candidates), null);
});

test("origin check accepts AgentScout and local test hosts", () => {
  const good = new Request("https://agentscouthq.com/api/ask-scout", {
    method: "POST",
    headers: { Origin: "https://agentscouthq.com" },
  });
  const bad = new Request("https://agentscouthq.com/api/ask-scout", {
    method: "POST",
    headers: { Origin: "https://evil.example" },
  });
  assert.equal(originAllowed(good), true);
  assert.equal(originAllowed(bad), false);
});

test("cache key ignores candidate order", () => {
  const a = cacheKey("voice agent", candidates);
  const b = cacheKey("voice agent", candidates.slice().reverse());
  assert.equal(a, b);
});

test("mocked AI binding output is validated before it is trusted", async () => {
  const AI = {
    async run() {
      return {
        response: JSON.stringify({
          picks: [
            { slug: "cline", reason: "Coding agent that runs as a VS Code extension." },
            { slug: "kilo-code", reason: "Coding agent for VS Code and the command line." },
            { slug: "not-a-candidate", reason: "Should be dropped." },
            { slug: "roo-code", reason: "Coding agent for VS Code that plans and edits." },
            { slug: "continue", reason: "Coding assistant for VS Code and JetBrains." },
          ],
        }),
      };
    },
  };
  const result = await AI.run();
  const picks = validatePicks(result.response, candidates);
  assert.equal(picks.length, 4);
  assert.ok(!picks.some((row) => row.slug === "not-a-candidate"));
});
