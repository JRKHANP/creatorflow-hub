# CreatorFlow AI — Personal Dashboard + Autonomous Orchestrator

Static dashboard (GitHub Pages or any private static host) + one Cloudflare Worker that holds your keys,
syncs real YouTube / Facebook / Instagram stats, and runs the AI orchestrator.
Full setup, variables and known limits: **AUTONOMOUS-ARCHITECTURE.md**.

Quick start
1. Deploy `index.html` (keep the site private, see the security notes).
2. Deploy `cloudflare-worker/worker.js`, bind KV `CREATORFLOW_KV`, add the variables from the doc.
3. Open the dashboard > Autonomous tab > enter Worker URL + access key.
4. Connect tab > Continue with Google / Facebook, then press **Sync Stats**.
