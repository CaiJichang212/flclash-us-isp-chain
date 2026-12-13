// FlClash 覆写脚本模板 (v1.3)：多线路跨太平洋端到端 HTTP CONNECT + SOCKS5 双栈择优 + 美国静态住宅 ISP 链式代理
// 覆盖 ChatGPT / Claude Code / Gemini / Antigravity / Google 全家桶，彻底消灭双国分裂
// 使用方法：修改下方 US_ISP_CONFIG 中的 server / port / username / password 后绑定到订阅。

const US_ISP_CONFIG = {
  name: "🇺🇸美国静态住宅ISP",
  type: "socks5", // 保留原 SOCKS5 兼容入口（确保 flclash_ctl.py 全命令兼容）
  server: "YOUR_ISP_SERVER_IP",
  port: 20001,
  username: "YOUR_USERNAME",
  password: "YOUR_PASSWORD",
  udp: true,
};

// 是否启用多线路端到端 HTTP CONNECT 自动探测与优先容灾（1-RTT 握手优化）
const ENABLE_HTTP_CONNECT_OPTIMIZATION = true;
// 可选：自建美西优化 VPS 中转槽位（留 null 不启用；填入标准 Mihomo proxy 对象即可作为最高优先直通前置）
// 示例：{ name: "🚀自建美西VPS", type: "ss", server: "x.x.x.x", port: 443, cipher: "2022-blake3-aes-128-gcm", password: "..." }
const CUSTOM_VPS_TRANSIT = null;

// 界面可见的唯一新策略组名称
const GROUP_US_ISP = "美国ISP";
// 界面隐藏的三级自动容灾组名称（HTTP最优 -> SOCKS5最优 -> 纯美国节点兜底）
const GROUP_AUTO_FAILOVER = "🇺🇸美国ISP-自动容灾";
// 端到端真实测速的 HTTP / SOCKS5 链式择优组（在「美国ISP」内可见卡片，顶部标签栏隐藏）
const GROUP_HTTP_OPT = "🇺🇸美国静态住宅ISP-HTTP最优";
const GROUP_SOCKS_OPT = "🇺🇸美国静态住宅ISP-SOCKS5最优";
// 界面隐藏的纯美国节点自动择优组（含高倍美国节点）
const GROUP_US_BACKUP_AUTO = "美国ISP-美国节点自动择优";
// 界面隐藏的综合海外前置组名称（用于兼容原单节点 dialer-proxy）
const GROUP_TRANSIT_HIDDEN = "美国ISP-前置自动择优";
// 前置组模式："url-test"（推荐）或 "fallback"
const TRANSIT_MODE = "url-test";
// 是否启用自动容灾（设为 false 则仅保留手动切换）
const ENABLE_US_AUTO_FAILOVER = true;
// 是否同时将 Google 全家桶（Google 策略组 + Auth/Billing + Gemini/Antigravity）统一路由到美国 ISP
const INCLUDE_GOOGLE_SUITE = true;

// 过滤机场订阅中的非代理信息节点与流媒体低倍节点
const INFO_NODE_RE = /剩余流量|距离下次重置|套餐到期|过期时间|官网|客服|支持AI|EMBY|邀请/i;
// 严格匹配各跨太平洋方向节点（词边界防误匹配）
const US_NODE_RE = /🇺🇸|美国|(?<![A-Za-z])US(?![A-Za-z])/i;
const HK_PREMIUM_RE = /(?:🇭🇰|(?<![A-Za-z])HK(?![A-Za-z])|香港).*(?:IEPL|CN2)/i;
const HK_NODE_RE = /🇭🇰|(?<![A-Za-z])HK(?![A-Za-z])|香港/i;
const JP_NODE_RE = /🇯🇵|(?<![A-Za-z])JP(?![A-Za-z])|日本/i;
const TW_NODE_RE = /🇹🇼|(?<![A-Za-z])TW(?![A-Za-z])|台湾/i;

// 按协议与跨太平洋方向拆分 6 组独立前置池（自动剔除 SG/MY/ID/TH/IN/TR/欧/韩等绕路地区）
const TRANSIT_TIERS = [
  { id: "Hy2", match: (p) => p.type === "hysteria2" && (HK_NODE_RE.test(p.name) || US_NODE_RE.test(p.name)) },
  { id: "HK-IEPL", match: (p) => p.type !== "hysteria2" && /(?:🇭🇰|(?<![A-Za-z])HK(?![A-Za-z])|香港).*IEPL/i.test(p.name) },
  { id: "HK-CN2", match: (p) => p.type !== "hysteria2" && /(?:🇭🇰|(?<![A-Za-z])HK(?![A-Za-z])|香港).*CN2/i.test(p.name) },
  { id: "JP", match: (p) => JP_NODE_RE.test(p.name) },
  { id: "TW", match: (p) => TW_NODE_RE.test(p.name) },
  { id: "US", match: (p) => p.type !== "hysteria2" && US_NODE_RE.test(p.name) },
];

// 自定义高优先级规则（含 QUIC 屏蔽规则与 UI 全局规则同步锚点）
// 说明：屏蔽 UDP 443 (QUIC) 可消除链式代理 UDP 丢包假死，并防止启用 HTTP 出站时 UDP 回落泄漏
const CUSTOM_TOP_RULES = [
  "AND,((DST-PORT,443),(NETWORK,UDP)),REJECT",
  // BEGIN:SYNCED_UI_RULES
  // END:SYNCED_UI_RULES
];

const AI_CORE_RULES = [
  // Anthropic / Claude / Claude Code
  "DOMAIN-SUFFIX,anthropic.com," + GROUP_US_ISP,
  "DOMAIN-SUFFIX,claude.ai," + GROUP_US_ISP,
  "DOMAIN-SUFFIX,claude.com," + GROUP_US_ISP,
  "DOMAIN-SUFFIX,clau.de," + GROUP_US_ISP,
  "DOMAIN-SUFFIX,claudeusercontent.com," + GROUP_US_ISP,
  "DOMAIN-SUFFIX,claudemcpcontent.com," + GROUP_US_ISP,
  "DOMAIN-SUFFIX,claudemcpclient.com," + GROUP_US_ISP,
  "DOMAIN,servd-anthropic-website.b-cdn.net," + GROUP_US_ISP,
  // OpenAI / ChatGPT / Codex
  "DOMAIN-SUFFIX,openai.com," + GROUP_US_ISP,
  "DOMAIN-SUFFIX,chatgpt.com," + GROUP_US_ISP,
  "DOMAIN-SUFFIX,chatgpt.site," + GROUP_US_ISP,
  "DOMAIN-SUFFIX,chat.com," + GROUP_US_ISP,
  "DOMAIN-SUFFIX,oaistatic.com," + GROUP_US_ISP,
  "DOMAIN-SUFFIX,oaistatsig.com," + GROUP_US_ISP,
  "DOMAIN-SUFFIX,oaiusercontent.com," + GROUP_US_ISP,
  "DOMAIN-SUFFIX,sora.com," + GROUP_US_ISP,
  "DOMAIN-SUFFIX,ai.com," + GROUP_US_ISP,
  "DOMAIN-SUFFIX,openai.com.cdn.cloudflare.net," + GROUP_US_ISP,
  "DOMAIN,chatgpt.livekit.cloud," + GROUP_US_ISP,
  "DOMAIN,o33249.ingest.sentry.io," + GROUP_US_ISP,
  "DOMAIN,openai.qualtrics.com," + GROUP_US_ISP,
];

const GOOGLE_AI_RULES = [
  // Google 账号鉴权 / 支付 / 订阅核心（严防美/新/港双国分裂）
  "DOMAIN-SUFFIX,accounts.google.com," + GROUP_US_ISP,
  "DOMAIN-SUFFIX,oauth2.googleapis.com," + GROUP_US_ISP,
  "DOMAIN-SUFFIX,payments.google.com," + GROUP_US_ISP,
  "DOMAIN-SUFFIX,one.google.com," + GROUP_US_ISP,
  "DOMAIN-SUFFIX,myaccount.google.com," + GROUP_US_ISP,
  "DOMAIN-SUFFIX,policies.google.com," + GROUP_US_ISP,
  "DOMAIN-SUFFIX,clients6.google.com," + GROUP_US_ISP,
  // Google AI / Gemini / AI Studio / DeepMind / Labs / NotebookLM / Jules
  "DOMAIN-SUFFIX,gemini.google.com," + GROUP_US_ISP,
  "DOMAIN-SUFFIX,aistudio.google.com," + GROUP_US_ISP,
  "DOMAIN-SUFFIX,makersuite.google.com," + GROUP_US_ISP,
  "DOMAIN-SUFFIX,generativelanguage.googleapis.com," + GROUP_US_ISP,
  "DOMAIN-SUFFIX,alkalimakersuite-pa.clients6.google.com," + GROUP_US_ISP,
  "DOMAIN-SUFFIX,geller-pa.googleapis.com," + GROUP_US_ISP,
  "DOMAIN-SUFFIX,proactivebackend-pa.googleapis.com," + GROUP_US_ISP,
  "DOMAIN-SUFFIX,ai.google.dev," + GROUP_US_ISP,
  "DOMAIN-SUFFIX,deepmind.com," + GROUP_US_ISP,
  "DOMAIN-SUFFIX,deepmind.google," + GROUP_US_ISP,
  "DOMAIN-SUFFIX,labs.google," + GROUP_US_ISP,
  "DOMAIN-SUFFIX,notebooklm.google," + GROUP_US_ISP,
  "DOMAIN-SUFFIX,notebooklm.google.com," + GROUP_US_ISP,
  "DOMAIN-SUFFIX,jules.google.com," + GROUP_US_ISP,
  // Google Antigravity 全量后端与特性开关域名（含 sandbox / cloudaicompanion / unleash / aiplatform）
  "DOMAIN-SUFFIX,antigravity.google," + GROUP_US_ISP,
  "DOMAIN-SUFFIX,antigravity.googleapis.com," + GROUP_US_ISP,
  "DOMAIN-SUFFIX,antigravity-pa.googleapis.com," + GROUP_US_ISP,
  "DOMAIN-SUFFIX,antigravity-unleash.goog," + GROUP_US_ISP,
  "DOMAIN-SUFFIX,cloudcode-pa.googleapis.com," + GROUP_US_ISP,
  "DOMAIN-SUFFIX,daily-cloudcode-pa.googleapis.com," + GROUP_US_ISP,
  "DOMAIN-SUFFIX,daily-cloudcode-pa.sandbox.googleapis.com," + GROUP_US_ISP,
  "DOMAIN-SUFFIX,cloudaicompanion.googleapis.com," + GROUP_US_ISP,
  "DOMAIN-SUFFIX,aiplatform.googleapis.com," + GROUP_US_ISP,
];

const isOptimalTransPacificTransit = (name) =>
  HK_NODE_RE.test(name) || JP_NODE_RE.test(name) || TW_NODE_RE.test(name) || US_NODE_RE.test(name);

const scoreTransitNode = (name) => {
  const isHighMult = /高倍|3x|4\.5x|2x/i.test(name);
  if (HK_PREMIUM_RE.test(name)) return 10;
  if (JP_NODE_RE.test(name) && isHighMult) return 20;
  if (JP_NODE_RE.test(name)) return 25;
  if (HK_NODE_RE.test(name)) return 30;
  if (TW_NODE_RE.test(name) && /IEPL/i.test(name)) return 40;
  if (TW_NODE_RE.test(name)) return 45;
  if (US_NODE_RE.test(name) && !isHighMult) return 50;
  if (US_NODE_RE.test(name)) return 55;
  return 100;
};

const buildIspProxy = (name, type, dialerProxy) => {
  const node = {
    name,
    type,
    server: US_ISP_CONFIG.server,
    port: US_ISP_CONFIG.port,
    username: US_ISP_CONFIG.username,
    password: US_ISP_CONFIG.password,
    "dialer-proxy": dialerProxy,
  };
  if (type === "socks5") {
    node.udp = Boolean(US_ISP_CONFIG.udp);
  }
  return node;
};

const main = (config) => {
  const rawProxies = Array.isArray(config.proxies) ? config.proxies.slice() : [];
  const generatedProxyPrefix = /^🇺🇸ISP-(?:HTTP|SOCKS5)-/;
  const baseProxies = rawProxies.filter(
    (p) =>
      p &&
      p.name &&
      p.name !== US_ISP_CONFIG.name &&
      !generatedProxyPrefix.test(p.name) &&
      (!CUSTOM_VPS_TRANSIT || p.name !== CUSTOM_VPS_TRANSIT.name)
  );

  const realProxyObjs = baseProxies.filter((p) => !INFO_NODE_RE.test(p.name));
  const realNodes = realProxyObjs.map((p) => p.name);

  if (realNodes.length === 0) {
    throw new Error("未在订阅中找到可用的海外前置节点");
  }

  const optimalCandidates = realNodes.filter((n) => isOptimalTransPacificTransit(n));
  const transitPool = (optimalCandidates.length > 0 ? optimalCandidates : realNodes)
    .slice()
    .sort((a, b) => scoreTransitNode(a) - scoreTransitNode(b));
  const usOnlyNodes = realNodes
    .filter((n) => US_NODE_RE.test(n))
    .sort((a, b) => scoreTransitNode(a) - scoreTransitNode(b));

  const injectedProxies = [];
  const injectedHiddenGroups = [];
  const generatedGroupNames = new Set([
    GROUP_US_ISP,
    GROUP_AUTO_FAILOVER,
    GROUP_HTTP_OPT,
    GROUP_SOCKS_OPT,
    GROUP_US_BACKUP_AUTO,
    GROUP_TRANSIT_HIDDEN,
  ]);

  // 1. 保留原单节点兼容入口（🇺🇸美国静态住宅ISP，SOCKS5）与综合前置池
  injectedProxies.push(buildIspProxy(US_ISP_CONFIG.name, US_ISP_CONFIG.type, GROUP_TRANSIT_HIDDEN));
  const legacyTransitGroup = {
    name: GROUP_TRANSIT_HIDDEN,
    type: TRANSIT_MODE,
    hidden: true,
    url: "http://www.gstatic.com/generate_204",
    interval: 180,
    timeout: 3000,
    lazy: false,
    proxies: transitPool,
  };
  if (TRANSIT_MODE === "url-test") {
    legacyTransitGroup.tolerance = 30;
  }
  injectedHiddenGroups.push(legacyTransitGroup);

  // 2. 分层前置通道 + 端到端 HTTP CONNECT / SOCKS5 真实测速链
  const httpChainNames = [];
  const socksChainNames = [];

  if (CUSTOM_VPS_TRANSIT && CUSTOM_VPS_TRANSIT.name) {
    injectedProxies.push(CUSTOM_VPS_TRANSIT);
    if (ENABLE_HTTP_CONNECT_OPTIMIZATION) {
      const hName = "🇺🇸ISP-HTTP-VPS";
      injectedProxies.push(buildIspProxy(hName, "http", CUSTOM_VPS_TRANSIT.name));
      httpChainNames.push(hName);
    }
    const sName = "🇺🇸ISP-SOCKS5-VPS";
    injectedProxies.push(buildIspProxy(sName, "socks5", CUSTOM_VPS_TRANSIT.name));
    socksChainNames.push(sName);
  }

  for (const tier of TRANSIT_TIERS) {
    const tierNodes = realProxyObjs
      .filter((p) => tier.match(p))
      .map((p) => p.name)
      .sort((a, b) => scoreTransitNode(a) - scoreTransitNode(b));
    if (tierNodes.length === 0) continue;

    const tierGroupName = "美国ISP-前置-" + tier.id;
    generatedGroupNames.add(tierGroupName);
    injectedHiddenGroups.push({
      name: tierGroupName,
      type: "url-test",
      hidden: true,
      url: "http://www.gstatic.com/generate_204",
      interval: 180,
      timeout: 3000,
      tolerance: 25,
      lazy: false,
      proxies: tierNodes,
    });

    if (ENABLE_HTTP_CONNECT_OPTIMIZATION) {
      const hName = "🇺🇸ISP-HTTP-" + tier.id;
      injectedProxies.push(buildIspProxy(hName, "http", tierGroupName));
      httpChainNames.push(hName);
    }
    const sName = "🇺🇸ISP-SOCKS5-" + tier.id;
    injectedProxies.push(buildIspProxy(sName, "socks5", tierGroupName));
    socksChainNames.push(sName);
  }

  config.proxies = baseProxies.concat(injectedProxies);

  // 3. 端到端真实测速组（探测 https://www.gstatic.com/generate_204，强制穿透住宅 ISP 测真实总 RTT）
  const hasHttpOpt = ENABLE_HTTP_CONNECT_OPTIMIZATION && httpChainNames.length > 0;
  const hasSocksOpt = socksChainNames.length > 0;

  if (hasHttpOpt) {
    injectedHiddenGroups.unshift({
      name: GROUP_HTTP_OPT,
      type: "url-test",
      hidden: true,
      url: "https://www.gstatic.com/generate_204",
      interval: 180,
      timeout: 4000,
      tolerance: 25,
      lazy: false,
      proxies: httpChainNames,
    });
  }
  if (hasSocksOpt) {
    injectedHiddenGroups.unshift({
      name: GROUP_SOCKS_OPT,
      type: "url-test",
      hidden: true,
      url: "https://www.gstatic.com/generate_204",
      interval: 180,
      timeout: 5000,
      tolerance: 25,
      lazy: false,
      proxies: socksChainNames,
    });
  }

  // 4. 三级自动容灾组：HTTP最优 (1-RTT) -> SOCKS5最优 (3-RTT 真实端到端保底) -> 纯美国节点兜底
  const usIspManualList = [];
  if (ENABLE_US_AUTO_FAILOVER && usOnlyNodes.length > 0) {
    injectedHiddenGroups.unshift({
      name: GROUP_US_BACKUP_AUTO,
      type: "url-test",
      hidden: true,
      url: "http://www.gstatic.com/generate_204",
      interval: 300,
      timeout: 3000,
      tolerance: 50,
      lazy: false,
      proxies: usOnlyNodes,
    });

    const failoverMembers = [];
    if (hasHttpOpt) failoverMembers.push(GROUP_HTTP_OPT);
    failoverMembers.push(hasSocksOpt ? GROUP_SOCKS_OPT : US_ISP_CONFIG.name);
    failoverMembers.push(GROUP_US_BACKUP_AUTO);

    injectedHiddenGroups.unshift({
      name: GROUP_AUTO_FAILOVER,
      type: "fallback",
      hidden: true,
      url: "https://www.gstatic.com/generate_204",
      interval: 120,
      timeout: 5000,
      lazy: false,
      proxies: failoverMembers,
    });

    usIspManualList.push(GROUP_AUTO_FAILOVER);
  } else if (ENABLE_US_AUTO_FAILOVER && usOnlyNodes.length === 0 && typeof console !== "undefined") {
    console.warn("[flclash-us-isp-chain] No US subscription nodes matched US_NODE_RE; auto-failover group skipped.");
  }

  if (hasHttpOpt) usIspManualList.push(GROUP_HTTP_OPT);
  if (hasSocksOpt) usIspManualList.push(GROUP_SOCKS_OPT);
  usIspManualList.push(US_ISP_CONFIG.name, ...usOnlyNodes);

  // 5. 唯一可见新策略组「美国ISP」（严禁反向引用 AI/Google，防止 ProxyGroup 循环引用报错）
  const usIspGroup = {
    name: GROUP_US_ISP,
    type: "select",
    proxies: usIspManualList,
  };

  const existingGroups = Array.isArray(config["proxy-groups"]) ? config["proxy-groups"].slice() : [];
  const AI_GROUP_RE = /^(?:🤖\s*)?(?:AI|OpenAI|ChatGPT)$/i;
  const GOOGLE_GROUP_RE = /^(?:🇬🇧\s*|🇺🇸\s*|🔎\s*)?Google$/i;
  const updatedGroups = existingGroups
    .filter((g) => g && !generatedGroupNames.has(g.name) && !/^美国ISP-前置-/.test(g.name))
    .map((g) => {
      if ((INCLUDE_GOOGLE_SUITE && GOOGLE_GROUP_RE.test(g.name)) || AI_GROUP_RE.test(g.name)) {
        const list = Array.isArray(g.proxies)
          ? g.proxies.filter((n) => n !== GROUP_US_ISP && n !== US_ISP_CONFIG.name)
          : [];
        return Object.assign({}, g, { proxies: [GROUP_US_ISP, US_ISP_CONFIG.name].concat(list) });
      }
      return g;
    });

  const proxiesIdx = updatedGroups.findIndex((g) => g.name === "Proxies");
  const insertPos = proxiesIdx >= 0 ? proxiesIdx + 1 : 0;
  updatedGroups.splice(insertPos, 0, usIspGroup, ...injectedHiddenGroups);
  config["proxy-groups"] = updatedGroups;

  // 6. 在规则顶部插入自定义规则、QUIC 屏蔽、Google Auth/Billing 与 AI/Antigravity 全量分流规则
  // 同时将订阅中的 geosite-google / geosite-category-ai 直接指向「美国ISP」，彻底消灭双国分裂
  // （geosite-youtube 仍保留在原 YouTube 分组，不消耗住宅 ISP 视频大流量）
  const topRules = CUSTOM_TOP_RULES.concat(
    INCLUDE_GOOGLE_SUITE ? AI_CORE_RULES.concat(GOOGLE_AI_RULES) : AI_CORE_RULES
  );
  const existingRules = Array.isArray(config.rules)
    ? config.rules.map((r) => {
        if (typeof r !== "string") return r;
        if (INCLUDE_GOOGLE_SUITE && /^RULE-SET,geosite-google,Google$/i.test(r.trim())) {
          return "RULE-SET,geosite-google," + GROUP_US_ISP;
        }
        if (/^RULE-SET,geosite-category-ai,AI$/i.test(r.trim())) {
          return "RULE-SET,geosite-category-ai," + GROUP_US_ISP;
        }
        return r;
      })
    : [];
  const ruleSet = new Set(topRules);
  config.rules = topRules.concat(existingRules.filter((r) => !ruleSet.has(r)));

  return config;
};
