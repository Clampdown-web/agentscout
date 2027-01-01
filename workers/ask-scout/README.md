# Ask Scout Worker

Separate Worker for Ask AgentScout AI answers. It is not deployed by this change.

Intended route after owner approval: `agentscouthq.com/api/ask-scout*`

## Routing

The Worker reads the question and the client candidates, then picks a model. The homepage does not send scores, so the Worker scores each candidate from the question terms: +8 for a name or category hit, +4 for a use-case hit, +2 for a description hit, and +12 when every meaningful term matches. `VS Code` and `visual studio code` count as `vscode`. A match is strong when the top score is at least 8 and every meaningful term matches that candidate. A single name or category hit is enough for a one-term question such as `voice agent`.

| Question | Model | When |
| --- | --- | --- |
| Simple | `@cf/ibm-granite/granite-4.0-h-micro` | At most 6 words and 50 characters, not a multi-part question, and a strong keyword match |
| Harder | `@cf/deepseek-ai/deepseek-v4.1-flash-1214` | Longer than 6 words or 50 characters, multiple requirements (`and`, `or`, comma), or a weak keyword match |
| DeepSeek failed or timed out | `@cf/zai-org/glm-5.3` | Fallback only |
| GLM failed or timed out | Granite | Last model before the browser keyword fallback |

`@cf/deepseek-ai/deepseek-v4-flash-0731` was deprecated on 20 Nov 2026. `@cf/deepseek-ai/deepseek-v4.1-flash-1214` is the current stable Flash id, and `reasoning_effort` is set to `none`.

`@cf/zai-org/glm-5.3-flash` was also deprecated on 20 Nov 2026. The fallback uses `@cf/zai-org/glm-5.3`, with `reasoning_effort` set to `low` because that model cannot turn reasoning off.

The whole chain stays inside 4 seconds: DeepSeek 1.8s, GLM 1.1s, Granite 1.4s, and never more than the time left. A simple question gives Granite up to 1.4s, still inside the browser's 4s timeout.

Paid answers, DeepSeek and GLM together, have a separate cap of 500 per UTC day in the same SQLite Durable Object as the 800/day sitewide cap. A DeepSeek attempt and a GLM fallback for the same question count as one paid answer. Simple questions use Granite and count toward the 800, not toward the 500. After 500 paid answers, every question uses Granite until the 800 total is reached. After 800, the Worker returns the cap error and the browser uses the keyword fallback. Per-IP limits stay at 5/minute and 30/day. The 24h cache key is the normalized question plus the candidate slugs, and does not include the model.

Model ids, thresholds, timeouts, and both caps are `[vars]` in `wrangler.toml`.

Owner override is off unless the secret `ASK_OVERRIDE_TOKEN` is set. Then `X-Ask-Token` must match that secret and `X-Ask-Model` may be `granite`, `deepseek`, `glm`, or one of the configured model ids. Visitors never get a model picker. The JSON may include `model` for debugging. The homepage does not display it.

## Local test, no deploy

```
cd workers/ask-scout
npx wrangler dev --local
```

Workers AI needs a remote binding and Cloudflare credentials. Without those, unit-test the picker with:

```
node --test workers/ask-scout/test/logic.test.mjs workers/ask-scout/test/route.test.mjs
```

## Deploy order, after owner approval

Do not deploy from this change. When the owner approves a deploy:

1. Uncomment the route in `wrangler.toml`.
2. `cd workers/ask-scout && npx wrangler deploy`
3. POST `/api/ask-scout` with a simple question, such as `voice agent`, and confirm 4 listing picks.
4. POST `/api/ask-scout` with a hard question, such as `coding agent for VS Code that can also review pull requests and run tests`, and confirm 4 listing picks.
5. Only then merge the homepage change.

```
cd workers/ask-scout
npx wrangler deploy
```
