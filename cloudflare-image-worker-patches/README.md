# agentscout-image security patch

The worker behind `api.agentscouthq.com` is **agentscout-image**. Its source is not in this repository and not in git history. `/submit`, `/review`, and `/reviews` run there, along with `/generate`, `/track`, `/readiness`, `/geo`, `/share`, and `/stats`.

This folder is a drop-in for that worker. It does not change the Pages site by itself. Deploy it only on **agentscout-image**, after this pull request is merged, and do not deploy it from this repository.

## What the middleware does

Same origin check as `cloudflare-api-worker/src/worker.js` (`allowOrigin` / `voteAllowed`):

- Allowed origins are only `https://agentscouthq.com` and `https://www.agentscouthq.com`.
- Responses on the guarded paths set `Access-Control-Allow-Origin` to that origin and delete any `*` the current worker sends. A foreign `Origin` gets no allow-origin header.
- `POST` is rejected with 403 unless `Origin` is on that list. If `Origin` is absent, `Referer` must be one of those origins. A spoofed `User-Agent` is not a bypass.
- Per-IP limits use the Workers Rate Limiting binding, keyed by `CF-Connecting-IP`:
  - `IMAGE_WRITE`: **10 requests / 60 seconds** for `POST` (and any method that is not `GET` or `HEAD`)
  - `IMAGE_READ`: **120 requests / 60 seconds** for `GET` and `HEAD`
- `OPTIONS` is not counted. A preflight from a foreign origin is 403.
- If either binding is missing, a guarded request returns **503**. It does not fall open.

The review form in `reviews.js` posts to **`/review`**, not `/reviews`. Both are guarded. `GET /reviews` and `GET /reviews/all` (used by tool pages and category sort) are the read path. `POST /generate` uses the same origin allowlist and `IMAGE_WRITE` limit as `POST /submit`, including when `TURNSTILE_ENABLED` is unset. `GET /generate`, `/track`, `/geo`, and `/share` are passed through. `GET /readiness` is forwarded only after the `url` query passes `validateUrlShape` and `resolveAndCheck` from `cloudflare-api-worker/src/ssrf.js`. A blocked address, a DNS answer that includes a blocked A or AAAA record, or a lookup failure is `400` and does not reach the inner fetcher. CNAME records are not treated as addresses. After that, every fetch with the readiness User-Agent, including a later redirect hop, is checked the same way and is not sent when the lookup fails. The lookup and the fetch are still separate, and the address is not pinned. `REVIEW_RL`, `TRACK_RL`, `READY_RL`, and `READY_LIMIT` are wrapped only when the binding exists: a throw fails closed, and a real success is unchanged. A missing binding stays missing. The outer `IMAGE_WRITE` and `IMAGE_READ` checks are unchanged.

`POST /submit` and `POST /generate` are checked with Turnstile only when the plain-text var **`TURNSTILE_ENABLED` is the string `true`**. That var must be set at deploy or the new widget does nothing on the server. The check runs after the origin and rate-limit gate and before the existing handler:

- Read `turnstileToken` from the JSON body (the same field `reviews.js` sends).
- `POST https://challenges.cloudflare.com/turnstile/v0/siteverify` with `secret` (`TURNSTILE_SECRET`), `response` (the token), and `remoteip` (`CF-Connecting-IP`). The call aborts after 10 seconds. There is no client-supplied idempotency key: one token must not validate twice.
- Return **403** unless `success` is true and `hostname` is `agentscouthq.com` or `www.agentscouthq.com`. `POST /generate` does not check `action`.
- On `POST /submit`, a token whose `action` is present and not `submit` (for example `generate` or `review`) is 403. An empty or missing `action` is accepted. That is the transition default, so a cached copy of the previous submit page still works. It is not controlled by `TURNSTILE_ENABLED`.
- After the new submit page has been the live page for about 48 hours, set the plain-text var `TURNSTILE_REQUIRE_SUBMIT_ACTION` to the string `true` and redeploy **only** `agentscout-image`. From then on, `/submit` requires `action` exactly `submit`. Leave the var unset until then. Anything other than the string `true` keeps the transition default.
- A spent or malformed token (`timeout-or-duplicate`, `invalid-input-response`) is still 403, with the message `The check expired or was already used. Complete it again, then submit.` A rejected action is 403 with `This page needs a fresh check. Reload it, complete the check again, then submit.` Every other failure, including a bad secret or a foreign hostname, stays `Bot check failed.` The existing submit or generate handler does not run.

The site key on `/submit` and `/generate` is the same public key already used for reviews (`0x4AAAAAAFfaxf14aQF-sky1` in `reviews.js`).

`X-Stats-Key` on `/reviews/pending`, `/reviews/admin`, `/stats`, and `/trending/stats` is compared with `safeEq` before the inner worker. Both values are SHA-256 hashed, then compared with `crypto.subtle.timingSafeEqual` (or a full-length XOR of those hashes). A mismatch is **403** and the inner `!==` check never sees the candidate. Those requests consume `IMAGE_READ` (GET/HEAD) or `IMAGE_WRITE` (other methods) before the compare, so a wrong key is capped the same way as a guarded read. `/reviews/pending`, `/reviews/admin`, and `/reviews/export` are also guarded, so a request that passes the key is counted a second time by that gate. A person checking the queue stays under the cap. While `REVIEWS_EXPORT` is unset, `/reviews/export` is still a 404 and does not use the limiter. A missing `IMAGE_READ` binding makes `/stats` and `/trending/stats` return **503**.

These limits are per Cloudflare location and approximate. They are still shared by every isolate in that location, which is the failure mode of an in-memory `Map`.

`namespace_id` must be unique in the Cloudflare account. `481201` and `481202` are unused by the MCP worker (`481015`, `481060`). If a dashboard check shows either id already taken, pick another positive integer and keep the binding **names** `IMAGE_WRITE` and `IMAGE_READ`.

## Apply it

Publish this repository to Pages first (merge the pull request; do not deploy the worker from here). `/submit` and `/generate` have to be serving the Turnstile widget before `TURNSTILE_ENABLED` is turned on. Then:

1. Copy `security.js` into the agentscout-image project, next to its entry file.
2. Wrap the existing export. Do not rewrite the submit or review handlers.

```js
import existing from "./index.js";
import { protect } from "./security.js";

export default protect(existing);
```

If the worker is a single file that already says `export default { async fetch(...) { ... } }`, change that to:

```js
import { protect } from "./security.js";

const existing = {
  async fetch(request, env, ctx) {
    // leave the current fetch body here, unchanged
  },
};

export default protect(existing);
```

   Use `entry.js` from this folder as the worker entry (`main` in the Wrangler config) instead of the bare wrapper above. Whether the deployed agentscout-image script matches this file is a dashboard check; this repository cannot prove it. `protect()` verifies the single-use Turnstile token on `POST /submit` and `POST /generate`, then hides `TURNSTILE_ENABLED` (reads as `"false"`) from the inner handler on those two POSTs. `entry.js` hides it again, so an older `protect()` that does not mask still will not spend the token twice. Other paths still see the real flag. Removing both masks makes the old `/generate` handler re-verify the already-spent token and reject real requests. Copy `cloudflare-api-worker/src/ssrf.js` into the image worker and point the import in `security.js` at that copy; the in-repo import is the monorepo path. `entry.js` also re-exports `categoryOk`, `parseCategories`, `ReadyLimitDO` and `ReviewsDO` from `index.js` so the Durable Object bindings keep working.

3. Add the `ratelimits` array from `wrangler.ratelimits.jsonc` to that worker's Wrangler config (the file you actually deploy). Keep the existing worker name `agentscout-image`. Do not attach this worker config to `votes.agentscouthq.com` or `mcp.agentscouthq.com`.
4. Set the plain-text var in that same Wrangler config. **`TURNSTILE_ENABLED` must be `true` at deploy.** If it is missing or any other value, `/submit` and `/generate` skip siteverify.

```toml
[vars]
TURNSTILE_ENABLED = "true"
```

`TURNSTILE_SECRET` must stay the existing secret binding for the review widget. Do not copy the secret into git or into `wrangler.toml`.

`GET /reviews/export` is off unless the plain-text var `REVIEWS_EXPORT` is the string `true`. This repository does not set that var. While it is unset, the route is a 404 and does not call the reviews object, even if these files are deployed. After it is set, the route is admin-only and read-only. The response is plaintext JSON with `Cache-Control: private, no-store` and no allow-origin header on the row payload. Put the body in the encrypted archive. This repository does not restore the Durable Object.

`ReviewsDO.snapshotRatingsReviews` is a separate read. It is not a route. It runs only when `REVIEWS_SNAPSHOT` is the string `true`, which this repository does not set. The read is two fixed SELECTs inside `ctx.storage.transactionSync`, with both cursors consumed before the callback returns. It does not accept SQL, does not read Workers KV, and does not include the `limits` table. A local Miniflare run showed a pair of inserts is visible entirely or not at all through that callback, while an awaited gap between the two SELECTs can see one table updated and the other not. Turning the flag on, and any route that would return the rows, needs its own approval. Encrypt before anything is written to disk. Key custody is not handled here.

5. From the image-worker project, deploy **only** that worker, and only after the Pages site is serving the new submit page:

```sh
npx wrangler deploy
```

Do not set `TURNSTILE_REQUIRE_SUBMIT_ACTION` in that first deploy. About 48 hours after the new submit page is what visitors load, set it to `true` in the same Wrangler config and deploy `agentscout-image` again:

```toml
[vars]
TURNSTILE_ENABLED = "true"
TURNSTILE_REQUIRE_SUBMIT_ACTION = "true"
```

To undo only that stricter check, remove the var or set it to anything other than `true`, then deploy the worker again. Cached pages that send no action work again. Tokens with action `generate` or `review` stay rejected.

Rollback of the whole worker is the previous `agentscout-image` deployment in the Cloudflare dashboard (Workers, `agentscout-image`, Deployments). Do not deploy this folder from the Agentscout repo to roll back. The previous worker ignores `action`, so the new submit page keeps working after a worker rollback.

6. Check, from outside the site origin:

```sh
curl -s -o /dev/null -w '%{http_code}\n' -X POST https://api.agentscouthq.com/submit \
  -H 'Origin: https://evil.example' -H 'Content-Type: text/plain' --data '{}'
```

That must be `403`. The same POST with `-H 'Origin: https://agentscouthq.com'` and `TURNSTILE_ENABLED=true` must also be `403` until the body includes a token siteverify accepts for `agentscouthq.com` or `www.agentscouthq.com`. With `TURNSTILE_REQUIRE_SUBMIT_ACTION` unset, a token with an empty action is enough. A token whose action is `generate` or `review` is `403` either way. Confirm the live submit page source contains `submit-turnstile.js` before this deploy. Eleven rapid POSTs from one IP must include a `429`. `GET /reviews/all` with `-H 'Origin: https://agentscouthq.com'` must answer `access-control-allow-origin: https://agentscouthq.com`. The same GET with a foreign `Origin` must not reflect that origin. With the var unset, a foreign `POST /generate` is still `403` and an allowed `POST /generate` still counts against `IMAGE_WRITE`. With `TURNSTILE_ENABLED=true`, `POST /generate` without a valid token is `403` and does not run image generation. `GET /readiness?url=http://127.0.0.1/` is `400` and does not reach the inner fetcher. `GET /stats` without `X-Stats-Key` is `403`.

Publish the Pages site (this repo, after merge) before turning the var on. The submit and generate pages have to be live so they send `turnstileToken`. Turning the var on first rejects every submission and generation.

On the machine that builds the site, install the pinned Python deps so Pillow is exactly 13.0.0:

```sh
python3 -m pip install -U -r requirements.txt
```

## Prompt submissions (`prompt-submit.js`)

The prompt form (`submit.html?type=prompt`, from PR #160) posts
`type: "prompt"` with an empty website and a prompt category
(`coding-agents`, `mcp`, `browser-agents`) to `POST /submit`. The current
worker rejects that: empty website is a 400, those categories are a 400
("Please pick a category"), and any type other than `"update"` is treated
as a new tool listing, dropping `prompt` and `works_with`.

`prompt-submit.js` is the branch the worker needs, as a drop-in module
(the worker source itself is not in this repo). Copy it into the
agentscout-image project next to its entry file and call it at the top of
`handleSubmit`, before the tool-only validation, passing the parsed JSON
body, the same KV binding the worker uses for tool submissions
(`sub:` keys), and the same mail send the tool-submission flow already
uses:

```js
import { handlePromptSubmit } from "./prompt-submit.js";

// Pass the same KV binding the worker uses for tool submissions (sub: keys),
// and the same mail send handleSubmit already uses for tool submissions
// (same provider, same From, same credentials) — no new mail path.
const prompt = await handlePromptSubmit(body, env.<submissions-KV-binding>, Date.now(), sendMail);
if (prompt.handled) return Response.json(prompt.body, { status: prompt.status });
```

`sendMail` takes one message, `{ to, subject, text, html }`: one
"Prompt submission" email to support@agentscouthq.com per stored prompt,
with the maker's text escaped in the HTML part. The module never calls
a mail API itself, so it adds no secret or binding; the deployer confirms
the live helper's name at the call site (the worker source is not in
this repo). Omit the mailer and prompts are still stored and accepted,
with `emailSent: false` in the response. A mail failure after a
successful store still returns 200 with `emailSent: false` — the prompt
is kept, the email is not retried, and the submission is never failed
because a notification failed.

A valid prompt is stored under a `prompt:<uuid>` key (90-day TTL) with
`type: "prompt"` and subject `"Prompt submission"`, so it is never a new
tool listing and the capture/export flow can list prompt submissions
separately. The worker's email send for it must use the subject line
`"Prompt submission"`; the form's mailto fallback already does. A prompt
needs a title, the prompt text (max 2000 chars, matching the form), and a
prompt category; a website is optional and must be http/https when given.
Tool (`"new"`) and update submissions return `{ handled: false }` and run
through the existing validation unchanged — a tool submission without a
website is still rejected there. A missing KV binding fails closed (503).
No Turnstile, CORS/Origin, rate-limit, or CSP change: `protect()` already
gates `POST /submit` before the inner handler runs. Do not deploy this
from this repository; deploy only `agentscout-image` after the PR merges,
and only with the owner's separate OK.

```sh
node --test cloudflare-image-worker-patches/prompt-submit.test.mjs
```

A prompt record also stores `referrer` (http or https, not this site, at most 300 characters, or `""`). The notification email includes one `Referrer:` line. An invalid value does not reject the prompt.

## External referrer (`submission-referrer.js`)

The submit form sends an optional `referrer` string with tool, update, and prompt posts. It is the external page that first sent the visitor, not the "How did you find us?" answer. The deployed `handleSubmit` in `index.js` is not in this repository. Until that handler is updated, it keeps ignoring unknown JSON keys, which is the same way it already ignores `newsletter_optin` and `company`, so the new field does not change an old worker's response.

Copy `submission-referrer.js` into the agentscout-image project next to `prompt-submit.js`. `handlePromptSubmit` already stores the field and adds the email line. For a tool or update submission, after the existing record is validated and before the KV write, and when the notification email text is built:

```js
import { appendReferrerEmailLine, attachSubmissionReferrer } from "./submission-referrer.js";

record = attachSubmissionReferrer(record, body);
emailText = appendReferrerEmailLine(emailText, record.referrer);
```

`attachSubmissionReferrer` copies the record and sets `referrer`. It does not change Turnstile or any other check. A missing, non-http(s), or agentscouthq.com value is stored as `""`. `appendReferrerEmailLine` adds one `Referrer:` line and does not add a second one. Do not deploy this from this repository. Deploy only `agentscout-image` after the owner approves that deploy. The form works before that deploy; the KV field and the email line appear after it.

```sh
node --test cloudflare-image-worker-patches/submission-referrer.test.mjs
```

## Free teaser requests (`teaser-submit.js`)

Owner-approved free teaser for the two paid reports. The sales pages post
`type: "teaser"` to the same `POST /submit` endpoint. This is a store-and-forward
path, not automatic scoring: the image worker cannot run the MCP protocol test
or the visibility check, and this change adds no mail provider or secret.

A valid request is stored under `teaser:<uuid>` in the same submissions KV as
tool listings (90-day TTL) and emailed to `support@agentscouthq.com` with
subject `Free teaser request`. The requester gets no automatic confirmation
email; the sales page confirms the request and says that a basic score and one
finding will be emailed within 2 business days. The team
fulfills the teaser from that inbox.

Copy `teaser-submit.js` next to `prompt-submit.js`. In `handleSubmit`, before
prompt and tool validation:

```js
import { handleTeaserSubmit } from "./teaser-submit.js";

const teaser = await handleTeaserSubmit(
  body,
  env.<submissions-KV-binding>,
  Date.now(),
  sendMail,
  env,
  request,
);
if (teaser.handled) return Response.json(teaser.body, { status: teaser.status });
```

`sendMail` is the same helper tool submissions already use (`{ to, subject, text, html }`).
No new env var or secret. `TURNSTILE_SECRET` stays the existing review/submit secret.

Turnstile for `type: "teaser"` is fail-closed even when `TURNSTILE_ENABLED` is
unset. `protect()` siteverifies those POSTs, then sets `TEASER_TURNSTILE_OK` so
the module does not spend the single-use token twice. Missing token, missing
secret, failed verify, honeypot (`company`), and invalid email / report /
target are rejected. Tool, update, and prompt posts are unchanged.

Deploy **agentscout-image** only, after this pull request is merged, and only
with the owner's separate OK. Do not deploy from this repository.

1. Copy `security.js`, `teaser-submit.js`, and `prompt-submit.js` (if not already
   copied) into the agentscout-image project. Keep `entry.js` as `main` if that
   is what the live worker already uses. Point the `ssrf.js` import in
   `security.js` at the copy already used by this worker.
2. Wire `handleTeaserSubmit` as above. Keep the existing `handlePromptSubmit`
   call after it.
3. Keep the existing Wrangler name `agentscout-image`, the existing
   `ratelimits` bindings, `TURNSTILE_ENABLED = "true"`, and the existing
   `TURNSTILE_SECRET`. Do not add vars.
4. From the image-worker project: `npx wrangler deploy`
5. Publish the Pages site (this repo) so the sales pages send `turnstileToken`.

Rollback: restore the previous `agentscout-image` deployment in the Cloudflare
dashboard (Workers → agentscout-image → Deployments). The previous worker
ignores unknown JSON keys the same way it already ignores `company`, so a
teaser POST is not stored until this module is wired; after rollback the sales
form should be removed or it will fail closed on the old handler.

```sh
node --test cloudflare-image-worker-patches/teaser-submit.test.mjs
```

## Test the patch before you copy it

From the agentscout repo root:

```sh
node --test cloudflare-image-worker-patches/security.test.mjs
```
