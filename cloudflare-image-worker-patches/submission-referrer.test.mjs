import test from "node:test";
import assert from "node:assert/strict";
import {
  REFERRER_MAX,
  appendReferrerEmailLine,
  attachSubmissionReferrer,
  isOwnReferrerHost,
  referrerEmailLine,
  sanitizeReferrer,
} from "./submission-referrer.js";

test("http and https external urls are kept, trimmed, and capped at 300", () => {
  assert.equal(sanitizeReferrer("  https://news.example/item?id=1  "), "https://news.example/item?id=1");
  assert.equal(sanitizeReferrer("http://blog.example/post"), "http://blog.example/post");
  const long = "https://news.example/item?" + "q".repeat(400);
  const cut = sanitizeReferrer(long);
  assert.equal(cut.length, REFERRER_MAX);
  assert.equal(cut.startsWith("https://news.example/item?"), true);
  assert.equal(sanitizeReferrer(cut), cut);
});

test("own host, other schemes, and non-strings become empty", () => {
  assert.equal(isOwnReferrerHost("agentscouthq.com"), true);
  assert.equal(isOwnReferrerHost("www.agentscouthq.com"), true);
  assert.equal(isOwnReferrerHost("api.agentscouthq.com"), true);
  assert.equal(isOwnReferrerHost("agentscouthq.com.evil.test"), false);
  for (const value of [
    "",
    null,
    12,
    "javascript:alert(1)",
    "ftp://files.example/a",
    "https://agentscouthq.com/submit.html",
    "https://WWW.agentscouthq.com/tools/x",
    "https://api.agentscouthq.com/submit",
    "https://user:secret@www.agentscouthq.com/page",
    "not a url",
  ]) {
    assert.equal(sanitizeReferrer(value), "", String(value));
  }
});

test("userinfo and newlines are not stored", () => {
  assert.equal(
    sanitizeReferrer("https://user:secret@news.example/item?id=1"),
    "https://news.example/item?id=1",
  );
  const stripped = sanitizeReferrer("https://news.example/\nBcc: x");
  assert.equal(stripped.includes("\n"), false);
  assert.equal(stripped.includes("\r"), false);
  const line = referrerEmailLine("https://news.example/\r\nReferrer: injected");
  assert.equal(line.includes("\n"), false);
  assert.equal(line.includes("\r"), false);
  assert.equal(line.startsWith("Referrer: "), true);
});

test("the KV record gains referrer and keeps every other field", () => {
  const record = attachSubmissionReferrer(
    { name: "Widget", website: "https://widget.example/", found: "Google search", found_other: "" },
    { referrer: "https://news.example/from", newsletter_optin: "yes", company: "" },
  );
  assert.equal(record.name, "Widget");
  assert.equal(record.website, "https://widget.example/");
  assert.equal(record.found, "Google search");
  assert.equal(record.referrer, "https://news.example/from");
  assert.equal("newsletter_optin" in record, false);
});

test("a bad referrer does not remove the rest of the record", () => {
  const record = attachSubmissionReferrer(
    { name: "Widget", website: "https://widget.example/" },
    { referrer: "https://agentscouthq.com/from" },
  );
  assert.deepEqual(record, { name: "Widget", website: "https://widget.example/", referrer: "" });
});

test("the notification email gains one Referrer line", () => {
  const text = "Tool name: Widget\nWebsite: https://widget.example/\nFound: Google search";
  const withLine = appendReferrerEmailLine(text, "https://news.example/from");
  assert.equal(withLine.split("\n").filter((line) => line.startsWith("Referrer:")).length, 1);
  assert.equal(withLine.endsWith("Referrer: https://news.example/from"), true);
  assert.equal(appendReferrerEmailLine(withLine, "https://other.example/"), withLine);
  assert.equal(referrerEmailLine(""), "Referrer: ");
});

test("an old handler that copies known keys still accepts a body with referrer", () => {
  const body = {
    name: "Widget",
    website: "https://widget.example/",
    found: "Google search",
    found_other: "",
    turnstileToken: "token",
    referrer: "https://news.example/from",
  };
  const known = ["name", "website", "found", "found_other", "turnstileToken"];
  const picked = {};
  for (const key of known) picked[key] = body[key];
  assert.equal(picked.name, "Widget");
  assert.equal(picked.turnstileToken, "token");
  assert.equal("referrer" in picked, false);
  assert.equal(attachSubmissionReferrer(picked, body).referrer, "https://news.example/from");
});
