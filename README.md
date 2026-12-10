# FlClash 美国静态住宅 ISP 链式代理技能 (`flclash-us-isp-chain`)

一个面向 **FlClash（Clash Meta / Mihomo）** 的自动化配置技能，帮助你把**现有海外机场节点**与**美国静态住宅 ISP** 串成「链式代理」，实现**低延迟、干净 IP、防降智/封号**地使用 ChatGPT、Claude Code、Gemini、Antigravity 与 Google 全家桶。

---

## 一、这个技能能解决什么问题？

1. **绕过直连拒绝**：很多美国静态住宅 ISP 会拒绝中国大陆 IP 直连认证，通过海外节点中转（`dialer-proxy`）即可秒通。
2. **自动选最快中转**：后台隐藏的 `url-test` 组会自动从机场海外节点里挑延迟最低、最稳定的节点做跳板，不用手动折腾。
3. **极简界面、互不干扰**：FlClash 代理页只新增 **1 个可见分组「美国ISP」**；ChatGPT / Claude / Gemini / Antigravity / Google 走美国住宅 IP，YouTube 和普通外网仍走机场原节点，国内网站直连，不浪费住宅流量。
4. **更新订阅不丢配置**：通过 FlClash 覆写脚本动态注入，以后更新机场订阅会自动保留链式代理配置。
5. **自动防错校验**：内置脚本干跑与策略组环路检测，避免配置出错导致断网。

---

## 二、配置前的准备工作

开始前，请先确认已准备好以下 4 项：

### 1. 预装应用与环境
- **FlClash**（推荐 v0.9 及以上版本，macOS / Windows / Linux 均可）
- **支持 Agent Skills 的 AI 工具**：如 Antigravity、Claude Code、Codex 等
- **校验工具（推荐）**：`Node.js` 与 `Python 3`（用于执行 `verify_script.py` 干跑防环路检测；macOS 通常已自带 Python 3）

### 2. 一份可用的机场订阅
- 已在 FlClash 中导入并能正常联网的海外订阅（包含新加坡 / 日本 / 香港 / 美国等海外节点）。
- FlClash 处于 **规则模式（Rule）**。

### 3. 一条美国静态住宅 ISP 代理
购买后请提前记录好以下信息：
- **服务器地址与端口**：例如 `1.2.3.4:20002`
- **认证账号与密码**：例如 `username` / `password`
- **协议类型**：`SOCKS5`（推荐，支持 UDP）或 `HTTP`
- **后台设置检查**：确认订单已生效，且**未开启仅限本机 IP 的白名单限制**（因为链式代理是通过机场海外节点去连 ISP 的）。

---

## 三、安装与使用（3 步完成）

### 第 1 步：安装技能
将整个 `flclash-us-isp-chain` 文件夹复制到全局技能目录：

```text
~/.agents/skills/flclash-us-isp-chain/
├── README.md
├── SKILL.md
├── resources/
│   └── us-isp-chain.template.js
└── scripts/
    └── verify_script.py
```

### 第 2 步：一句话让 AI 自动配置
打开 Antigravity / Claude Code 等工具，直接发送类似下面的指令（把尖括号内容换成你自己的）：

> 请使用 `flclash-us-isp-chain` 技能，帮我把 FlClash 的 `<你的订阅名>` 配置为海外前置 + 美国静态住宅 ISP 链式代理：  
> 地址 `<IP:端口>`，账号密码 `<账号|密码>`，协议 `SOCKS5`，分组取名「美国ISP」，让 ChatGPT、Claude Code、Gemini、Antigravity 和 Google 都走美国ISP。

AI 会自动完成：探测配置 → 生成覆写脚本 → 检测零循环 → 备份数据库并快速重启 FlClash（约 2~5 秒）→ 实测出口 IP。

### 第 3 步：确认生效
1. 打开 FlClash **仪表盘 → 服务状态** 刷新，看到 ChatGPT / Claude / Gemini / Google 的出站 IP 显示为你的美国静态住宅 IP 即成功。
2. **终端使用 Claude Code 提示**：建议开启 FlClash 的 **虚拟网卡（TUN）**；如果只开系统代理，请在终端设置：
   ```bash
   export http_proxy=http://127.0.0.1:7890 https_proxy=http://127.0.0.1:7890
   ```

---

## 四、日常怎么用？

- **平时只看前两个分组**：
  - **`Proxies`**：管 YouTube、GitHub、Telegram 等日常海外流量。
  - **`美国ISP`**：管 ChatGPT、Claude Code、Gemini、Antigravity、Google（默认已选中 `🇺🇸美国静态住宅ISP`）。
- **ISP 临时故障怎么办**：在「美国ISP」分组里直接点选 `Proxies` 或其他备用节点，一键切换兜底，无需改代码。
- **更换 ISP 账密怎么办**：修改 FlClash 覆写脚本顶部 `US_ISP_CONFIG` 里的 IP / 端口 / 账密后，重新加载订阅即可。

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
