---
name: flclash-us-isp-chain
description: >-
  Configure, diagnose, recover, and persist FlClash (Clash Meta / Mihomo) with a
  chained proxy combining an existing airport subscription's overseas nodes
  (dialer-proxy) and a static residential US ISP proxy (SOCKS5/HTTP) for
  low-latency, clean-IP access to ChatGPT, Claude Code, Gemini, Antigravity, and
  Google services. Use this skill whenever a user asks to set up, troubleshoot,
  restore, or harden a static residential ISP proxy, chain proxy (链式代理 / 落地机),
  or dedicated US ISP routing in FlClash.
---

# FlClash Static Residential US ISP Chain Proxy (v1.4)

Configure, diagnose, recover, and persistently guard FlClash to route AI & Google traffic (ChatGPT, Claude Code, Gemini, Antigravity, Google Auth/Billing & suite) through a **static residential US ISP proxy** chained behind **multi-tier trans-Pacific overseas transit pools (`dialer-proxy`)** with end-to-end HTTP CONNECT + SOCKS5 dual-stack `url-test` optimization, a unified pure-stdlib CLI (`scripts/flclash_ctl.py`), and an out-of-tree macOS LaunchAgent persistence vault (`~/.config/flclash-persist/`).

## Architecture Overview

```text
ChatGPT / Claude Code / Gemini / Antigravity (all backends) / Google Auth & Billing
  └─► Top Rules (QUIC UDP 443 REJECT + Core Rules + geosite-google/ai -> 美国ISP)
        └─► [ 美国ISP ]  (1 visible select group; default: 🇺🇸美国ISP-自动容灾)
              ├─► 🇺🇸美国ISP-自动容灾  (hidden fallback; https:// probe, timeout=5000ms)
              │     ├─► 1st: 🇺🇸美国静态住宅ISP-HTTP最优   (end-to-end https url-test, 1-RTT HTTP CONNECT across 6 trans-Pacific tiers + optional CUSTOM_VPS_TRANSIT)
              │     ├─► 2nd: 🇺🇸美国静态住宅ISP-SOCKS5最优 (end-to-end https url-test, 3-RTT SOCKS5 across Hy2 / HK-IEPL / HK-CN2 / JP / TW / US)
              │     └─► 3rd: [ 美国ISP-美国节点自动择优 ]  (hidden url-test, US-only incl. high-multiplier)
              ├─► 🇺🇸美国静态住宅ISP-HTTP最优    (manual strict lock: HTTP CONNECT end-to-end best)
              ├─► 🇺🇸美国静态住宅ISP-SOCKS5最优  (manual strict lock: SOCKS5 end-to-end best, no auto-degrade)
              ├─► 🇺🇸美国静态住宅ISP             (legacy single-transit SOCKS5 compatibility entry)
              └─► All US subscription nodes      (manual switch, US-only incl. high-multiplier)
```

- **Why chained (`dialer-proxy`)**: Many static residential ISP servers reject direct Mainland China connections (`SOCKS5 [1, 1]` / `HTTP 414`), while authenticating immediately when dialed from an overseas transit node.
- **Minimal UI & US-only purity**: Exposes only **1 visible group** (`美国ISP`); all hidden transit/failover groups use `hidden: true`; manual backups are strictly US-only.
- **Zero-secret guarantee**: Never hardcode or echo real user credentials, IPs, or subscription URLs in shared templates, CLI flags (`--password` is forbidden; `probe-isp` reads directly from the local `0600` JS file), or chat logs.

---

## Agent Execution & Tooling Guardrails (Read First)

1. **macOS Sandbox Preflight (`FLC-E09`)**: Commands accessing `~/Library/Application Support/com.follow.clash/`, `~/Library/Logs/`, or `launchctl` are blocked by standard sandbox mode (`Operation not permitted`). Pass `BypassSandbox: true` on the **first** `flclash_ctl.py` call to avoid wasted retries.
2. **Never Probe `/tmp/FlClashSocket_*.sock`**: It is FlClash's internal Dart↔Core IPC socket, **not** a Mihomo HTTP REST API (`external-controller-unix` is empty). Running `curl --unix-socket /tmp/FlClashSocket_*.sock` hangs indefinitely.
3. **Use `ipinfo.io`, Never `ip-api.com`**: Plain-HTTP `ip-api.com` frequently times out over shared airport proxies. Always use `https://ipinfo.io/<ip>/json` (`--max-time 5`)—handled automatically by `flclash_ctl.py verify-live`.
4. **`curl -4 -x` Proxy-Hop Caveat**: `curl -4 -x http://127.0.0.1:7890` only constrains the local TCP hop to `127.0.0.1`; the remote proxy can still exit over IPv6. Use `flclash_ctl.py verify-live` and `probe-isp` for authoritative egress verification.
5. **Single-Shot CLI Over Fragmented Shell Calls**: Always use `scripts/flclash_ctl.py` (`diagnose`, `dry-run`, `install`, `restore`, `verify-live`, `probe-isp`, `guard`) instead of ad-hoc multi-turn `python3 -c` snippets.

---

## Workflow 1: Greenfield Setup (New Configuration)

1. **Collect inputs**: ISP `server`, `port`, `username`, `password`, `type` (`socks5` or `http`), target profile label (e.g. `bigme`), scope (`INCLUDE_GOOGLE_SUITE`), and transit mode (`url-test` recommended vs `fallback`).
2. **Inspect environment in 1 call**:
   ```bash
   python3 scripts/flclash_ctl.py diagnose --profile-label "<label>"
   ```
3. **Prepare override script**: Copy [resources/us-isp-chain.template.js](./resources/us-isp-chain.template.js) (multi-region airport subscriptions) or [resources/vps-us-isp-chain.template.js](./resources/vps-us-isp-chain.template.js) (self-hosted single/multi-node VPS subscriptions) to `<FlClashDataDir>/scripts/<script_id>.js` (e.g. `390000000000000001.js`), fill in `US_ISP_CONFIG`, and `chmod 600`.
4. **Dry-run gate** (enforces syntax, 0 cycles, 0 dangling refs, 0 unreplaced placeholders, US-only purity):
   ```bash
   python3 scripts/flclash_ctl.py dry-run \
     --profile "$HOME/Library/Application Support/com.follow.clash/profiles/<profile_id>.yaml" \
     --script "$HOME/Library/Application Support/com.follow.clash/scripts/<script_id>.js"
   ```
5. **Atomic install & restart** (WAL-safe `sqlite3.backup()`, lossless UI `rules` sync into `CUSTOM_TOP_RULES`, `dry-run` gate, `pkill -TERM -x FlClash`, transactional SQLite bind, relaunch; pass `--defer-restart` to avoid interrupting an active cloud agent turn until ready):
   ```bash
   python3 scripts/flclash_ctl.py install \
     --profile-label "<label>" \
     --script "$HOME/Library/Application Support/com.follow.clash/scripts/<script_id>.js" \
     --script-id 390000000000000001
   ```
6. **End-to-end live verification** (3-state verdict: `RESIDENTIAL_ISP` vs `DEGRADED_US_FALLBACK` vs `NON_US_LEAK`, strict HTTP `204`/`200` checks, bandwidth isolation, plus automatic `ipinfo.io` ASN comparison + `probe-isp` on mismatch):
   ```bash
   python3 scripts/flclash_ctl.py verify-live \
     --proxy http://127.0.0.1:7890 \
     --script "$HOME/Library/Application Support/com.follow.clash/scripts/<script_id>.js"
   ```
7. **Enable persistence guard** (Workflow 4 below).

---

## Workflow 2: Single-Shot Diagnosis (`diagnose` & `probe-isp`)

Whenever the user reports that `美国ISP` disappeared, rules stopped matching, or AI egress IP is wrong:

```bash
# 1. Inspect all 5 layers (single profile or --all guarded profiles, incl. guard.log FLC-E11 scan)
python3 scripts/flclash_ctl.py diagnose --all

# 2. Verify live routing + auto-probe upstream ISP on IP mismatch
python3 scripts/flclash_ctl.py verify-live \
  --proxy http://127.0.0.1:7890 \
  --script "$HOME/Library/Application Support/com.follow.clash/scripts/<script_id>.js"

# 3. Optional standalone SOCKS5/HTTP handshake probe (direct & chained)
python3 scripts/flclash_ctl.py probe-isp \
  --script "$HOME/Library/Application Support/com.follow.clash/scripts/<script_id>.js" \
  --via-proxy http://127.0.0.1:7890
```

### Diagnostic Decision Tree

```mermaid
flowchart TD
    Start["Symptom: US ISP Missing or Wrong Egress IP"] --> D["flclash_ctl.py diagnose"]
    D --> C1{"scripts/<id>.js exists?"}
    C1 -- "No" --> E1["FLC-E01: flclash_ctl.py restore"]
    C1 -- "Yes" --> C2{"extend_type == script & config.yaml has group?"}
    C2 -- "No" --> E2["FLC-E02/E03: flclash_ctl.py install (syncs UI rules + dry-run + restart)"]
    C2 -- "Yes" --> L["flclash_ctl.py verify-live --script <js>"]
    E1 --> L
    E2 --> L
    L --> C3{"Verdict == RESIDENTIAL_ISP?"}
    C3 -- "Yes" --> OK["PASS: Residential US ISP Active & Isolated"]
    C3 -- "No" --> P{"Auto probe-isp Result"}
    P -- "AUTH_FAILED [1,1]" --> E4["FLC-E04: Upstream ISP expired / rotated / IP whitelist"]
    P -- "UNREACHABLE" --> E5["FLC-E05: ISP endpoint down or transit unhealthy"]
    P -- "PROTOCOL_MISMATCH" --> E6["FLC-E06: Switch socks5 <-> http in US_ISP_CONFIG"]
    P -- "OK / OK_VIA_CHAIN_ONLY" --> E7["FLC-E07: ISP healthy; re-select 🇺🇸美国ISP-自动容灾 in FlClash"]
```

---

## Workflow 3: One-Click Recovery (Cleaner Wipe / UI Drift)

If a macOS cleaner (e.g. Tencent Lemon) or FlClash UI global-rule edit flips `extend_type` back to `standard` or removes `scripts/<id>.js`:

```bash
# If persistence guard is installed:
~/.config/flclash-persist/restore.sh
# Or directly via CLI:
python3 scripts/flclash_ctl.py restore
```

This restores any missing script from `~/.config/flclash-persist/scripts/`, losslessly syncs newly added enabled UI rules from SQLite into `CUSTOM_TOP_RULES` (or legacy `DIRECT_RULES`), enforces the `dry-run` gate, re-binds `extend_type = 'script'`, and restarts FlClash.

---

## Workflow 4: Persistence Vault & Auto-Heal Guard (macOS)

Protects scripts and SQLite bindings from cache cleaners and UI mode/rule resets using an out-of-tree vault (`~/.config/flclash-persist/`, `0700`/`0600`) and a zero-polling `launchd` `WatchPaths` agent (`database.sqlite`, `database.sqlite-wal`, `config.yaml`, `scripts/`), with multi-profile support (`extra_profiles`) and `launchd` `PATH` injection:

```bash
# Install vault, initial WAL-safe backup, restore.sh, and load LaunchAgent
python3 scripts/flclash_ctl.py guard install --profile-label "<label>"

# Register or remove additional guarded profiles (e.g., self-hosted VPS profile alongside airport profile)
python3 scripts/flclash_ctl.py guard add-profile --profile-label "<extra_label>"
python3 scripts/flclash_ctl.py guard remove-profile --profile-label "<extra_label>"

# Check status / force snapshot / pause / resume / uninstall
python3 scripts/flclash_ctl.py guard status
python3 scripts/flclash_ctl.py guard backup
python3 scripts/flclash_ctl.py guard pause    # creates GUARD_DISABLED sentinel
python3 scripts/flclash_ctl.py guard resume
python3 scripts/flclash_ctl.py guard uninstall
```

---

## Standardized Error-Code & Troubleshooting Matrix

| Code | Signature | Root Cause | Action |
| :--- | :--- | :--- | :--- |
| **`FLC-E01`** | `scripts/<id>.js` missing or `<200B` | Cleaner app or profile reset deleted script | Run `flclash_ctl.py restore` (recovers from vault with `chmod 600`). |
| **`FLC-E02`** | `profiles.extend_type = 'standard'` OR active `config.yaml` missing `美国ISP` | UI global rule edit bypassed JS override and regenerated `config.yaml` in standard mode | Run `flclash_ctl.py install` or `restore` (v1.4 LaunchAgent watches `config.yaml` + `currentProfileId` and auto-heals within ~15s). |
| **`FLC-E03`** | Enabled SQLite `rules` (`rule_action`/`rule_target`/`disabled_rules`) out of sync with JS `SYNCED_UI_RULES` | Adding, editing, disabling, or deleting rules in FlClash UI drifted from script | `flclash_ctl.py install` / v1.4 `guard` declaratively syncs `BEGIN:SYNCED_UI_RULES..END:SYNCED_UI_RULES` with automatic `dry-run` failure rollback. |
| **`FLC-E04`** | `probe-isp` returns `AUTH_FAILED` (`SOCKS5 [1, 1]`) both direct & chained; `verify-live` shows `DEGRADED_US_FALLBACK` with airport ASN | **Silent fallback masked upstream ISP auth failure** (expired, quota exhausted, password rotated, or source-IP whitelist) | Do **not** rewrite FlClash config; verify credentials/expiry and disable source-IP whitelist in vendor panel, then re-run `probe-isp`. |
| **`FLC-E05`** | `probe-isp` returns `UNREACHABLE` | ISP host/port down or transit proxy broken | Check `api.ipify.org` transit health and verify host/port in vendor panel. |
| **`FLC-E06`** | `probe-isp` returns `PROTOCOL_MISMATCH` (`[5, 255]` or empty HTTP reply) | `US_ISP_CONFIG.type` (`socks5` vs `http`) mismatch | Switch `type` in `US_ISP_CONFIG`, run `dry-run`, and re-install. |
| **`FLC-E07`** | `probe-isp` is `OK`, but `verify-live` shows airport IP | `美国ISP` selected a non-ISP node or fallback latched | Confirm `selected_map["美国ISP"]` is `🇺🇸美国ISP-自动容灾`. |
| **`FLC-E08`** | `dry-run` fails (cycle / dangling ref / placeholder / non-US leak) | Mutual `ProxyGroup` reference or unedited template | Fix script before touching FlClash (`install`/`guard` refuse to proceed until `dry-run` exits `0`). |
| **`FLC-E09`** | Sandbox `Operation not permitted`, `FlClashSocket` hang, or `ip-api.com` timeout | Tooling / environment trap | Use `BypassSandbox: true`, never `curl` `FlClashSocket`, rely on `flclash_ctl.py` (`ipinfo.io` + `--http1.1`). |
| **`FLC-E10`** | `🇺🇸美国静态住宅ISP-HTTP最优` times out (~3000ms `<EOF>`) while `SOCKS5最优` works | Airport exit servers enable outbound plaintext HTTP sniffing/auditing (`destOverride: http`), hijacking `HTTP CONNECT` | Keep `🇺🇸美国ISP-自动容灾` (auto-falls through to `SOCKS5最优` cleanly) or configure `CUSTOM_VPS_TRANSIT` / `vps-us-isp-chain.template.js` with a self-hosted VPS to unlock 1-RTT `HTTP CONNECT`. |
| **`FLC-E11`** | `guard.log` shows `Auto-heal failed: [Errno 2] No such file or directory: 'node'` | macOS `launchd` minimal default `PATH` (`/usr/bin:/bin:/usr/sbin:/sbin`) omitted `node` binary | Re-run `flclash_ctl.py guard install` (v1.4 injects `EnvironmentVariables.PATH` into plist and probes `~/.local/bin`, Homebrew, and `~/.nvm` in `_find_node_bin()`). |

> **TUN & QUIC Best Practice**: For **Antigravity** (Go language server / gRPC) and **Claude Code**, keep FlClash **TUN / 虚拟网卡 ON and System Proxy OFF** (avoid dual-enabling on macOS), and retain the top rule `AND,((DST-PORT,443),(NETWORK,UDP)),REJECT` to prevent QUIC stalls and UDP fallback leaks.
