# CreatorFlow Personal Autonomous AI — Upgrade

## What changed
- Added an **Autonomous** workspace tab to the existing dashboard.
- Added task planning through an AI orchestrator; the user describes an outcome, not a model.
- Added hybrid model routing (Gemini/OpenAI/Claude model IDs via OpenRouter).
- Added specialist step planning and sequential execution with prior-step context.
- Added a mixed autonomy policy: plans that involve external side effects require approval.
- Added personal Worker URL/access-key settings stored in this browser.
- Added Worker endpoints `/api/ai/orchestrate` and `/api/ai/execute`.

## Architecture
1. **Dashboard (GitHub Pages or private static hosting):** task input, plan preview, approval and results.
2. **Cloudflare Worker:** validates `X-CreatorFlow-Key`, calls OpenRouter, creates plans and executes specialist steps.
3. **OpenRouter:** provider/model gateway. Model aliases are configured in `cloudflare-worker/worker.js`.
4. **Cloudflare KV (`CREATORFLOW_KV`):** short-lived plans and execution state (24-hour TTL).
5. **Human approval boundary:** task planning is separate from execution. Execution endpoint requires `approved: true`; task intent is additionally screened for common side-effect verbs.

## Fixes in this revision
- Dashboard: Multi-AI Lab and 1-Click Connect tabs no longer crash (undefined `gh` / `ol`); mobile nav fits 7 tabs; saving the GitHub repo no longer wipes the Worker URL.
- Worker CORS now allows the `X-CreatorFlow-Key` header (before, browsers blocked every Autonomous request at the preflight step) and can be limited to `ALLOWED_ORIGIN`.
- Every Worker route except `/` and the OAuth callbacks needs the access key (`/api/connections` was open; chat from the AI Chats tab now sends the key).
- OAuth: random single-use state stored in KV, `returnTo` locked to `ALLOWED_ORIGIN`, single-owner token keys. Connect buttons now call `POST /auth/<provider>/start` and open the returned URL.
- Execute: plan is claimed before spending (state `running`/`done`/`failed`), so a double click cannot run it twice on the same Worker instance.
- Cost control: `max_tokens` per call, prior-step text truncated, daily call limit (`DAILY_CALL_LIMIT`, default 60).
- Planner output is sanitised: unknown agents/models fall back to safe defaults, field lengths capped.
- Model IDs are overridable with `MODEL_PLANNER`, `MODEL_WRITER`, `MODEL_REASONING`, `MODEL_FAST`. Check the IDs exist in your OpenRouter account before first use.

## Install as an Android app (new)
The site is now an installable web app (manifest, icons, service worker, `.nojekyll`). On Android Chrome: menu > Install app. For a real APK use pwabuilder.com > Package for stores > Android, then host the generated `assetlinks.json` at `https://YOURNAME.github.io/.well-known/assetlinks.json` (the site must be served from the root of a `YOURNAME.github.io` repo). Updating `index.html` on GitHub updates the installed app; no new APK is needed.

## My AIs tab
Opens your own ChatGPT, Claude and Gemini accounts on their official sites. You sign in there; CreatorFlow never sees or stores passwords or sessions and cannot detect whether you are signed in (the "I'm signed in" boxes are your own reminder, saved in this browser only).
- Write one prompt, press **Copy prompt & open all three**, paste it into each tab.
- Paste the answers back into the three boxes (saved in this browser), then press **Copy merge prompt** to get one prompt that asks your best AI to combine them.
- Allow pop-ups for the site, or use each card's own button.
- This is manual by design: it does not call those apps automatically. Automatic runs use the Worker (OpenRouter now; free Gemini/Workers AI optional).

## Real stats sync
The Worker now pulls real numbers instead of the old placeholder script:
- **YouTube:** Data API (channel name, subscribers) + Analytics API (28-day views, watch hours, average % viewed, daily views, top 5 videos by views).
- **Facebook Page:** followers; reach from Page insights (tries the newer metric first, falls back to the older one); recent reels' play counts (best effort).
- **Instagram:** followers; 28-day reach and saves; daily views; top reels by views (views, saves).
- Results are stored in KV (`owner:stats`) and shown in the dashboard badge as **Live API Sync**. Metrics an API does not give are shown as **n/a**, never as 0.
- Missing on purpose: YouTube thumbnail CTR (not confirmed available in the Analytics API), Facebook 3-second hold and shares, Instagram DM count (no DM engine yet). Open the "data notes" line on the dashboard to see exactly what a provider refused.
- "Winner / Growing / Repackage" labels are a simple rule (compared with the median of the listed items), not AI.
- "Retention" = average percentage of each video viewed, weighted by views (it is not the audience-retention curve).
- A sync makes about 18 API requests (free Workers plan allows 50). Syncs within 60 seconds of the last one return saved data.

### Turning it on
1. **Google Cloud:** enable *YouTube Data API v3* and *YouTube Analytics API* on the project that owns `GOOGLE_CLIENT_ID`. Add `https://<your-worker>/auth/google/callback` as an authorised redirect URI.
   Heads-up: while the OAuth consent screen is in **Testing**, Google expires refresh tokens after about 7 days. Publish the app (In production) for a lasting connection; for personal use the unverified-app warning is fine.
2. **Meta:** the Facebook Page must be linked to your Instagram *professional* account. Add `https://<your-worker>/auth/meta/callback` as a valid OAuth redirect URI. Page and Instagram insights need `read_insights` and `instagram_manage_insights` (already requested). In Development mode these work for you as the app admin without app review. Reconnect Meta once so the new permission is granted.
3. Connect tab > connect Google and Meta, then press **Sync Stats**.
4. Automatic refresh, pick one:
   - Cloudflare Worker > Settings > Triggers > Cron: `0 */4 * * *`, **or**
   - keep the GitHub workflow `Sync YT/FB/IG Dashboards` and add repo secrets `WORKER_URL` and `CREATORFLOW_ACCESS_KEY`.
5. The old Playwright `sync_stats.py` was removed: it never read any numbers.

## Worker variables
| Name | Type | Purpose |
|---|---|---|
| `CREATORFLOW_ACCESS_KEY` | secret | 32+ char random key; enter the same value in the Autonomous tab |
| `OPENROUTER_API_KEY` | secret | AI gateway key |
| `ALLOWED_ORIGIN` | variable | e.g. `https://yourname.github.io` (required for OAuth connect) |
| `DAILY_CALL_LIMIT`, `MAX_TOKENS` | variable | optional cost limits |
| `MODEL_*` | variable | optional model ID overrides |
| `GRAPH_VERSION` | variable | Meta Graph version, default `v24.0` (v20.0 reached end of life on 24 Sep 2026) |
| `META_PAGE_ID` | variable | optional: pick one Page if you manage several |
| `GOOGLE_CLIENT_ID/SECRET`, `META_APP_ID/SECRET` | secret | OAuth apps used by Connect and Sync |

## Cloudflare setup
1. Create a Worker and deploy `cloudflare-worker/worker.js`.
2. Create a KV namespace named `CREATORFLOW_KV` and bind it to the Worker using that exact binding name.
3. Add the secrets and variables from the table above (at least the first three).
4. In CreatorFlow > Autonomous, enter the Worker URL and the same access key.
5. Test first with a harmless task such as: "Draft a 5-point outline about AI automation."

## Important safety and deployment notes
- This is a personal-use MVP, not a production security audit.
- Do not publish this site publicly until the legacy login and legacy Worker routes are secured. The original HTML contains a client-side demo password and localStorage-based authentication; that is not real authentication.
- OAuth tokens are stored unencrypted in KV and are not refreshed automatically yet. Token refresh/revocation is still to do.
- The new orchestrator API is protected by the Worker access key, but a static site cannot keep a secret from its browser user. This is acceptable for a single-owner private setup only when the site itself is access-restricted; do not share the key or site.
- The executor currently produces AI-generated work products. It does not actually browse, publish, upload, send messages, or call social platform APIs. Those require explicit, separately implemented integrations and scoped OAuth permissions.
- Mixed mode intentionally pauses before executing plans that the planner flags as sensitive. The heuristic is a safety aid, not a guarantee; review every plan before approval.
- Remaining known limits: the client-side login gate is still cosmetic (use Cloudflare Access); KV cannot lock atomically, so use a Durable Object if you run several clients; execution runs all steps inside one request (fine for 2-6 short steps).
- KV is suitable for short-lived plan state, not as a transactional job queue or long-term database. A durable queue/database is a later improvement for long-running workflows.

## Next engineering milestones
1. Replace client-side demo authentication with Cloudflare Access or a proper single-user server-side session.
2. Remove or harden legacy OAuth/chat endpoints.
3. Add durable workflow execution, cancellation, timeouts, retries and audit history.
4. Add tools behind explicit allowlists: read-only research, file operations, then social publishing.
5. Add provider fallback, token/cost budgets and model quality evaluation.
6. Add integrations one at a time, with per-action confirmation and idempotency.

## Local development
Open `index.html` through a local static server. The Autonomous tab can be used after the Worker and KV binding are configured.
