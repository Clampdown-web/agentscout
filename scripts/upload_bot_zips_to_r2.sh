#!/usr/bin/env bash
# TASK-70/72: upload all 30 Bot Store ZIPs to the private R2 bucket.
# Idempotent: re-running overwrites the same keys. Keys must match
# BOT_ZIP_KEYS in cloudflare-bot-delivery-worker/src/index.js:
#   roles     -> "<role>.zip"              (.bot-zips-private/roles/, built by
#                scripts/build_25_agent_packs.py; gitignored, never published)
#   flagships -> file basename, e.g. agentscout-ops-monitor-bot.zip
#                (.bot-zips-private/flagships/; place local copies there)
# Usage: [BOT_ZIPS_BUCKET=agentscout-bot-zips] scripts/upload_bot_zips_to_r2.sh
# Requires: wrangler logged in (Grok). Public ZIPs were removed in Phase 2
# (TASK-72); this script only uploads to private R2.
set -euo pipefail
cd "$(dirname "$0")/.."
BUCKET="${BOT_ZIPS_BUCKET:-agentscout-bot-zips}"
ROLES="accountant appointment-setter community-manager content-strategist copywriter customer-support data-analyst email-marketer google-review-replier graphic-designer influencer-scout invoice-chaser lead-gen market-researcher meta-ads-agent outreach-agent personal-assistant product-builder recruiter seo-specialist social-media-manager tiktok-shop-manager translator video-editor web-designer"
FLAGSHIPS="agentscout-ops-monitor-bot.zip agentscout-seo-aeo-auditor-bot.zip agentscout-competitive-intel-bot.zip agentscout-ceo-coordinator-bot.zip agentscout-4-bot-team-bundle.zip"
count=0
for role in $ROLES; do
  file=".bot-zips-private/roles/${role}.zip"
  [ -f "$file" ] || { echo "missing: $file" >&2; exit 1; }
  wrangler r2 object put "${BUCKET}/${role}.zip" --file "$file" --remote
  count=$((count + 1))
done
for name in $FLAGSHIPS; do
  file=".bot-zips-private/flagships/${name}"
  [ -f "$file" ] || { echo "missing: $file" >&2; exit 1; }
  wrangler r2 object put "${BUCKET}/${name}" --file "$file" --remote
  count=$((count + 1))
done
[ "$count" -eq 30 ] || { echo "expected 30 uploads, did $count" >&2; exit 1; }
echo "Uploaded $count ZIPs to r2://${BUCKET}/"
