// Cloudflare Worker: read-only proxy for the Indian government mandi price API (data.gov.in / Agmarknet).
// The API key lives ONLY as the Worker secret DATAGOV_API_KEY (wrangler secret put) - never in the repo or in HTML.
const RESOURCE = "9ef84268-d588-465a-a308-a864a43d0070"; // Current Daily Price of Various Commodities from Various Markets (Mandi)
const ALLOWED = new Set(["Turmeric", "Dry Chillies", "Ginger(Dry)", "Ginger(Green)", "Black pepper", "Pepper ungarbled", "Pepper garbled", "Cinnamon", "Coriander(Leaves)", "Cumin Seed(Jeera)", "Cloves", "Garlic"]);
const json = (obj, status = 200, extra = {}) =>
  new Response(JSON.stringify(obj), { status, headers: { "content-type": "application/json; charset=utf-8", "access-control-allow-origin": "*", ...extra } });

export default {
  async fetch(request, env, ctx) {
    const url = new URL(request.url);
    const commodity = url.searchParams.get("commodity") || "Turmeric";
    if (!ALLOWED.has(commodity)) return json({ error: "commodity not allowed", allowed: [...ALLOWED] }, 400);
    if (!env.DATAGOV_API_KEY) return json({ error: "DATAGOV_API_KEY secret is not set" }, 500);
    const limit = Math.min(parseInt(url.searchParams.get("limit") || "500", 10) || 500, 1000);
    const cache = caches.default;
    const key = new Request(`https://cache.invalid/${RESOURCE}/${encodeURIComponent(commodity)}/${limit}`);
    const hit = await cache.match(key);
    if (hit) return hit;
    const api = new URL(`https://api.data.gov.in/resource/${RESOURCE}`);
    api.searchParams.set("api-key", env.DATAGOV_API_KEY);
    api.searchParams.set("format", "json");
    api.searchParams.set("limit", String(limit));
    api.searchParams.set("filters[commodity]", commodity);
    const r = await fetch(api, { headers: { accept: "application/json" } });
    if (!r.ok) return json({ error: "upstream", status: r.status }, 502);
    const js = await r.json();
    const out = json({ commodity, updated: js.updated_date || null, records: js.records || [] }, 200, { "cache-control": "public, max-age=3600" });
    ctx.waitUntil(cache.put(key, out.clone()));
    return out;
  },
};
