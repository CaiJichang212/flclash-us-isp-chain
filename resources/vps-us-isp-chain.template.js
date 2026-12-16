// FlClash 覆写脚本模板 (v1.4 - 自建 VPS 订阅专用)：HTTP CONNECT + SOCKS5 双栈链式美国静态住宅 ISP
// 适用场景：自建单/多节点 VPS 订阅（如东京 Hy2 + Trojan），通过自建节点前置拨号至美国静态住宅 ISP
// 优势：自建 VPS 通常无机场明文 HTTP 嗅探（规避 FLC-E10），可稳定解锁 1-RTT HTTP CONNECT 低延迟通道
// 使用方法：修改下方 US_ISP_CONFIG 中的 server / port / username / password 后绑定到自建 VPS 订阅。

const US_ISP_CONFIG = {
  name: "🇺🇸美国静态住宅ISP",
  type: "socks5",
  server: "YOUR_ISP_SERVER_IP",
  port: 20001,
  username: "YOUR_USERNAME",
  password: "YOUR_PASSWORD",
  udp: true,
};

const GROUP_US_ISP = "美国ISP";
const GROUP_AUTO_FAILOVER = "🇺🇸美国ISP-自动容灾";
const GROUP_HTTP_OPT = "🇺🇸美国静态住宅ISP-HTTP最优";
const GROUP_SOCKS_OPT = "🇺🇸美国静态住宅ISP-SOCKS5最优";
const GROUP_US_BACKUP_AUTO = "美国ISP-美国节点自动择优";

// 自定义高优先级规则（含 QUIC 屏蔽与 UI 规则声明式同步锚点）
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
  // Google 账号鉴权 / 支付 / 订阅核心（严防美/新/港/日双国分裂）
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
  // Google Antigravity 全量后端与特性开关域名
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
  const existingGroups = Array.isArray(config["proxy-groups"]) ? config["proxy-groups"] : [];
  const baseProxies = (Array.isArray(config.proxies) ? config.proxies : []).filter(
    (p) => p && p.name && !p["dialer-proxy"]
  );
  if (baseProxies.length === 0) {
    throw new Error("自建 VPS 订阅未找到可用前置节点");
  }

  const nodeNames = baseProxies.map((p) => p.name);
  const defaultTransit =
    existingGroups.find((g) => g && g.name === "AUTO")?.name ||
    existingGroups.find((g) => g && g.name === "PROXY")?.name ||
    nodeNames[0];

  // 为每个自建 VPS 前置节点构造 HTTP CONNECT + SOCKS5 双栈链式出口
  const chainedProxies = [];
  const httpNames = [];
  const socksNames = [];

  for (const node of nodeNames) {
    const httpName = `🇺🇸ISP-HTTP-${node}`;
    const socksName = `🇺🇸ISP-SOCKS5-${node}`;
    chainedProxies.push(buildIspProxy(httpName, "http", node));
    chainedProxies.push(buildIspProxy(socksName, "socks5", node));
    httpNames.push(httpName);
    socksNames.push(socksName);
  }

  chainedProxies.push(buildIspProxy(US_ISP_CONFIG.name, US_ISP_CONFIG.type || "socks5", defaultTransit));

  const injectedNames = new Set(chainedProxies.map((p) => p.name));
  config.proxies = baseProxies.filter((p) => !injectedNames.has(p.name)).concat(chainedProxies);

  // 隐藏测速与三级自动容灾组
  const hiddenGroups = [
    {
      name: GROUP_HTTP_OPT,
      type: "url-test",
      url: "https://www.gstatic.com/generate_204",
      interval: 180,
      tolerance: 40,
      lazy: false,
      hidden: true,
      proxies: httpNames,
    },
    {
      name: GROUP_SOCKS_OPT,
      type: "url-test",
      url: "https://www.gstatic.com/generate_204",
      interval: 180,
      tolerance: 40,
      lazy: false,
      hidden: true,
      proxies: socksNames,
    },
    {
      name: GROUP_AUTO_FAILOVER,
      type: "fallback",
      url: "https://www.gstatic.com/generate_204",
      interval: 120,
      timeout: 5000,
      lazy: false,
      hidden: true,
      proxies: [GROUP_HTTP_OPT, GROUP_SOCKS_OPT, US_ISP_CONFIG.name],
    },
  ];

  // 唯一可见的「美国ISP」策略组（严格纯美住宅出口，不混入非美 VPS 节点）
  const usIspGroup = {
    name: GROUP_US_ISP,
    type: "select",
    proxies: [GROUP_AUTO_FAILOVER, GROUP_HTTP_OPT, GROUP_SOCKS_OPT, US_ISP_CONFIG.name],
  };

  const managedNames = new Set([
    GROUP_US_ISP,
    GROUP_AUTO_FAILOVER,
    GROUP_HTTP_OPT,
    GROUP_SOCKS_OPT,
  ]);
  const cleanedGroups = existingGroups
    .filter((g) => g && !managedNames.has(g.name))
    .map((g) => {
      if (g.name === "AI" || g.name === "Google") {
        return {
          ...g,
          proxies: [GROUP_US_ISP].concat((g.proxies || []).filter((x) => x !== GROUP_US_ISP)),
        };
      }
      return g;
    });

  cleanedGroups.push(usIspGroup);
  config["proxy-groups"] = cleanedGroups.concat(hiddenGroups);

  // 合并顶部规则、AI/Google 核心规则与原订阅规则
  const baseRules = (Array.isArray(config.rules) ? config.rules : []).map((r) => {
    if (r === "RULE-SET,geosite-category-ai,AI") return "RULE-SET,geosite-category-ai," + GROUP_US_ISP;
    if (r === "RULE-SET,geosite-google,Google") return "RULE-SET,geosite-google," + GROUP_US_ISP;
    return r;
  });

  const merged = [];
  const seen = new Set();
  for (const r of CUSTOM_TOP_RULES.concat(AI_CORE_RULES, GOOGLE_AI_RULES, baseRules)) {
    if (!seen.has(r)) {
      seen.add(r);
      merged.push(r);
    }
  }
  config.rules = merged;
  return config;
};
