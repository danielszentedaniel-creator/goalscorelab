// GoalScoreLab – közösségi tippek (Cloudflare Worker + D1 adatbázis)
//
// Csak számokat tárol: meccs azonosító, egy véletlen böngészőazonosító, a tipp (h/d/a) és az időpont.
// Nincs név, e-mail, IP-cím vagy süti. Egy böngésző meccsenként egy tippet adhat, kezdésig módosíthatja.
// A kezdési időt a goalscorelab.com/data.json-ból veszi, így kezdés után a tippek befagynak.
//
// Beállítás: a Workerhez egy D1 adatbázist kell kötni "DB" néven (Settings → Bindings → D1 database).

const SITE = "https://goalscorelab.com";
const ORIGINS = ["https://goalscorelab.com", "https://www.goalscorelab.com"];
const PICKS = ["h", "d", "a"];

let ready = false;
let schedule = { at: 0, map: new Map() };
const hits = new Map(); // egyszerű, memóriabeli korlátozás túl sok kérés ellen (IP-t nem tárolunk)

function cors(req) {
  const o = req.headers.get("Origin") || "";
  const allow = ORIGINS.includes(o) || /^http:\/\/(localhost|127\.0\.0\.1)(:\d+)?$/.test(o) ? o : ORIGINS[0];
  return {
    "Access-Control-Allow-Origin": allow,
    "Access-Control-Allow-Methods": "GET, POST, OPTIONS",
    "Access-Control-Allow-Headers": "Content-Type",
    "Access-Control-Max-Age": "86400",
    "Vary": "Origin",
  };
}

function json(req, data, status = 200, cache = "no-store") {
  return new Response(JSON.stringify(data), {
    status,
    headers: { "Content-Type": "application/json; charset=utf-8", "Cache-Control": cache, ...cors(req) },
  });
}

async function init(env) {
  if (ready) return;
  await env.DB.prepare(
    "CREATE TABLE IF NOT EXISTS tips (match_id INTEGER NOT NULL, voter TEXT NOT NULL, pick TEXT NOT NULL, " +
    "ts INTEGER NOT NULL, PRIMARY KEY (match_id, voter))"
  ).run();
  ready = true;
}

async function kickoffs() {
  if (Date.now() - schedule.at < 5 * 60 * 1000 && schedule.map.size) return schedule.map;
  const r = await fetch(SITE + "/data.json", { cf: { cacheTtl: 300, cacheEverything: true } });
  if (!r.ok) throw new Error("data.json " + r.status);
  const d = await r.json();
  const map = new Map();
  for (const m of d.matches || []) map.set(Number(m.id), { ko: Date.parse(m.date), status: m.status });
  schedule = { at: Date.now(), map };
  return map;
}

async function counts(env, ids) {
  const out = {};
  if (!ids.length) return out;
  const q = `SELECT match_id, pick, COUNT(*) AS c FROM tips WHERE match_id IN (${ids.map(() => "?").join(",")}) GROUP BY match_id, pick`;
  const { results } = await env.DB.prepare(q).bind(...ids).all();
  for (const r of results || []) {
    const k = String(r.match_id);
    out[k] = out[k] || { h: 0, d: 0, a: 0 };
    if (PICKS.includes(r.pick)) out[k][r.pick] = r.c;
  }
  return out;
}

function limited(req) {
  const ip = req.headers.get("CF-Connecting-IP") || "?";
  const now = Date.now();
  const rec = hits.get(ip);
  if (!rec || now - rec.t > 10 * 60 * 1000) { hits.set(ip, { t: now, n: 1 }); return false; }
  rec.n += 1;
  if (hits.size > 5000) hits.clear();
  return rec.n > 120;
}

export default {
  async fetch(req, env) {
    if (req.method === "OPTIONS") return new Response(null, { status: 204, headers: cors(req) });
    const url = new URL(req.url);
    try {
      await init(env);
      if (req.method === "GET" && url.pathname === "/tips") {
        const ids = [...new Set((url.searchParams.get("ids") || "").split(",").map(Number).filter(n => Number.isInteger(n) && n > 0))].slice(0, 100);
        return json(req, await counts(env, ids), 200, "public, max-age=20");
      }
      if (req.method === "POST" && url.pathname === "/tip") {
        if (limited(req)) return json(req, { error: "slow_down" }, 429);
        const b = await req.json().catch(() => ({}));
        const id = Number(b.id), pick = String(b.pick || ""), voter = String(b.voter || "");
        if (!Number.isInteger(id) || !PICKS.includes(pick) || !/^[a-z0-9-]{16,64}$/.test(voter))
          return json(req, { error: "bad_request" }, 400);
        const m = (await kickoffs()).get(id);
        if (!m) return json(req, { error: "not_open" }, 409);
        if (Date.now() >= m.ko || !["SCHEDULED", "TIMED"].includes(m.status)) return json(req, { error: "closed" }, 409);
        await env.DB.prepare(
          "INSERT INTO tips (match_id, voter, pick, ts) VALUES (?, ?, ?, ?) " +
          "ON CONFLICT(match_id, voter) DO UPDATE SET pick = excluded.pick, ts = excluded.ts"
        ).bind(id, voter, pick, Date.now()).run();
        const c = await counts(env, [id]);
        return json(req, { ok: true, counts: c[String(id)] || { h: 0, d: 0, a: 0 } });
      }
      if (url.pathname === "/") return json(req, { ok: true, service: "goalscorelab-tips" });
      return json(req, { error: "not_found" }, 404);
    } catch (e) {
      return json(req, { error: "server", detail: String(e && e.message || e).slice(0, 200) }, 500);
    }
  },
};
