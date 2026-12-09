# Maker unavailable email (draft)

Draft for owner approval, Dec 9 2026. The link checkers do not send this message. They only append a row to `data/maker_unavailable_queue.json`. Send it after this template is approved, from The AgentScout Team. Do not put a person's name on it.

Replace the `{{placeholders}}` from the queue row. `{{listing_url}}` is `https://agentscouthq.com/tools/{{slug}}.html`. `{{reason}}` is the check's short status, such as `HTTP 410` or `DNS lookup failed (NXDOMAIN)`.

Subject: Your AgentScout listing link for {{name}} is not reachable

```html
<p>Hello,</p>
<p>The AgentScout Team checks the link on each listing. The link for <strong>{{name}}</strong> did not open when we checked it.</p>
<p>What we saw: {{reason}}. The first failed check was {{first_failed}}, and we queued this note on {{queued_on}}.</p>
<p>Your listing is still at <a href="{{listing_url}}">{{listing_url}}</a>. Reply to this email with a working URL within 14 days and we will point the listing at it and keep the page in the directory.</p>
<p>If we still cannot open the link 14 days after {{queued_on}}, we will hide the listing from the directory, category pages, search, and the sitemap. The page itself will stay up, with a short note that the tool appears to be unavailable.</p>
<p>Thank you,<br>The AgentScout Team</p>
```
