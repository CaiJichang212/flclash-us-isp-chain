<div align="center">
  <h1>FlClash US ISP Chain</h1>
  <p>
    <strong>面向 FlClash（Clash Meta / Mihomo）的美国静态住宅 ISP 链式代理自动化配置技能</strong>
  </p>
  <p>
    <em>Automated overseas-transit + static residential US ISP chain proxy with two-tier auto-failover and US-only fallback for ChatGPT, Claude Code, Gemini, Antigravity &amp; Google.</em>
  </p>

  <p>
    <strong>简体中文</strong> | <a href="./README_EN.md">English</a>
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
    <a href="#features">核心特性</a> •
    <a href="#architecture">架构与容灾</a> •
    <a href="#benchmarks">方案对比</a> •
    <a href="#quick-start">快速开始</a> •
    <a href="#daily-usage">日常使用</a> •
    <a href="#cli-reference">CLI 与目录</a> •
    <a href="#releases">版本演进</a> •
    <a href="#license">开源协议</a>
  </p>
</div>

---

> **一句话定位**：将你现有的**海外机场节点（`dialer-proxy`）**与**美国静态住宅 ISP** 串成双层自动容灾链式代理 → 一键注入持久化 FlClash 覆写脚本 → 交付低延迟、纯净 IP、不断流且订阅更新不丢失的 AI & Google 专属路由。

<a id="features"></a>
## ✨ 核心特性

- **多线路端到端 HTTP CONNECT + SOCKS5 双栈择优（v1.3 新增）**：
  - 将跨太平洋前置拆分为 **6 组独立通道**（`Hy2` / `HK-IEPL` / `HK-CN2` / `JP` / `TW` / `US`，剔除 SG/东南亚/欧美绕路节点），用 `https://www.gstatic.com/generate_204` 执行**穿透住宅 ISP 的真实端到端 `url-test`**，实测冷连接延迟降低 **19%–46%**。
  - **三级自动容灾**：`🇺🇸美国ISP-自动容灾` 按 **`HTTP最优（1-RTT 握手）→ SOCKS5最优（3-RTT 真实端到端保底）→ 纯美国节点兜底`** 顺位无缝切换；自动规避拦截明文 `HTTP CONNECT` 的机场后端，并预留 **`CUSTOM_VPS_TRANSIT`** 自建美西 VPS 直通槽位。
- **彻底消灭双国分裂与 Antigravity 全量覆盖（v1.3 升级）**：
  - 补全 `daily-cloudcode-pa.sandbox.googleapis.com`、`cloudaicompanion.googleapis.com`、`antigravity-unleash.goog`、`antigravity.googleapis.com`、`aiplatform.googleapis.com` 全部 5 个 Antigravity/AI 易漏域名，以及 `accounts.google.com`、`payments.google.com`、`one.google.com` 等鉴权与账单核心域名，并将 `geosite-google` / `geosite-category-ai` 统一改写指向 `美国ISP`；顶部内置 `AND,((DST-PORT,443),(NETWORK,UDP)),REJECT` 消除 QUIC 丢包假死与 HTTP 出站 UDP 回落泄漏。
- **纯净手动控制（v1.1 升级）**：面板仅新增 **1 个可见分组 `美国ISP`**，彻底移除非美国节点（`Proxies` / `JP` / `SG`），同时保留 **自动容灾**、**HTTP最优**、**SOCKS5最优**、**兼容单节点** 与 **全部纯美国节点（含高倍）** 自由切换。
- **带宽与流量精准隔离**：ChatGPT、Claude / Claude Code、Gemini、Antigravity 与 Google 全家桶走 `美国ISP`；YouTube、GitHub、常规外网仍走原机场分组，国内流量直连，不浪费住宅 ISP 带宽。
- **更新订阅永不丢失**：通过 FlClash 持久化 JavaScript 覆写脚本动态注入；内置 `CUSTOM_TOP_RULES` 承接脚本模式下的自定义高优先级规则。
- **防清理持久化保险箱、声明式 UI 规则同步与多订阅协同守护（v1.4 升级）**：独立持久化目录 `~/.config/flclash-persist/`（`0700`/`0600`）+ macOS `LaunchAgent` 监听（`database.sqlite` / `database.sqlite-wal` / `config.yaml` / `scripts/`），适配 FlClash 真实 `rule_action`/`disabled_rules` 表实现 UI 规则**增/改/禁/删全量声明式同步**、`dry-run` 失败原子回滚、`currentProfileId` 精准判定与多订阅守护（`guard add-profile` / `diagnose --all`），并内置 `launchd` `PATH` 注入与自建 VPS 链式模板（`resources/vps-us-isp-chain.template.js`）。
- **一体化 CLI 与静默容灾透视（v1.2 新增）**：内置纯标准库 `scripts/flclash_ctl.py`（`diagnose` / `dry-run` / `probe-isp` / `verify-live` / `install` / `restore` / `guard`），提供三态实测判定（`RESIDENTIAL_ISP` / `DEGRADED_US_FALLBACK` / `NON_US_LEAK`），遇出口 IP 偏差时自动触发 `ipinfo.io` ASN 对比与直连/链式 SOCKS5/HTTP 握手探针，快速区分配置问题与上游 ISP 鉴权失效（`FLC-E04`）。
- **零环路防错校验**：内置 `flclash_ctl.py`（并 100% 向后兼容 `verify_script.py`）离线 `dry-run`（全图 DFS 循环引用、悬空引用、未替换占位符与纯美国成员校验）与 `verify-live` 严格状态码实测。

---

<a id="architecture"></a>
## 📐 架构与双层容灾链路

```mermaid
flowchart LR
    AI["AI & Google 流量\nChatGPT / Claude / Gemini"] --> G["美国ISP\n(唯一可见 select)"]
    G -->|"默认: 自动容灾"| FB["🇺🇸美国ISP-自动容灾\n(隐藏 fallback)"]
    G -->|"手动锁死纯净IP"| ISP["🇺🇸美国静态住宅ISP\n(SOCKS5 / HTTP)"]
    FB -->|"顺位 1: 健康优先"| ISP
    FB -->|"顺位 2: 超时5s退化"| US["美国ISP-美国节点自动择优\n(隐藏 url-test, 仅US)"]
    ISP -->|"dialer-proxy"| TR["美国ISP-前置自动择优\n(隐藏 url-test, 全海外)"]
```

---

<a id="benchmarks"></a>
## ⚡ 实战方案对比

| 维度 | 手动直连 / 常规配置 | `flclash-us-isp-chain` v1.3 |
| :--- | :--- | :--- |
| **大陆直连住宅 ISP** | 常遇 `SOCKS5 (1 1)` / `HTTP 414` 拒绝认证 | 全海外 `url-test` 链式拨号，秒连且延迟低至 ~200ms |
| **住宅 ISP 宕机/过期** | 直接断网或手动改规则，易误切香港/日本触发 AI 风控 | **自动退化至仅美国节点（含高倍）**，`verify-live` 自动识别 `DEGRADED_US_FALLBACK` + SOCKS5 探针定位根因 |
| **高风控严格锁 IP** | 无法兼顾自动容灾与手动锁死 | `美国ISP` 内一键切换 `🇺🇸美国静态住宅ISP`，宁可断流也不换 IP |
| **清理工具 / UI 规则漂移** | 清理缓存或编辑 UI 全局规则导致 `extend_type` 退回 `standard`、策略组消失 | **独立保险箱 + LaunchAgent 自动监听**，无损同步 UI 规则、WAL 安全备份并自愈恢复 |
| **配置防错与环路风险** | 易误配 `ProxyGroup` 循环引用或占位符导致内核启动失败 | 上线/自愈前强制 `dry-run`（零环路 + 零悬空引用 + 零占位符）门禁 |

---

<a id="quick-start"></a>
## 🚀 快速开始

### 1. 环境准备
- **FlClash**（推荐 `v0.9+`，macOS / Windows / Linux 均可）及一份正常可用的海外机场订阅（规则模式 `Rule`）。
- **一条美国静态住宅 ISP 代理**：提前记下 `IP:端口`、账号密码、协议类型（推荐 `SOCKS5`，确认未开启仅限本机 IP 白名单）。
- **支持 Agent Skills 的 AI 客户端**（Antigravity / Claude Code / Codex）与 `Node.js`、`Python 3`（用于 `verify_script.py` 校验）。

### 2. 安装技能
```bash
git clone https://github.com/CaiJichang212/flclash-us-isp-chain.git ~/.agents/skills/flclash-us-isp-chain
```

### 3. 一句话让 AI 自动配置
在 Antigravity / Claude Code 中发送以下指令（替换尖括号内容）：

> 请使用 `flclash-us-isp-chain` 技能，帮我把 FlClash 的 `<你的订阅名>` 配置为海外前置 + 美国静态住宅 ISP 链式代理：地址 `<IP:端口>`，账号密码 `<账号|密码>`，协议 `SOCKS5`，分组取名「美国ISP」，让 ChatGPT、Claude Code、Gemini、Antigravity 和 Google 都走美国ISP。

AI 将自动执行：探测配置 → 生成覆写脚本 → `dry-run` 零环路校验 → 备份 `database.sqlite` 并原子重启 FlClash（约 2–5 秒）→ `verify-live` 端到端出口验证。

### 4. 终端 CLI 工具提示
使用 **Claude Code** 等终端工具时，建议开启 FlClash **虚拟网卡（TUN）**；若仅开启系统代理，请在终端导出环境变量：
```bash
export http_proxy=http://127.0.0.1:7890 https_proxy=http://127.0.0.1:7890
```

---

<a id="daily-usage"></a>
## 🧭 日常使用与容灾状态判断

- **核心选项区分**：
  - **`🇺🇸美国ISP-自动容灾`（默认推荐）**：住宅 ISP 健康时走住宅 IP；连续超时 >5 秒自动退化至最快的普通美国节点，恢复后自动切回。
  - **`🇺🇸美国静态住宅ISP`（严格锁 IP）**：手动点选后永久锁定住宅 ISP，故障时不退化，适合绑卡、申诉等高风控操作。
  - **其余纯美国节点（含高倍节点）**：支持随时手动应急切换，确保任何情况下出口均为美国 IP。
- **如何确认当前走的是住宅 ISP 还是普通美国节点**：
  1. **FlClash「实时连接」**：查看 `claude.ai` / `chatgpt.com` / `google.com` 的连接链路，显示 `🇺🇸美国静态住宅ISP` 即住宅 IP，显示 `美国ISP-美国节点自动择优 → 🇺🇸US xx` 即已触发容灾退化。
  2. **终端一行核验**：
     ```bash
     curl -s --http1.1 -x http://127.0.0.1:7890 https://claude.ai/cdn-cgi/trace | grep -E '^(ip|loc|colo)='
     ```

---

<a id="cli-reference"></a>
## 🔧 CLI 校验工具与目录结构

<details>
<summary><strong>点击展开：flclash_ctl.py 子命令速查与目录树（v1.2）</strong></summary>

| 子命令 | 关键参数 | 核心作用 |
| :--- | :--- | :--- |
| `diagnose` | `[--profile-label <name>] [--json]` | 单命令 5 层只读巡检（进程、SQLite 漂移与备份 diff、脚本与未同步规则、清理日志、守护状态） |
| `dry-run` | `--profile <yaml> --script <js>` | Node 干跑覆写脚本，执行 DFS 零环路、悬空引用、占位符与纯美国成员校验 |
| `probe-isp` | `--script <js> [--via-proxy http://127.0.0.1:7890]` | 直接从本地 `0600` 脚本读取配置，测试直连与链式 SOCKS5/HTTP 握手鉴权（不经命令行传密码） |
| `verify-live` | `--proxy http://127.0.0.1:7890 [--script <js>]` | 严格 HTTP 状态码与带宽隔离校验，输出三态结论并在 IP 偏差时自动触发 ASN 对比与 `probe-isp` |
| `install` | `--profile-label <name> --script <js> [--defer-restart]` | WAL 安全备份 → 无损同步 UI 规则 → 强制 `dry-run` 门禁 → 原子写库与重启 FlClash |
| `restore` | `[--persist-dir ~/.config/flclash-persist]` | 从持久化保险箱一键恢复缺失脚本与 `script` 模式绑定 |
| `guard` | `install \| uninstall \| status \| run \| backup \| pause \| resume` | 管理 `~/.config/flclash-persist/` 保险箱与 macOS `LaunchAgent` 自动守护 |

> 兼容提示：`scripts/verify_script.py` 仍完整保留并委托给 `flclash_ctl.py`，原有 `dry-run` / `verify-live` 命令零改动兼容。

示例命令：
```bash
# 1. 一键 5 层全量诊断
python3 scripts/flclash_ctl.py diagnose

# 2. 端到端实测（含自动 ASN 对比与上游 SOCKS5 探针）
python3 scripts/flclash_ctl.py verify-live \
  --proxy http://127.0.0.1:7890 \
  --script "$HOME/Library/Application Support/com.follow.clash/scripts/<script_id>.js"

# 3. 部署持久化保险箱与 macOS LaunchAgent 自动守护
python3 scripts/flclash_ctl.py guard install --profile-label "<你的订阅名>"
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
## 📈 版本演进

| 版本 | 核心里程碑 |
| :--- | :--- |
| **`v1.4`** | 修复 FlClash 真实 SQLite `rules`（`rule_action`/`rule_target`/`disabled_rules`）动态适配并升级 `SYNCED_UI_RULES` 全量声明式双向同步；LaunchAgent 新增监听 `config.yaml` 与 `currentProfileId` 活跃订阅校验，彻底解决 UI 新增规则覆盖脚本配置问题；新增 `guard add-profile`/`remove-profile` 多订阅协同守护与 `diagnose --all` 一键全量体检；修复 `launchd` 极简 `PATH` 找不到 `node`（新增 `FLC-E11` 巡检）并补充 `dry-run` 失败/异常原子回滚；新增通用自建 VPS 链式模板 `resources/vps-us-isp-chain.template.js` 与内置纯标准库单测套件 `tests/test_flclash_ctl.py` |
| **`v1.3`** | 新增 **6 线路跨太平洋端到端双栈择优**（`Hy2` / `HK-IEPL` / `HK-CN2` / `JP` / `TW` / `US`，剔除绕路地区，以 `https://` 真实穿透住宅 ISP 测速，实测冷连降 19%–46%）；升级三级容灾 **`HTTP最优 (1-RTT) → SOCKS5最优 (3-RTT 真实端到端保底) → 纯美节点兜底`** 并预留 `CUSTOM_VPS_TRANSIT` 自建美西 VPS 槽位；补全全部 5 个 Antigravity 易漏域名 + Google 鉴权/账单核心域名并统一改写 `geosite-google`/`geosite-category-ai` 彻底消灭双国分裂；顶部默认加入 QUIC UDP 443 `REJECT` 规则并新增 `FLC-E10` 机场 HTTP 嗅探诊断条目 |
| **`v1.2`** | 新增纯标准库模块化 CLI `scripts/flclash_ctl.py`（`diagnose` / `probe-isp` / `install` / `restore` / `guard`，兼容 `verify_script.py`）；新增独立持久化保险箱 `~/.config/flclash-persist/` 与 macOS `LaunchAgent` 监听（WAL 安全备份、`database.sqlite-wal`、`dry-run` 门禁、无损同步 UI 规则）；`verify-live` 升级三态判定 + 严格 HTTP 状态码 + 自动 `ipinfo.io` ASN/SOCKS5 探针；修复模板 `scoreTransitNode` 正则词边界与灵活策略组匹配；沉淀 `FLC-E01`..`FLC-E09` 标准诊断矩阵 |
| **`v1.1`** | 新增两层自动容灾（`🇺🇸美国ISP-自动容灾` `fallback` → `美国ISP-美国节点自动择优` 纯美国 `url-test`）；收紧 `美国ISP` 手动备选为仅美国节点（含高倍节点，移除 `Proxies`/`JP`/`SG`）；增强 `verify_script.py` 成员纯净度输出；重构中英双语 README 与 MIT `LICENSE` |
| **`v1.0`** | 首个完整版本发布：实现全海外 `url-test` 前置链式拨号、`CUSTOM_TOP_RULES` 自定义高优先级规则、DFS 零环路校验与原子化 SQLite 绑定重启 |

---

## 🤝 安全提示与支持

- 本仓库模板不包含任何个人 IP、账号、密码或订阅链接；请勿将真实凭据写入模板后公开提交。
- 如果这个技能对你有帮助，欢迎点一颗 **Star ⭐** 支持持续迭代！

[![Star History Chart](https://api.star-history.com/svg?repos=CaiJichang212/flclash-us-isp-chain&type=Date)](https://star-history.com/#CaiJichang212/flclash-us-isp-chain&Date)

---

<a id="license"></a>
## 📄 开源协议

本项目基于 [MIT License](./LICENSE) 协议开源。

---

# 推荐
## 1. 亲测用了5年的高性价、稳定可靠机场

BigME网络特性
中国移动入口以及搭配AWSHK以其卓越的网络特性，获得广大用户欢迎，高达2000Mbps快速的连接，最具有性价比的传输速度。

https://1s.bigmeok.me/user#/register?code=oSULdqK5

新用户九折！（复制后到平台兑换）：happy90%
使用该优惠券，用户首次九折优惠！

<img width="1137" height="786" alt="image" src="https://github.com/user-attachments/assets/8ff48962-0196-4d98-a6b4-53174697a697" />

## 美国高质量静态住宅 ISP 代理
年底促销，优惠力度很大，部分低至2.8折。

IPIPGO - 全球代理IP服务商，9000W+纯净IP。业务包含：动态/静态IP、SERP API，爬虫，注册立享7×24小时专业技术支持。

注册地址：https://www.ipipgo.com?inviteLink=RHaxbPfk
