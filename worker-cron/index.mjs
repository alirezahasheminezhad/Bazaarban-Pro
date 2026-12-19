// Opening this Worker's URL starts the GitHub Actions price update (at most once per 10 minutes).
// GH_DISPATCH_TOKEN is a Worker secret: fine-grained GitHub token, this repo only, "Actions: Read and write".
export default {
  async fetch(_req, env) {
    const cache = caches.default;
    const key = new Request("https://cache.invalid/last-dispatch");
    if (await cache.match(key)) return new Response("skipped: dispatched less than 10 minutes ago", { status: 200 });
    const r = await fetch(`https://api.github.com/repos/${env.GH_REPO}/actions/workflows/update-prices.yml/dispatches`, {
      method: "POST",
      headers: { authorization: `Bearer ${env.GH_DISPATCH_TOKEN}`, accept: "application/vnd.github+json", "user-agent": "bazaarban-pro-cron", "x-github-api-version": "2022-11-28" },
      body: JSON.stringify({ ref: "main" }),
    });
    if (r.ok) await cache.put(key, new Response("1", { headers: { "cache-control": "max-age=600" } }));
    return new Response(`dispatch -> HTTP ${r.status}`, { status: r.ok ? 200 : 502 });
  },
};
