import test from "node:test";
import assert from "node:assert/strict";
import worker from "../worker.js";

function env() {
  const limiter = { async limit() { return { success: true }; } };
  return { MCP_BURST: limiter, MCP_MINUTE: limiter };
}

async function callTool(name, args) {
  const lines = [];
  const original = console.log;
  console.log = (...parts) => lines.push(parts.join(" "));
  try {
    const res = await worker.fetch(new Request("https://mcp.agentscouthq.com/mcp", {
      method: "POST",
      headers: { "cf-connecting-ip": "203.0.113.8", "content-type": "application/json" },
      body: JSON.stringify({
        jsonrpc: "2.0",
        id: 1,
        method: "tools/call",
        params: { name, arguments: args },
      }),
    }), env());
    assert.equal(res.status, 200);
    await res.json();
  } finally {
    console.log = original;
  }
  return lines.map((line) => JSON.parse(line)).filter((entry) => entry.event === "mcp_query");
}

test("search_tools emits one structured mcp_query log line", async () => {
  const logs = await callTool("search_tools", { query: "  browser automation  ", category: "MCP servers" });
  assert.equal(logs.length, 1);
  assert.equal(logs[0].tool, "search_tools");
  assert.equal(logs[0].query, "browser automation");
  assert.equal(logs[0].category, "MCP servers");
  assert.equal(typeof logs[0].matches, "number");
  assert.ok(!Number.isNaN(Date.parse(logs[0].ts)));
  assert.deepEqual(Object.keys(logs[0]).sort(), ["category", "event", "matches", "query", "tool", "ts"]);
});

test("best_for_task logs the task phrase with null category when unset", async () => {
  const logs = await callTool("best_for_task", { task: "scrape websites with an agent" });
  assert.equal(logs.length, 1);
  assert.equal(logs[0].tool, "best_for_task");
  assert.equal(logs[0].query, "scrape websites with an agent");
  assert.equal(logs[0].category, null);
  assert.equal(typeof logs[0].matches, "number");
});

test("non-search tools do not emit mcp_query logs", async () => {
  const logs = await callTool("list_categories", {});
  assert.equal(logs.length, 0);
});
