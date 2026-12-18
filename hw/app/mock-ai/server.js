const http = require("http");
const PORT = Number(process.env.PORT || 8001);
const DELAY_MS = Number(process.env.MOCK_DELAY_MS || 200);
const UPSTREAM_NAME = process.env.UPSTREAM_NAME || `mock-ai:${PORT}`;
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const fail2 = new Map();

http.createServer(async (req, res) => {
  if (req.method === "GET" && req.url === "/health") {
    res.writeHead(200, { "Content-Type": "application/json" });
    return res.end(JSON.stringify({ status: "ok", upstream: UPSTREAM_NAME }));
  }
  if (req.method === "POST" && req.url === "/v1/detect") {
    let body = "";
    for await (const c of req) body += c;
    const p = JSON.parse(body || "{}");
    const txt = String(p.text || p.filename || "");
    if (DELAY_MS > 0) await sleep(DELAY_MS);
    if (/poison/i.test(txt)) { res.writeHead(500); return res.end('{"error":"poison"}'); }
    if (/fail2/i.test(txt)) {
      const a = Number(p.attempt || 0) || ((fail2.get(p.item_id) || 0) + 1);
      fail2.set(p.item_id, a);
      if (a <= 2) { res.writeHead(500); return res.end('{"error":"fail2"}'); }
    }
    const m = txt.match(/^\[\[([^:\]]+):(\d+)\]\]\s*(.*)$/s);
    const label = m ? m[1] : "neu";
    const conf_pct = m ? Number(m[2]) : 90;
    const clean_text = (m ? m[3] : txt).trim();
    const logprob = Math.log(Math.max(0.01, Math.min(1, conf_pct / 100)));
    res.writeHead(200, { "Content-Type": "application/json" });
    return res.end(JSON.stringify({
      raw: { text: JSON.stringify({ label }), logprobs: [{ token: label, logprob }], completion_tokens: 4 },
      answer: { label, conf_pct, text_len: Array.from(clean_text).length },
      upstream: UPSTREAM_NAME,
    }));
  }
  res.writeHead(404); res.end();
}).listen(PORT, "0.0.0.0", () => console.log(`[mock-ai VoiceOfCustomer] :${PORT}`));
