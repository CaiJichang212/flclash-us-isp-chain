// FlClash 覆写脚本模板：海外前置自动择优 (url-test) + 美国静态住宅 ISP 链式代理
// 使用方法：修改下方 US_ISP_CONFIG 中的 server / port / username / password 后绑定到订阅。

const US_ISP_CONFIG = {
  name: "🇺🇸美国静态住宅ISP",
  type: "socks5", // 支持 "socks5" 或 "http"
  server: "YOUR_ISP_SERVER_IP",
  port: 20002,
  username: "YOUR_USERNAME",
  password: "YOUR_PASSWORD",
  udp: true,
};

// 界面可见的唯一新策略组名称
const GROUP_US_ISP = "美国ISP";
// 界面隐藏的自动容灾组名称（住宅 ISP 优先，失效自动退化到纯美国节点）
const GROUP_AUTO_FAILOVER = "🇺🇸美国ISP-自动容灾";
// 界面隐藏的纯美国节点自动择优组（含高倍美国节点）
const GROUP_US_BACKUP_AUTO = "美国ISP-美国节点自动择优";
// 界面隐藏的海外前置组名称（用于 dialer-proxy）
const GROUP_TRANSIT_HIDDEN = "美国ISP-前置自动择优";
// 前置组模式："url-test"（自动选延迟最低且稳定，推荐）或 "fallback"（固定优先级故障转移）
const TRANSIT_MODE = "url-test";
// 是否启用“住宅 ISP -> 仅美国节点”自动容灾（设为 false 则仅保留手动切换）
const ENABLE_US_AUTO_FAILOVER = true;
// 是否同时将 Google 全家桶（Google 策略组 + Gemini/Antigravity）路由到美国 ISP
const INCLUDE_GOOGLE_SUITE = true;

// 过滤机场订阅中的非代理信息节点与流媒体低倍节点
const INFO_NODE_RE = /剩余流量|距离下次重置|套餐到期|过期时间|官网|客服|支持AI|EMBY|邀请/i;
// 严格匹配美国节点（含高倍美国节点，排除包含 us 子串的无关词）
const US_NODE_RE = /🇺🇸|美国|(?<![A-Za-z])US(?![A-Za-z])/i;

// 自定义高优先级规则（例如直连 IP/域名）。注意：启用 script 覆写时，FlClash UI「编辑全局规则」可能不会合并进最终 config.yaml，建议写在此处
const CUSTOM_TOP_RULES = [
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
  // Google AI / Gemini / AI Studio / Antigravity / DeepMind / Labs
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
  "DOMAIN-SUFFIX,antigravity.google," + GROUP_US_ISP,
  "DOMAIN-SUFFIX,antigravity-pa.googleapis.com," + GROUP_US_ISP,
  "DOMAIN-SUFFIX,cloudcode-pa.googleapis.com," + GROUP_US_ISP,
  "DOMAIN-SUFFIX,daily-cloudcode-pa.googleapis.com," + GROUP_US_ISP,
];

const scoreTransitNode = (name) => {
  const isHighMult = /高倍|3x|2x/i.test(name);
  if (US_NODE_RE.test(name) && !isHighMult) return 10;
  if (/🇯🇵|(?<![A-Za-z])JP(?![A-Za-z])|日本/i.test(name) && !isHighMult) return 20;
  if (/🇸🇬|(?<![A-Za-z])SG(?![A-Za-z])|新加坡/i.test(name) && !isHighMult) return 30;
  if (/🇹🇼|(?<![A-Za-z])TW(?![A-Za-z])|台湾|🇲🇾|(?<![A-Za-z])MY(?![A-Za-z])|马来/i.test(name) && !isHighMult) return 40;
  if (US_NODE_RE.test(name)) return 50;
  if (/🇯🇵|(?<![A-Za-z])JP(?![A-Za-z])|日本/i.test(name)) return 60;
  if (/🇸🇬.*IEPL|(?<![A-Za-z])SG.*IEPL/i.test(name)) return 70;
  if (/🇸🇬|(?<![A-Za-z])SG(?![A-Za-z])|新加坡/i.test(name)) return 80;
  if (/🇭🇰|(?<![A-Za-z])HK(?![A-Za-z])|香港/i.test(name)) return 90;
  return 100;
};

const main = (config) => {
  const proxies = Array.isArray(config.proxies) ? config.proxies.slice() : [];
  const realNodes = proxies
    .map((p) => p && p.name)
    .filter((n) => n && n !== US_ISP_CONFIG.name && !INFO_NODE_RE.test(n));

  if (realNodes.length === 0) {
    throw new Error("未在订阅中找到可用的海外前置节点");
  }

  const sortedTransitNodes = realNodes.slice().sort((a, b) => scoreTransitNode(a) - scoreTransitNode(b));
  const usOnlyNodes = sortedTransitNodes.filter((n) => US_NODE_RE.test(n));

  // 1. 注入美国静态住宅 ISP 节点（通过隐藏海外前置组链式拨号）
  const ispProxy = {
    name: US_ISP_CONFIG.name,
    type: US_ISP_CONFIG.type,
    server: US_ISP_CONFIG.server,
    port: US_ISP_CONFIG.port,
    username: US_ISP_CONFIG.username,
    password: US_ISP_CONFIG.password,
    "dialer-proxy": GROUP_TRANSIT_HIDDEN,
  };
  if (US_ISP_CONFIG.type === "socks5") {
    ispProxy.udp = Boolean(US_ISP_CONFIG.udp);
  }
  config.proxies = proxies.filter((p) => p && p.name !== US_ISP_CONFIG.name).concat([ispProxy]);

  // 2. 隐藏的海外前置自动择优 / 故障转移组
  const hiddenTransitGroup = {
    name: GROUP_TRANSIT_HIDDEN,
    type: TRANSIT_MODE,
    hidden: true,
    url: "http://www.gstatic.com/generate_204",
    interval: 300,
    timeout: 3000,
    lazy: false,
    proxies: sortedTransitNodes,
  };
  if (TRANSIT_MODE === "url-test") {
    hiddenTransitGroup.tolerance = 80;
  }

  // 3. 隐藏的纯美国节点自动择优组（含高倍美国节点）+ 隐藏的自动容灾组（fallback）
  const injectedHiddenGroups = [hiddenTransitGroup];
  const usIspProxies = [];
  if (ENABLE_US_AUTO_FAILOVER && usOnlyNodes.length > 0) {
    const hiddenUsBackupGroup = {
      name: GROUP_US_BACKUP_AUTO,
      type: "url-test",
      hidden: true,
      url: "http://www.gstatic.com/generate_204",
      interval: 300,
      timeout: 3000,
      tolerance: 80,
      lazy: false,
      proxies: usOnlyNodes,
    };
    const hiddenAutoFailoverGroup = {
      name: GROUP_AUTO_FAILOVER,
      type: "fallback",
      hidden: true,
      url: "http://www.gstatic.com/generate_204",
      interval: 180,
      timeout: 5000,
      lazy: false,
      proxies: [US_ISP_CONFIG.name, GROUP_US_BACKUP_AUTO],
    };
    usIspProxies.push(GROUP_AUTO_FAILOVER, US_ISP_CONFIG.name, ...usOnlyNodes);
    injectedHiddenGroups.unshift(hiddenAutoFailoverGroup, hiddenUsBackupGroup);
  } else {
    if (ENABLE_US_AUTO_FAILOVER && usOnlyNodes.length === 0 && typeof console !== "undefined") {
      console.warn("[flclash-us-isp-chain] No US subscription nodes matched US_NODE_RE; auto-failover group skipped.");
    }
    usIspProxies.push(US_ISP_CONFIG.name, ...usOnlyNodes);
  }

  const existingGroups = Array.isArray(config["proxy-groups"]) ? config["proxy-groups"].slice() : [];

  // 4. 唯一可见新策略组（严禁反向引用 AI/Google，防止 ProxyGroup 循环引用报错）
  const usIspGroup = {
    name: GROUP_US_ISP,
    type: "select",
    proxies: usIspProxies,
  };

  const customNames = new Set([
    GROUP_US_ISP,
    GROUP_AUTO_FAILOVER,
    GROUP_US_BACKUP_AUTO,
    GROUP_TRANSIT_HIDDEN,
  ]);
  const AI_GROUP_RE = /^(?:🤖\s*)?(?:AI|OpenAI|ChatGPT)$/i;
  const GOOGLE_GROUP_RE = /^(?:🇬🇧\s*|🇺🇸\s*|🔎\s*)?Google$/i;
  const updatedGroups = existingGroups
    .filter((g) => g && !customNames.has(g.name))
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

  // 4. 在规则最顶部插入自定义规则与专属分流规则（YouTube 仍保留在原分组，不消耗住宅 ISP 带宽）
  const topRules = CUSTOM_TOP_RULES.concat(
    INCLUDE_GOOGLE_SUITE ? AI_CORE_RULES.concat(GOOGLE_AI_RULES) : AI_CORE_RULES
  );
  const existingRules = Array.isArray(config.rules) ? config.rules.slice() : [];
  const ruleSet = new Set(topRules);
  config.rules = topRules.concat(existingRules.filter((r) => !ruleSet.has(r)));

  return config;
};
