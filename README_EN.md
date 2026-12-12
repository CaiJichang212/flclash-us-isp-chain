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
    <a href="https://github.com/CaiJichang212/flclash-us-isp-chain/releases"><img src="https://img.shields.io/badge/Version-v1.1-blue?style=flat-square" alt="Version" /></a>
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

- **Two-Tier Automatic Failover (New in v1.1)**:
  - **Tier 1 (Transit failover)**: Hidden `url-test` group (`美国ISP-前置自动择优`) continuously picks the lowest-latency healthy overseas node to dial your residential ISP, bypassing direct Mainland China rejections (`SOCKS5 (1 1)` / `HTTP 414`).
  - **Tier 2 (Residential ISP failover)**: Hidden `fallback` group (`🇺🇸美国ISP-自动容灾`, `timeout=5000ms` / `interval=180s` anti-flapping) prioritizes `🇺🇸美国静态住宅ISP` and automatically degrades to a hidden **US-only** `url-test` pool (`美国ISP-美国节点自动择优`, including high-multiplier US nodes) if the residential ISP goes down, switching back automatically upon recovery.
- **Clean US-Only Manual Control (Upgraded in v1.1)**: Exposes only **1 visible group (`美国ISP`)** with zero non-US clutter (`Proxies` / `JP` / `SG` removed), letting you choose between **Auto-Failover**, **Strict Residential ISP Lock**, or any **US subscription node (including high-multiplier)**.
- **Strict Bandwidth Isolation**: Routes ChatGPT, Claude / Claude Code, Gemini, Antigravity, and Google through `美国ISP` while keeping YouTube, GitHub, general overseas traffic, and domestic traffic on their original groups.
- **Subscription-Update Proof**: Deployed as a persistent FlClash JavaScript override script with `CUSTOM_TOP_RULES` support so subscription refreshes never wipe your setup.
- **Zero-Cycle Verification Built In**: Ships with `verify_script.py` for offline Node `dry-run` (full DFS cycle check + group purity inspection) and `verify-live` exit-IP validation.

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

| Dimension | Manual / Direct Setup | `flclash-us-isp-chain` v1.1 |
| :--- | :--- | :--- |
| **Direct ISP auth from CN** | Often rejected (`SOCKS5 (1 1)` / `HTTP 414`) | Chained via fastest overseas `url-test` transit (~200ms) |
| **Residential ISP outage** | Hard outage or manual switch risking HK/JP geo-blocks | **Auto-degrades to US-only nodes (incl. high-multiplier)** and recovers automatically |
| **High-risk strict IP lock** | Hard to balance uptime vs strict residential IP | One-click switch to `🇺🇸美国静态住宅ISP` inside `美国ISP` for zero IP hopping |
| **Subscription refresh** | Manual YAML edits wiped on every update | Persistent JS override automatically re-applied on every refresh |
| **Loop & config safety** | Easy to introduce `ProxyGroup` cycles | Mandatory `dry-run` DFS cycle check + SQLite backup before restart |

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
<summary><strong>Expand: verify_script.py commands and directory tree</strong></summary>

| Subcommand | Key Flags | Purpose |
| :--- | :--- | :--- |
| `dry-run` | `--profile <yaml> --script <js>` | Runs the override script in Node, performs full DFS cycle checks, and prints `美国ISP` & failover group members |
| `verify-live` | `--proxy http://127.0.0.1:7890 --expected-ip <ip>` | Verifies live ChatGPT / Claude / Google / Gemini routing and general traffic isolation |

Example usage:
```bash
python3 scripts/verify_script.py dry-run \
  --profile "$HOME/Library/Application Support/com.follow.clash/profiles/<profile_id>.yaml" \
  --script "$HOME/Library/Application Support/com.follow.clash/scripts/<script_id>.js"

python3 scripts/verify_script.py verify-live \
  --proxy http://127.0.0.1:7890 \
  --expected-ip <YOUR_ISP_EXIT_IP>
```

```text
flclash-us-isp-chain/
├── LICENSE
├── README.md
├── README_EN.md
├── SKILL.md
├── resources/
│   └── us-isp-chain.template.js
└── scripts/
    └── verify_script.py
```

</details>

---

<a id="releases"></a>
## 📈 Release History

| Version | Highlights |
| :--- | :--- |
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
