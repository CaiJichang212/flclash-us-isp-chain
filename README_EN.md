<div align="center">
  <h1>FlClash US ISP Chain</h1>
  <p>
    <strong>Automated Static Residential US ISP Chain Proxy Skill for FlClash (Clash Meta / Mihomo)</strong>
  </p>
  <p>
    <em>Chain overseas airport nodes (dialer-proxy) with a static residential US ISP, featuring two-tier auto-failover and US-only fallback for ChatGPT, Claude Code, Gemini, Antigravity &amp; Google.</em>
  </p>

  <p>
    <a href="./README.md">简体中文</a> | <strong>English</strong>
  </p>

  <p>
    <a href="https://github.com/CaiJichang212/flclash-us-isp-chain/releases"><img src="https://img.shields.io/badge/Version-v1.4-blue?style=flat-square" alt="Version" /></a>
    <a href="./LICENSE"><img src="https://img.shields.io/badge/License-MIT-green?style=flat-square" alt="License" /></a>
    <a href="https://github.com/CaiJichang212/flclash-us-isp-chain/stargazers"><img src="https://img.shields.io/github/stars/CaiJichang212/flclash-us-isp-chain?style=flat-square&logo=github" alt="GitHub Stars" /></a>
    <a href="https://github.com/CaiJichang212/flclash-us-isp-chain/network/members"><img src="https://img.shields.io/github/forks/CaiJichang212/flclash-us-isp-chain?style=flat-square&logo=git" alt="GitHub Forks" /></a>
    <img src="https://img.shields.io/badge/FlClash-v0.9%2B-0ea5e9?style=flat-square" alt="FlClash" />
    <img src="https://img.shields.io/badge/Mihomo-Chain%20Proxy-8b5cf6?style=flat-square" alt="Mihomo" />
  </p>

  <p>
    <a href="#features">Features</a> •
    <a href="#architecture">Architecture</a> •
    <a href="#benchmarks">Comparison</a> •
    <a href="#quick-start">Quick Start</a> •
    <a href="#daily-usage">Daily Usage</a> •
    <a href="#cli-reference">CLI &amp; Layout</a> •
    <a href="#releases">Releases</a> •
    <a href="#license">License</a>
  </p>
</div>

---

> **One-line summary**: Chain your existing **overseas subscription nodes (`dialer-proxy`)** with a **static residential US ISP** via a persistent FlClash JS override script → deliver low-latency, clean-IP, failover-resilient routing for AI & Google services that survives subscription updates.

<a id="features"></a>
## ✨ Key Features

- **Multi-Tier End-to-End HTTP CONNECT + SOCKS5 Dual-Stack Optimization (New in v1.3)**:
  - Splits trans-Pacific transit nodes into **6 independent tiers** (`Hy2` / `HK-IEPL` / `HK-CN2` / `JP` / `TW` / `US`, excluding detour regions) and runs **true end-to-end `https://www.gstatic.com/generate_204` `url-test` probes** through the residential ISP, cutting real cold-connection latency by **19%–46%**.
  - **Three-Tier Auto-Failover**: `🇺🇸美国ISP-自动容灾` cascades **`HTTP最优 (1-RTT) → SOCKS5最优 (3-RTT end-to-end best) → US-only backup`**, automatically bypassing airports that intercept outbound plaintext `HTTP CONNECT` while pre-wiring an optional **`CUSTOM_VPS_TRANSIT`** slot for self-hosted US West VPS transit.
- **Zero Dual-Country Split & Full Antigravity Coverage (Upgraded in v1.3)**:
  - Adds all 5 commonly missed Antigravity/Google AI domains (`daily-cloudcode-pa.sandbox.googleapis.com`, `cloudaicompanion.googleapis.com`, `antigravity-unleash.goog`, `antigravity.googleapis.com`, `aiplatform.googleapis.com`) plus Google Auth/Billing (`accounts.google.com`, `payments.google.com`, `one.google.com`, etc.), rewrites `geosite-google` / `geosite-category-ai` directly to `美国ISP`, and prepends `AND,((DST-PORT,443),(NETWORK,UDP)),REJECT` to eliminate QUIC drops and HTTP-outbound UDP fallback leaks.
- **Clean US-Only Manual Control (Upgraded in v1.1)**: Exposes only **1 visible group (`美国ISP`)** with zero non-US clutter (`Proxies` / `JP` / `SG` removed), letting you choose between **Auto-Failover**, **HTTP最优**, **SOCKS5最优**, **Legacy Strict Lock**, or any **US subscription node (including high-multiplier)**.
- **Strict Bandwidth Isolation**: Routes ChatGPT, Claude / Claude Code, Gemini, Antigravity, and Google through `美国ISP` while keeping YouTube, GitHub, general overseas traffic, and domestic traffic on their original groups.
- **Subscription-Update Proof**: Deployed as a persistent FlClash JavaScript override script with `CUSTOM_TOP_RULES` support so subscription refreshes never wipe your setup.
- **Cleaner-Proof Persistence Vault, Declarative UI Rule Sync & Multi-Profile Guard (Upgraded in v1.4)**: Out-of-tree vault at `~/.config/flclash-persist/` (`0700`/`0600`) + zero-polling macOS `LaunchAgent` (`database.sqlite` / `database.sqlite-wal` / `config.yaml` / `scripts/`) with real FlClash schema support (`rule_action`/`disabled_rules`), full declarative `SYNCED_UI_RULES` sync (add/edit/disable/delete), atomic `dry-run` rollback, `currentProfileId`-aware multi-profile guarding (`guard add-profile` / `diagnose --all`), `launchd` `PATH` hardening (`FLC-E11`), and a dedicated self-hosted VPS template (`resources/vps-us-isp-chain.template.js`).
- **Unified CLI & Silent-Fallback Detection (New in v1.2)**: Pure-stdlib `scripts/flclash_ctl.py` (`diagnose` / `dry-run` / `probe-isp` / `verify-live` / `install` / `restore` / `guard`) with 3-state live verdicts (`RESIDENTIAL_ISP` / `DEGRADED_US_FALLBACK` / `NON_US_LEAK`), automatic `ipinfo.io` ASN comparison, and direct/chained SOCKS5/HTTP auth probing to isolate upstream `FLC-E04` auth failures immediately.
- **Zero-Cycle Verification Built In**: Ships with `flclash_ctl.py` (with 100% backward-compatible `verify_script.py` wrapper) for offline Node `dry-run` (DFS cycle check, dangling refs, placeholder rejection, US-only purity) and strict HTTP-code `verify-live` checks.

---

<a id="architecture"></a>
## 📐 Architecture & Two-Tier Failover

```mermaid
flowchart LR
    AI["AI & Google Traffic\nChatGPT / Claude / Gemini"] --> G["美国ISP\n(1 Visible select)"]
    G -->|"Default: Auto Failover"| FB["🇺🇸美国ISP-自动容灾\n(Hidden fallback)"]
    G -->|"Manual Strict Lock"| ISP["🇺🇸美国静态住宅ISP\n(SOCKS5 / HTTP)"]
    FB -->|"1st: Healthy Primary"| ISP
    FB -->|"2nd: Timeout >5s"| US["美国ISP-美国节点自动择优\n(Hidden url-test, US-only)"]
    ISP -->|"dialer-proxy"| TR["美国ISP-前置自动择优\n(Hidden url-test, Overseas)"]
```

---

<a id="benchmarks"></a>
## ⚡ Comparison

| Dimension | Manual / Direct Setup | `flclash-us-isp-chain` v1.3 |
| :--- | :--- | :--- |
| **Direct ISP auth from CN** | Often rejected (`SOCKS5 (1 1)` / `HTTP 414`) | Chained via fastest overseas `url-test` transit (~200ms) |
| **Residential ISP outage** | Hard outage or manual switch risking HK/JP geo-blocks | **Auto-degrades to US-only nodes (incl. high-multiplier)**; `verify-live` flags `DEGRADED_US_FALLBACK` + auto-probes SOCKS5 auth |
| **High-risk strict IP lock** | Hard to balance uptime vs strict residential IP | One-click switch to `🇺🇸美国静态住宅ISP` inside `美国ISP` for zero IP hopping |
| **Cache cleaners / UI rule drift** | Cleaners or UI global-rule edits reset `extend_type` to `standard`, wiping groups | **Out-of-tree vault + LaunchAgent auto-heal**, WAL-safe backups, lossless UI rule sync |
| **Loop & config safety** | Easy to introduce `ProxyGroup` cycles or leave placeholders | Mandatory `dry-run` gate (0 cycles, 0 dangling refs, 0 placeholders) before install/heal |

---

<a id="quick-start"></a>
## 🚀 Quick Start

### 1. Prerequisites
- **FlClash** (`v0.9+` recommended on macOS / Windows / Linux) with a working overseas subscription in **Rule** mode.
- **A static residential US ISP proxy**: `server:port`, `username`, `password`, `type` (`socks5` recommended; ensure no single-IP local whitelist blocks overseas transit).
- **Agent-skill-capable AI client** (Antigravity / Claude Code / Codex) plus `Node.js` and `Python 3` for `verify_script.py`.

### 2. Install the Skill
```bash
git clone https://github.com/CaiJichang212/flclash-us-isp-chain.git ~/.agents/skills/flclash-us-isp-chain
```

### 3. Configure in One Prompt
Send a prompt like this to Antigravity / Claude Code (replace placeholders):

> Use the `flclash-us-isp-chain` skill to configure my FlClash profile `<profile_name>` with an overseas transit + static residential US ISP chain proxy: server `<IP:port>`, credentials `<user|pass>`, protocol `SOCKS5`, group name `美国ISP`, routing ChatGPT, Claude Code, Gemini, Antigravity, and Google through it.

The agent automatically inspects your profile, generates the override script, runs `dry-run` cycle verification, backs up `database.sqlite`, atomically restarts FlClash (~2–5s downtime), and verifies live exit IPs.

### 4. Terminal CLI Tip
For **Claude Code** or other CLI tools, enable FlClash **TUN mode**, or export proxy variables in your shell:
```bash
export http_proxy=http://127.0.0.1:7890 https_proxy=http://127.0.0.1:7890
```

---

<a id="daily-usage"></a>
## 🧭 Daily Usage & Failover Inspection

- **Choosing between the top two options**:
  - **`🇺🇸美国ISP-自动容灾` (Default)**: Uses your static residential US ISP when healthy; automatically degrades to the fastest US node if the ISP times out (>5s) and switches back once healthy.
  - **`🇺🇸美国静态住宅ISP` (Strict Lock)**: Pins traffic strictly to your residential ISP with no automatic fallback—ideal for billing or sensitive logins.
  - **US subscription nodes (incl. high-multiplier)**: Available in the same tab for one-click manual switching, guaranteed US-only.
- **How to check which IP is currently active**:
  1. **FlClash Connections tab**: Inspect any `claude.ai` / `chatgpt.com` / `google.com` connection chain (`🇺🇸美国静态住宅ISP` = residential ISP; `美国ISP-美国节点自动择优 → 🇺🇸US xx` = auto-failover active).
  2. **One-line terminal check**:
     ```bash
     curl -s --http1.1 -x http://127.0.0.1:7890 https://claude.ai/cdn-cgi/trace | grep -E '^(ip|loc|colo)='
     ```

---

<a id="cli-reference"></a>
## 🔧 CLI Validator & Project Layout

<details>
<summary><strong>Expand: flclash_ctl.py commands and directory tree (v1.2)</strong></summary>

| Subcommand | Key Flags | Purpose |
| :--- | :--- | :--- |
| `diagnose` | `[--profile-label <name>] [--json]` | Single-shot 5-layer read-only check (process, SQLite drift + backup diff, script & unsynced rules, cleaner logs, guard status) |
| `dry-run` | `--profile <yaml> --script <js>` | Runs override JS in Node with DFS cycle check, dangling-ref, placeholder rejection, and US-only purity checks |
| `probe-isp` | `--script <js> [--via-proxy http://127.0.0.1:7890]` | Reads local `0600` script (never `--password` CLI flag) and probes direct & chained SOCKS5/HTTP auth |
| `verify-live` | `--proxy http://127.0.0.1:7890 [--script <js>]` | Strict HTTP-code + isolation check with 3-state verdict and automatic `ipinfo.io` ASN + `probe-isp` on mismatch |
| `install` | `--profile-label <name> --script <js> [--defer-restart]` | WAL-safe backup → lossless UI rule sync → mandatory `dry-run` gate → atomic SQLite bind & restart |
| `restore` | `[--persist-dir ~/.config/flclash-persist]` | One-click restore of missing script and `script`-mode binding from persistence vault |
| `guard` | `install \| uninstall \| status \| run \| backup \| pause \| resume` | Manage `~/.config/flclash-persist/` vault and macOS `LaunchAgent` auto-heal guard |

> Backward compatibility: `scripts/verify_script.py` remains intact as a thin wrapper delegating `dry-run` and `verify-live` to `flclash_ctl.py`.

Example usage:
```bash
# 1. Single-shot 5-layer diagnostics
python3 scripts/flclash_ctl.py diagnose

# 2. Live verification (with automatic ASN diff & SOCKS5 auth probe on mismatch)
python3 scripts/flclash_ctl.py verify-live \
  --proxy http://127.0.0.1:7890 \
  --script "$HOME/Library/Application Support/com.follow.clash/scripts/<script_id>.js"

# 3. Install persistence vault & macOS LaunchAgent guard
python3 scripts/flclash_ctl.py guard install --profile-label "<profile_name>"
```

```text
flclash-us-isp-chain/
├── LICENSE
├── README.md
├── README_EN.md
├── SKILL.md
├── resources/
│   ├── launchd.guard.plist.template
│   └── us-isp-chain.template.js
└── scripts/
    ├── flclash_ctl.py
    ├── verify_script.py
    └── flclash_ctl/
        ├── __init__.py
        ├── cli.py
        ├── diagnose.py
        ├── dry_run.py
        ├── env.py
        ├── guard.py
        ├── installer.py
        ├── live_check.py
        └── probe.py
```

</details>

---

<a id="releases"></a>
## 📈 Release History

| Version | Highlights |
| :--- | :--- |
| **`v1.4`** | Dynamic FlClash SQLite schema support (`rule_action`/`rule_target`/`disabled_rules`) + full declarative `SYNCED_UI_RULES` sync; `config.yaml` WatchPath & `currentProfileId`-aware runtime drift healing; multi-profile guard CLI (`guard add-profile` / `remove-profile`) & `diagnose --all`; `launchd` minimal-`PATH` `node` discovery + `EnvironmentVariables.PATH` injection (`FLC-E11`) & atomic `dry-run` rollback; dedicated self-hosted VPS template (`resources/vps-us-isp-chain.template.js`) and built-in pure-stdlib `tests/test_flclash_ctl.py` suite |
| **`v1.3`** | 6-tier trans-Pacific end-to-end HTTP CONNECT + SOCKS5 dual-stack `url-test` (`Hy2` / `HK-IEPL` / `HK-CN2` / `JP` / `TW` / `US`, cutting real cold-connection latency by 19%–46%); 3-tier failover (`HTTP最优 → SOCKS5最优 → US-only backup`) + optional `CUSTOM_VPS_TRANSIT` slot; complete Antigravity (5 newly added domains) & Google Auth/Billing unification (`geosite-google`/`geosite-category-ai` rewrite) eliminating dual-country splits; default top QUIC UDP 443 `REJECT` rule & `FLC-E10` airport HTTP-sniffing diagnostic code |
| **`v1.2`** | Modular pure-stdlib CLI `scripts/flclash_ctl.py` (`diagnose` / `probe-isp` / `install` / `restore` / `guard`, backward-compatible with `verify_script.py`); out-of-tree persistence vault (`~/.config/flclash-persist/`) + macOS `LaunchAgent` (`sqlite3.backup()`, `database.sqlite-wal`, `dry-run` heal gate, lossless UI rule sync); 3-state `verify-live` + strict HTTP checks + automatic `ipinfo.io` ASN & SOCKS5/HTTP auth probe; fixed `scoreTransitNode` word-boundary regex & flexible group matching; standardized `FLC-E01`..`FLC-E09` diagnostic matrix |
| **`v1.1`** | Two-tier auto-failover (`fallback` → US-only `url-test` incl. high-multiplier US nodes); US-only manual backup list (removed `Proxies`/`JP`/`SG`); enhanced `verify_script.py` group inspection; revamped bilingual READMEs and MIT `LICENSE` |
| **`v1.0`** | Initial release: overseas `url-test` transit chain, `CUSTOM_TOP_RULES` support, DFS cycle verification, and atomic FlClash SQLite binding |

---

## 🤝 Security & Support

- Zero personal IPs, credentials, or subscription URLs are stored in this repository. Never commit real credentials into shared templates.
- If this skill helps your workflow, please consider giving it a **Star ⭐**!

[![Star History Chart](https://api.star-history.com/svg?repos=CaiJichang212/flclash-us-isp-chain&type=Date)](https://star-history.com/#CaiJichang212/flclash-us-isp-chain&Date)

---

<a id="license"></a>
## 📄 License

Licensed under the [MIT License](./LICENSE).
