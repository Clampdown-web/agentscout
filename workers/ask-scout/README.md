# Ask Scout Worker

Separate Worker for Ask AgentScout AI answers.

Production route: `agentscouthq.com/api/ask-scout*`

## Routing

The Worker reads the question and the client candidates, then picks a model. The homepage does not send scores, so the Worker scores each candidate from the question terms: +8 for a name or category hit, +4 for a use-case hit, +2 for a description hit, and +12 when every meaningful term matches. `VS Code` and `visual studio code` count as `vscode`. A match is strong when the top score is at least 8 and every meaningful term matches that candidate. A single name or category hit is enough for a one-term question such as `voice agent`.

| Question | Model | Timeout | When |
| --- | --- | --- | --- |
| Simple | `@cf/ibm-granite/granite-4.0-h-micro` | 3.6s | At most 6 words and 50 characters, not a multi-part question, and a strong keyword match |
| Simple Granite failed or timed out | `@cf/openai/gpt-oss-20b` | 1.2s | Backup only if time remains in the 7s budget, `reasoning_effort` `low` |
| Harder | `@cf/deepseek-ai/deepseek-v4.1-flash-1214` | 1.6s | Longer than 6 words or 50 characters, multiple requirements (`and`, `or`, comma), or a weak keyword match |
| DeepSeek failed or timed out | `@cf/openai/gpt-oss-20b` | 1.2s | Fallback only, `reasoning_effort` `low` |
| GPT OSS failed or timed out | Granite | 3.6s, clamped to remaining time | Last model before the keyword fallback |

The simple chain is Granite, then GPT OSS 20B if time remains, then a keyword answer. The hard chain is DeepSeek V4.1 Flash, then GPT OSS 20B, then Granite, then a keyword answer. Each call stops when less than 200ms remains in the 7s budget. The homepage waits up to 8s for that answer, then uses the local keyword fallback. If a model returns fewer than 4 valid picks, the Worker tops up from keyword ranking of the verified candidate listings. If every model fails, times out, or returns invalid output, the Worker still returns HTTP 200 with 4 keyword picks. Visitors never get a 502 for a model problem.

`@cf/deepseek-ai/deepseek-v4.1-flash-1214` uses `reasoning_effort` `none`. `@cf/openai/gpt-oss-20b` uses `reasoning_effort` `low`.

## Cost

Prices are the Cloudflare Workers AI list prices. A typical Ask prompt is about 2,000 input tokens. Output is estimated at 200 tokens, or 400 tokens for GPT OSS with low reasoning.

| Model | Input | Output | About one answer |
| --- | --- | --- | --- |
| Granite 4.0 H Micro | $0.017 / M tokens | $0.112 / M tokens | $0.000056 |
| DeepSeek V4.1 Flash 1214 | $0.30 / M tokens | $1.20 / M tokens | $0.00084 |
| GPT OSS 20B | $0.20 / M tokens | $0.30 / M tokens | $0.00052 |

At 600 answers/day, if 300 are simple Granite answers and 300 are DeepSeek answers, the day is about $0.27. If the 500 paid answers are all DeepSeek, and the other 100 are Granite, the day is about $0.43. GPT OSS is the fallback, so it is billed only when DeepSeek fails or a simple Granite answer needs the backup.

Paid answers, DeepSeek and GPT OSS together, have a separate cap of 500 per UTC day in the same SQLite Durable Object as the 800/day sitewide cap. A DeepSeek attempt and a GPT OSS fallback for the same question count as one paid answer. Simple questions use Granite and count toward the 800, not toward the 500. After 500 paid answers, every question uses Granite until the 800 total is reached. After 800, the Worker returns the cap error and the browser uses the keyword fallback. A keyword fallback after a model failure refunds that reservation, so it does not count as an AI answer. Per-IP limits stay at 5/minute and 30/day. The 24h cache key is the normalized question plus the candidate slugs, and does not include the model.

Model ids, thresholds, timeouts, and both caps are `[vars]` in `wrangler.toml`.

Owner override is off unless the secret `ASK_OVERRIDE_TOKEN` is set. Then `X-Ask-Token` must match that secret and `X-Ask-Model` may be `granite`, `deepseek`, `gpt`, or one of the configured model ids. Visitors never get a model picker. The JSON may include `model` for debugging. The homepage does not display it.

## Local test

```
node --test workers/ask-scout/test/logic.test.mjs workers/ask-scout/test/route.test.mjs
```

## Deploy

The route is already uncommented in `wrangler.toml`. Deploy only with Cloudflare credentials:

```
cd workers/ask-scout
npx wrangler deploy
```

Then POST `https://agentscouthq.com/api/ask-scout` with a simple question such as `voice agent` and a hard question such as `open-source browser agent for Python that handles logins and captchas`. Do not merge until the owner confirms the Worker is live.
