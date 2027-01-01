# Ask Scout Worker

Separate Worker for Ask AgentScout AI answers. It is not deployed by this change.

Intended route after owner approval: `agentscouthq.com/api/ask-scout*`

Local test, no deploy:

```
cd workers/ask-scout
npx wrangler dev --local
```

Workers AI needs a remote binding and Cloudflare credentials. Without those, unit-test the picker with:

```
node --test workers/ask-scout/test/logic.test.mjs
```

Owner-approved deploy, later:

```
cd workers/ask-scout
npx wrangler deploy
```

Deploy this Worker and confirm `/api/ask-scout` before merging the homepage change.
