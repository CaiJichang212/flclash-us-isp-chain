---
name: flclash-us-isp-chain
description: >-
  Configure FlClash (Clash Meta / Mihomo) with a chained proxy combining an
  existing airport subscription's overseas nodes (dialer-proxy) and a static
  residential US ISP proxy (SOCKS5/HTTP) for low-latency, clean-IP access to
  ChatGPT, Claude Code, Gemini, Antigravity, and Google services. Use this skill
  whenever a user asks to set up a static residential ISP proxy, chain proxy
  (链式代理 / 落地机), or dedicated US ISP routing in FlClash.
---

# FlClash Static Residential US ISP Chain Proxy

Configure FlClash to route AI & Google traffic (ChatGPT, Claude Code, Gemini, Antigravity, Google suite) through a **static residential US ISP proxy** chained behind the user's existing overseas subscription nodes (`dialer-proxy`), using a persistent JavaScript override script so subscription updates never wipe the setup.

## Architecture Overview

```text
ChatGPT / Claude Code / Gemini / Antigravity / Google
  └─► Top Rules / Google Group
        └─► [ 美国ISP ]  (1 visible select group; default: 🇺🇸美国ISP-自动容灾)
              ├─► 🇺🇸美国ISP-自动容灾  (hidden fallback; timeout=5000ms, interval=180s)
              │     ├─► 1st: 🇺🇸美国静态住宅ISP ─► dialer-proxy ─► [ 美国ISP-前置自动择优 ] (hidden url-test, all overseas)
              │     └─► 2nd: [ 美国ISP-美国节点自动择优 ] (hidden url-test, US-only incl. high-multiplier)
              ├─► 🇺🇸美国静态住宅ISP  (manual strict lock: no auto-degrade)
              └─► All US subscription nodes (manual switch, US-only incl. high-multiplier)
```

- **Why chained (`dialer-proxy`)**: Many static residential ISP servers reject direct Mainland China connections (`SOCKS5 (1 1)` / `HTTP 414 Proxy Authentication Failed`), while authenticating immediately when dialed from an overseas transit node.
- **Minimal UI**: Exposes only **1 new visible group** (`美国ISP`); the overseas transit selector is marked `hidden: true`.
- **Bandwidth isolation**: YouTube, domestic traffic, and general overseas traffic remain on their original groups (`YouTube`, `DIRECT`, `Proxies`) instead of consuming residential ISP bandwidth.
- **Zero-secret sharing**: Never hardcode or echo real user credentials, IPs, or subscription URLs in shared templates or chat logs.

---

## Step-by-Step Workflow

### Step 1: Gather Inputs & Inspect FlClash Environment

Collect from the user:
1. Static residential ISP details: `server`, `port`, `username`, `password`, `type` (`socks5` or `http`), and target group name (default: `美国ISP`).
2. Target FlClash profile label (e.g., `bigme`).
3. Scope preference: AI-only (ChatGPT + Claude) or AI + Google suite (Gemini, Antigravity, Google).
4. Transit preference: lowest-latency `url-test` across all overseas nodes (recommended, default) vs fixed-priority `fallback`.

Locate FlClash's data directory:
- **macOS**: `~/Library/Application Support/com.follow.clash/`
- **Windows**: `%APPDATA%\com.follow.clash\`
- **Linux**: `~/.local/share/com.follow.clash/`

Inspect `database.sqlite` and the target profile YAML (without printing subscription URLs or proxy passwords):
```bash
sqlite3 ~/Library/Application\ Support/com.follow.clash/database.sqlite \
  "SELECT id, type, label, extend_type, script_id FROM profiles;"
sqlite3 ~/Library/Application\ Support/com.follow.clash/database.sqlite \
  "SELECT id, label, last_update_time FROM scripts;"
sqlite3 ~/Library/Application\ Support/com.follow.clash/database.sqlite \
  "SELECT type, content, target, disabled FROM rules;"
```
Note:
- The target profile's `id` (its YAML is `profiles/<id>.yaml`).
- Existing group names (`Proxies`, `Google`, `AI`, etc.) and any notice/info node patterns (`剩余流量`, `套餐到期`, `EMBY`, etc.) to exclude from transit candidates.
- Any active custom rules in FlClash UI (**编辑全局规则** / `rules` table): under `extend_type = script`, UI global rules may not be merged into the generated `config.yaml`, so migrate enabled ones into `CUSTOM_TOP_RULES` in the script.

---

### Step 2: Generate the Persistent Override Script

Copy [resources/us-isp-chain.template.js](./resources/us-isp-chain.template.js) to `<FlClashDataDir>/scripts/<script_id>.js` (e.g., `390000000000000001.js`) and fill in `US_ISP_CONFIG`:

- `dialer-proxy` on the injected ISP node points to the hidden transit group (`美国ISP-前置自动故障转移`).
- **Hidden transit group** (`hidden: true`):
  - Recommended (`url-test`): `interval: 300`, `timeout: 3000`, `tolerance: 80`, `lazy: false`, containing all real overseas nodes (not limited to US, so low-latency HK/SG/JP IEPL nodes can drastically cut total latency).
  - Alternative (`fallback`): use if the user prefers fixed node order with zero mid-session switching.
- **Visible group** (`美国ISP`, `type: select`):
  - First item (default when `ENABLE_US_AUTO_FAILOVER = true`): `🇺🇸美国ISP-自动容灾` (`hidden: true`, `type: fallback`, `interval: 180`, `timeout: 5000` to resist brief jitter), which prioritizes `🇺🇸美国静态住宅ISP` and automatically degrades to hidden `美国ISP-美国节点自动择优` (`url-test` across **US-only** nodes including high-multiplier US nodes) if the residential ISP fails.
  - Second item: `🇺🇸美国静态住宅ISP` (manual strict lock to residential IP with zero auto-degrade).
  - Remaining manual backup items: strictly **US-only** subscription nodes (matching `/🇺🇸|美国|(?<![A-Za-z])US(?![A-Za-z])/i`, including high-multiplier US nodes; no `Proxies`, `JP`, or `SG`).
- **CRITICAL — Avoid ProxyGroup Loops**:
  - If you add `美国ISP` into existing `Google` or `AI` groups, **NEVER** put `Google` or `AI` inside `美国ISP`'s `proxies` list! Otherwise Mihomo aborts loading with `loop is detected in ProxyGroup`.
- **Rule placement**:
  - Prepend ChatGPT / OpenAI / Codex / Anthropic / Claude Code / Gemini / AI Studio / Antigravity / DeepMind / NotebookLM rules to the **top** of `config.rules` so they match before `geosite-category-ai` or `MATCH`.
  - Keep `RULE-SET,geosite-youtube,YouTube` ahead of `geosite-google` so YouTube stays on the subscription's normal node.

---

### Step 3: Dry-Run & Cycle-Check Before Touching FlClash

**Always** run [scripts/verify_script.py](./scripts/verify_script.py) `dry-run` against the target profile YAML before modifying `database.sqlite` or restarting FlClash:

```bash
python3 scripts/verify_script.py dry-run \
  --profile "$HOME/Library/Application Support/com.follow.clash/profiles/<profile_id>.yaml" \
  --script "$HOME/Library/Application Support/com.follow.clash/scripts/<script_id>.js"
```

Confirm:
- `node` executes `main(config)` with exit code `0`.
- Full DFS check reports **ZERO cycles** across all `proxy-groups` and `dialer-proxy` references.
- Expected visible groups, hidden transit group, and top rules are present.

---

### Step 4: Atomically Bind Script & Fast-Restart FlClash

> **Important**: Stopping FlClash briefly interrupts network access for cloud AI agents. Always back up `database.sqlite` first, then run quit → SQLite update → relaunch in **one atomic command** (~2–5s downtime).

On macOS (`osascript quit` may be cancelled by FlClash's tray behavior, so use `pkill -TERM -x FlClash`):

```bash
CLASH_DIR="$HOME/Library/Application Support/com.follow.clash"
cp "$CLASH_DIR/database.sqlite" "$CLASH_DIR/backups/database.sqlite.bak.$(date +%Y%m%d_%H%M%S)"

pkill -TERM -x FlClash
for i in 1 2 3 4 5 6 7 8; do pgrep -x FlClash >/dev/null || break; sleep 0.5; done

python3 -c '
import sqlite3, json, os, time
db = os.path.expanduser("~/Library/Application Support/com.follow.clash/database.sqlite")
profile_id = 370177860456943616   # replace with actual profile id
script_id = 390000000000000001    # replace with actual script id
conn = sqlite3.connect(db)
cur = conn.cursor()
cur.execute(
    "INSERT OR REPLACE INTO scripts (id, label, last_update_time, url, \"order\") VALUES (?, ?, ?, NULL, 1)",
    (script_id, "美国ISP 链式自动择优", int(time.time())),
)
cur.execute("SELECT selected_map FROM profiles WHERE id=?", (profile_id,))
row = cur.fetchone()
sm = json.loads(row[0]) if row and row[0] else {}
sm["美国ISP"] = "🇺🇸美国ISP-自动容灾"
sm["Google"] = "美国ISP"  # include when routing Google suite through US ISP
cur.execute(
    "UPDATE profiles SET extend_type=?, script_id=?, selected_map=? WHERE id=?",
    ("script", script_id, json.dumps(sm, ensure_ascii=False), profile_id),
)
conn.commit()
conn.close()
'

open -a FlClash
sleep 5
pgrep -fl FlClash
```

---

### Step 5: End-to-End Verification

Run the live verification helper through FlClash's local mixed port (`127.0.0.1:7890`):

```bash
python3 scripts/verify_script.py verify-live \
  --proxy http://127.0.0.1:7890 \
  --expected-ip <YOUR_ISP_EXIT_IP>
```

Verify:
1. `chatgpt.com/cdn-cgi/trace` and `claude.ai/cdn-cgi/trace` (with `--http1.1`) both report `ip=<YOUR_ISP_EXIT_IP>` and `loc=US`.
2. `www.google.com/generate_204` returns `HTTP 204` and `gemini.google.com` returns `HTTP 200`.
3. General traffic (`api.ipify.org`) still exits via the normal subscription node (confirming bandwidth isolation).
4. Remind the user: for CLI tools like **Claude Code**, keep FlClash **TUN / 虚拟网卡** enabled or export `http_proxy=http://127.0.0.1:7890 https_proxy=http://127.0.0.1:7890` in the shell.

---

## Troubleshooting Quick Reference

| Symptom | Cause | Fix |
| :--- | :--- | :--- |
| `SOCKS5 (1 1)` or `HTTP 414 Proxy Authentication Failed` when testing ISP directly | ISP blocks Mainland China source IPs | Always test via chained overseas proxy (`dialer-proxy` / `127.0.0.1:7890`); also check ISP panel IP whitelist if still failing |
| `loop is detected in ProxyGroup: [AI 美国ISP]` | Mutual reference between `美国ISP` and `AI`/`Google` | Remove `AI`/`Google` from `美国ISP`'s `proxies`; re-run `verify_script.py dry-run` |
| High latency (~800ms+) on `🇺🇸美国静态住宅ISP` | `fallback` stuck on a slow/congested US node | Switch hidden transit group to `type: "url-test"` with `tolerance: 80` across all overseas nodes |
| `curl: (16) Error in the HTTP2 framing layer` on trace check | Cloudflare HTTP/2 framing quirk with curl over proxy | Pass `--http1.1` to `curl` |
| ChatGPT works in browser, Claude Code fails in terminal | System proxy active, TUN disabled, CLI ignores macOS system proxy | Enable FlClash `虚拟网卡 (TUN)` or export `http_proxy`/`https_proxy` |
| Rules in FlClash UI **编辑全局规则** are enabled but hit `Match` / do not apply | Under `extend_type = script`, UI global rules may not merge into generated `config.yaml` (verify with `grep <pattern> config.yaml`) | Move those rules into `CUSTOM_TOP_RULES` at the top of the override script and restart FlClash |
| Clicking **更新** on the FlClash dashboard | Re-fetches the airport YAML and automatically re-runs the bound override script | ISP node, `美国ISP` group, and rules are preserved; just confirm `美国ISP` still selects `🇺🇸美国静态住宅ISP` |
