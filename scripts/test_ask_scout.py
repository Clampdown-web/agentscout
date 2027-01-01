#!/usr/bin/env python3
"""Ask AgentScout ranks the homepage tools.json catalog and keeps the box intact."""
from __future__ import annotations

import json
import os
import subprocess
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

QUESTIONS = (
    "browser agent for scraping",
    "coding agent for VS Code",
    "MCP server for Postgres",
    "voice agent",
    "evals and observability",
)


def _health():
    hidden, unavailable = {}, {}
    path = os.path.join(ROOT, "data", "link_health.json")
    tools = json.load(open(path, encoding="utf-8")).get("tools") or {}
    for slug, row in tools.items():
        if row.get("resolved_on") or row.get("classification") == "ok":
            continue
        if row.get("hidden_since"):
            hidden[slug] = 1
        if row.get("unavailable_since"):
            unavailable[slug] = 1
    return {"hidden": hidden, "unavailable": unavailable}


class AskScoutTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import build_ask_scout
        build_ask_scout.run()
        cls.home = open(os.path.join(ROOT, "index.html"), encoding="utf-8").read()
        cls.tools = json.load(open(os.path.join(ROOT, "tools.json"), encoding="utf-8"))
        cls.health = _health()

    def test_homepage_has_one_box_between_traffic_and_search(self):
        html = self.home
        self.assertEqual(html.count('id="ask-scout"'), 1)
        self.assertIn('Ask</span> <span class="ask-scout-agent">Agent</span><span class="ask-scout-scout">Scout</span>', html)
        self.assertIn("Ask what you should use to build, and we'll suggest the 4 best-fit tools.", html)
        self.assertNotIn("Ask what you should use to build, and we'll suggest a tool.", html)
        self.assertNotIn("Ask which AI agent tool fits your job", html)
        self.assertIn("e.g. build a voice agent", html)
        self.assertNotIn("e.g. best voice agent", html)
        self.assertNotIn("e.g. best browser agent for scraping", html)
        js = open(os.path.join(ROOT, "ask-scout.js"), encoding="utf-8").read()
        self.assertIn("ask-scout-foot-break", js)
        self.assertIn("Answers come from AgentScout's", js)
        self.assertIn("AI and verified listings.", js)
        self.assertNotIn("Answers come from AgentScout's verified listings.", js)
        self.assertIn("Clear all", js)
        self.assertIn('aria-label="Clear all"', js)
        self.assertNotIn("Clear answers", js)
        self.assertNotIn("Ask another", js)
        self.assertNotIn("Clear all.", js)
        again = js[js.find("function onAgain()"):js.find("function restoreSavedAnswer()")]
        self.assertIn('input.value = "";', again)
        self.assertIn("input.focus();", again)
        self.assertNotIn("input.select();", again)
        self.assertIn("dropSavedAnswer();", again)
        self.assertIn("sessionStorage.removeItem(SAVE_KEY)", js)
        self.assertIn('window.addEventListener("pageshow"', js)
        self.assertIn("restoreSavedAnswer();", js)
        ask = js[js.find("function ask()"):js.find('form.addEventListener("submit"')]
        self.assertLess(ask.find("dropSavedAnswer();"), ask.find("loadHomepageTools()"))
        self.assertIn("writeSavedAnswer(question, picks);", js)
        css = open(os.path.join(ROOT, "ask-scout.css"), encoding="utf-8").read()
        self.assertIn("ask-scout-foot-break { display: none; }", css)
        self.assertIn("ask-scout-foot-break { display: block; }", css)
        self.assertIn("white-space: nowrap;", css)
        self.assertIn("backdrop-filter: blur(6px);", css)
        self.assertIn("linear-gradient(92deg, #38bdf8 0%, #22d3ee 100%)", css)
        self.assertIn("linear-gradient(92deg, #0369a1 0%, #0284c7 100%)", css)
        self.assertIn('<button type="submit" class="btn primary">Ask</button>', html)
        self.assertNotIn("ask-scout-form\"><button", html)
        hero = html.find("<!--/hero-stats-->")
        box = html.find('id="ask-scout"')
        search = html.find('<form class="spanel"')
        self.assertTrue(0 <= hero < box < search)
        self.assertIn("ask-scout.css", html)
        self.assertIn("ask-scout.js", html)
        self.assertIn("window.ASTools=tools;window.ASHealth=LH;", html)
        self.assertIn("window.loadCatalog=loadCatalog;", html)
        self.assertNotIn("ask-scout-index.json", html)
        self.assertNotIn("api/tools.json", html)
        self.assertIn("AgentScout", html[html.find("<title>"):html.find("</title>")])

    def test_questions_return_four_real_listings(self):
        script = r"""
const fs = require("fs");
const rank = require("./ask-scout.js");
const tools = JSON.parse(fs.readFileSync("tools.json", "utf8"));
const health = JSON.parse(process.argv[1]);
const questions = process.argv.slice(2);
const out = {};
for (const q of questions) out[q] = rank.rankAskScout(q, tools, 4, health);
process.stdout.write(JSON.stringify(out));
"""
        proc = subprocess.run(
            ["node", "-e", script, json.dumps(self.health), *QUESTIONS],
            cwd=ROOT,
            check=True,
            capture_output=True,
            text=True,
        )
        data = json.loads(proc.stdout)
        for question in QUESTIONS:
            picks = data[question]
            self.assertEqual(len(picks), 4, question)
            for pick in picks:
                path = os.path.join(ROOT, "tools", pick["slug"] + ".html")
                self.assertTrue(os.path.exists(path), pick["slug"])
                self.assertEqual(pick["url"], "tools/" + pick["slug"] + ".html")
                self.assertTrue(pick["reason"])
                self.assertNotIn(pick["slug"], self.health["hidden"])
                self.assertNotIn(pick["slug"], self.health["unavailable"])
                self.assertTrue(pick["reason"][0].isupper())
        vscode = [pick["name"] for pick in data["coding agent for VS Code"]]
        self.assertNotIn("Erd Editor", vscode)
        self.assertNotIn("Pixel Agents", vscode)

    def test_card_reason_starts_with_a_capital(self):
        script = r"""
const rank = require("./ask-scout.js");
process.stdout.write(JSON.stringify({
  lower: rank.sentenceCase("stealth headless browser for AI agents"),
  upper: rank.sentenceCase("Python browser agent that navigates sites"),
  empty: rank.sentenceCase("")
}));
"""
        proc = subprocess.run(
            ["node", "-e", script],
            cwd=ROOT,
            check=True,
            capture_output=True,
            text=True,
        )
        data = json.loads(proc.stdout)
        self.assertEqual(data["lower"], "Stealth headless browser for AI agents")
        self.assertEqual(data["upper"], "Python browser agent that navigates sites")
        self.assertEqual(data["empty"], "")
        js = open(os.path.join(ROOT, "ask-scout.js"), encoding="utf-8").read()
        self.assertIn("escapeHtml(sanitizeReason(pick.reason, pick.name))", js)
        self.assertIn("}, 8000);", js)
        self.assertNotIn("}, 4000);", js)
        self.assertIn('setStatus("Finding tools…", "loading")', js)
        self.assertIn("renderPicks(question, fallback)", js)

    def test_reason_sanitizer_repairs_anarlog_glitch(self):
        script = r"""
const rank = require("./ask-scout.js");
process.stdout.write(JSON.stringify({
  glitch: rank.sanitizeReason("Anarlog is an , local-first app for AI meeting notes, offered as an alternative to Granola", "Anarlog"),
  article: rank.sanitizeReason("a , local notes app .", "Anarlog"),
  plain: rank.sanitizeReason("Python browser agent that navigates sites", "Browser Use")
}));
"""
        proc = subprocess.run(
            ["node", "-e", script],
            cwd=ROOT,
            check=True,
            capture_output=True,
            text=True,
        )
        data = json.loads(proc.stdout)
        self.assertEqual(data["glitch"], "Local-first app for AI meeting notes, offered as an alternative to Granola")
        self.assertEqual(data["article"], "Local notes app.")
        self.assertEqual(data["plain"], "Python browser agent that navigates sites")

    def test_anarlog_listing_keeps_open_source_in_the_reason(self):
        script = r"""
const rank = require("./ask-scout.js");
const description = "Anarlog is an open-source, local-first app for AI meeting notes, offered as an alternative to Granola. It takes notes without sending a bot into the call: it listens to your device audio, can transcribe on your machine, and keeps the notes in a local database. It runs on macOS, with Linux and Windows builds in beta. Its MCP server lets AI agents search your notes, summaries and transcripts, and a local API, command line and webhooks are included. The free plan covers local notes, and a paid Pro plan adds hosted transcription and collaboration.";
process.stdout.write(rank.listingReason({ name: "Anarlog", description: description, use_cases: [] }));
"""
        proc = subprocess.run(
            ["node", "-e", script],
            cwd=ROOT,
            check=True,
            capture_output=True,
            text=True,
        )
        self.assertIn("open-source", proc.stdout.lower())
        self.assertNotIn("an ,", proc.stdout)

    def test_nonsense_question_returns_no_picks(self):
        script = r"""
const fs = require("fs");
const rank = require("./ask-scout.js");
const tools = JSON.parse(fs.readFileSync("tools.json", "utf8"));
process.stdout.write(JSON.stringify(rank.rankAskScout("zzzz qqqq xyzzy", tools, 4, {})));
"""
        proc = subprocess.run(
            ["node", "-e", script],
            cwd=ROOT,
            check=True,
            capture_output=True,
            text=True,
        )
        self.assertEqual(json.loads(proc.stdout), [])

    def test_worker_routing_unit_tests(self):
        proc = subprocess.run(
            ["node", "--test", "workers/ask-scout/test/logic.test.mjs", "workers/ask-scout/test/route.test.mjs"],
            cwd=ROOT,
            check=False,
            capture_output=True,
            text=True,
        )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)

    def test_saved_answer_parser_keeps_valid_picks_and_ignores_bad_data(self):
        script = r"""
const rank = require("./ask-scout.js");
const picks = [
  {name: "Browser Use", slug: "browser-use", reason: "Python browser agent", url: "tools/browser-use.html"},
  {name: "Stagehand", slug: "stagehand", reason: "Playwright browser agent", url: "tools/stagehand.html"},
  {name: "OpenCLI", slug: "opencli", reason: "Turns sites into commands", url: "tools/opencli.html"},
  {name: "Camofox Browser", slug: "camofox-browser", reason: "Stealth headless browser", url: "tools/camofox-browser.html"}
];
const good = JSON.stringify({v: 1, question: "voice agent", picks: picks});
const xss = JSON.stringify({v: 1, question: "<img src=x onerror=alert(1)>", picks: picks.map(function (pick, i) {
  return i ? pick : {name: "<b>Bad</b>", slug: "browser-use", reason: "<script>alert(1)</script>", url: "tools/browser-use.html"};
})});
process.stdout.write(JSON.stringify({
  good: rank.parseSavedAnswer(good),
  xssQuestion: rank.parseSavedAnswer(xss).question,
  xssName: rank.parseSavedAnswer(xss).picks[0].name,
  escaped: rank.escapeHtml(rank.parseSavedAnswer(xss).picks[0].name),
  broken: rank.parseSavedAnswer("{nope"),
  old: rank.parseSavedAnswer(JSON.stringify({v: 0, question: "voice agent", picks: picks})),
  short: rank.parseSavedAnswer(JSON.stringify({v: 1, question: "voice agent", picks: picks.slice(0, 3)})),
  badUrl: rank.parseSavedAnswer(JSON.stringify({v: 1, question: "voice agent", picks: picks.map(function (pick, i) {
    return i ? pick : Object.assign({}, pick, {url: "javascript:alert(1)"});
  })}))
}));
"""
        proc = subprocess.run(
            ["node", "-e", script],
            cwd=ROOT,
            check=True,
            capture_output=True,
            text=True,
        )
        data = json.loads(proc.stdout)
        self.assertEqual(data["good"]["question"], "voice agent")
        self.assertEqual(len(data["good"]["picks"]), 4)
        self.assertEqual(data["good"]["picks"][0]["slug"], "browser-use")
        self.assertEqual(data["xssQuestion"], "<img src=x onerror=alert(1)>")
        self.assertEqual(data["xssName"], "<b>Bad</b>")
        self.assertEqual(data["escaped"], "&lt;b&gt;Bad&lt;/b&gt;")
        self.assertIsNone(data["broken"])
        self.assertIsNone(data["old"])
        self.assertIsNone(data["short"])
        self.assertIsNone(data["badUrl"])

    def test_clear_all_is_the_only_manual_wipe_of_the_saved_answer(self):
        js = open(os.path.join(ROOT, "ask-scout.js"), encoding="utf-8").read()
        again = js[js.find("function onAgain()"):js.find("function restoreSavedAnswer()")]
        ask = js[js.find("function ask()"):js.find('form.addEventListener("submit"')]
        self.assertIn("dropSavedAnswer();", again)
        self.assertIn("dropSavedAnswer();", ask)
        self.assertEqual(js.count("dropSavedAnswer();"), 2)
        self.assertNotIn("dropSavedAnswer();", js[js.find("function clearAnswer()"):js.find("function readSavedAnswer()")])

    def test_new_question_drops_the_previous_saved_answer_before_lookup(self):
        js = open(os.path.join(ROOT, "ask-scout.js"), encoding="utf-8").read()
        ask = js[js.find("function ask()"):js.find('form.addEventListener("submit"')]
        drop_at = ask.find("dropSavedAnswer();")
        lookup_at = ask.find("loadHomepageTools()")
        error_at = ask.find("Couldn't find a match")
        fallback_at = ask.find("renderPicks(question, fallback)")
        self.assertGreater(drop_at, 0)
        self.assertLess(drop_at, lookup_at)
        self.assertLess(drop_at, error_at)
        self.assertLess(drop_at, fallback_at)
        self.assertIn("writeSavedAnswer(question, picks);", js[js.find("function renderPicks"):js.find("function onAgain()")])

    def test_hash_reanchor_skips_reload_and_back_forward(self):
        js = open(os.path.join(ROOT, "ask-scout.js"), encoding="utf-8").read()
        block = js[js.find("Keep /#ask-scout"):]
        self.assertIn('performance.getEntriesByType("navigation")', block)
        self.assertIn('navType === "reload"', block)
        self.assertIn('navType === "back_forward"', block)
        self.assertIn("[150, 600, 1200, 2500]", block)
        self.assertIn('location.hash !== "#ask-scout"', block)

    def test_generator_is_idempotent(self):
        import build_ask_scout
        before = open(os.path.join(ROOT, "index.html"), encoding="utf-8").read()
        build_ask_scout.run()
        after = open(os.path.join(ROOT, "index.html"), encoding="utf-8").read()
        self.assertEqual(before, after)
        self.assertEqual(after.count("<!--ask-scout-->"), 1)


if __name__ == "__main__":
    unittest.main()
