/* Sitewide daily AI-answer cap and per-IP daily cap.
 * SQLite Durable Object: Workers Free can only use SQLite-backed objects,
 * and one counter write per successful AI answer stays far under the free
 * 100,000 rows-written/day limit. KV free writes are 1,000/day, too close
 * to a 550 answer cap once retries are counted.
 */
export class AskScoutCap {
  constructor(ctx) {
    this.ctx = ctx;
    this.sql = ctx.storage.sql;
    this.sql.exec(
      "CREATE TABLE IF NOT EXISTS caps (k TEXT PRIMARY KEY, n INTEGER NOT NULL)"
    );
  }

  count(key) {
    const row = this.sql.exec("SELECT n FROM caps WHERE k = ?", key).toArray()[0];
    return row ? Number(row.n) || 0 : 0;
  }

  bump(key) {
    this.sql.exec(
      "INSERT INTO caps (k, n) VALUES (?, 1) ON CONFLICT(k) DO UPDATE SET n = n + 1",
      key
    );
    return this.count(key);
  }

  async fetch(request) {
    const body = await request.json();
    const day = String(body.day || "");
    const ip = String(body.ip || "unknown");
    const siteKey = `site:${day}`;
    const ipKey = `ip:${day}:${ip}`;
    if (body.action === "reserve") {
      if (this.count(siteKey) >= Number(body.siteLimit || 550)) {
        return Response.json({ ok: false, reason: "cap-reached" });
      }
      if (this.count(ipKey) >= Number(body.ipLimit || 30)) {
        return Response.json({ ok: false, reason: "rate-limited" });
      }
      this.bump(siteKey);
      this.bump(ipKey);
      return Response.json({ ok: true, site: this.count(siteKey), ip: this.count(ipKey) });
    }
    if (body.action === "refund") {
      for (const key of [siteKey, ipKey]) {
        const n = this.count(key);
        if (n > 0) this.sql.exec("UPDATE caps SET n = ? WHERE k = ?", n - 1, key);
      }
      return Response.json({ ok: true });
    }
    return Response.json({ ok: false, reason: "bad-action" }, { status: 400 });
  }
}
