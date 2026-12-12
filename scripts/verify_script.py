#!/usr/bin/env python3
"""Validate a FlClash US ISP chain override script and verify live exit IPs."""

import argparse
import json
import os
import subprocess
import sys

try:
    import yaml
except ImportError:
    yaml = None


def cmd_dry_run(args):
    if yaml is None:
        print("ERROR: PyYAML is required (pip install pyyaml).", file=sys.stderr)
        return 2

    profile_path = os.path.expanduser(args.profile)
    script_path = os.path.expanduser(args.script)

    with open(profile_path, "r", encoding="utf-8") as f:
        cfg = yaml.safe_load(f)

    with open(script_path, "r", encoding="utf-8") as f:
        script_src = f.read()

    runner = (
        script_src
        + '\nconst fs = require("fs");\n'
        + 'const cfg = JSON.parse(fs.readFileSync(0, "utf8"));\n'
        + "console.log(JSON.stringify(main(cfg)));\n"
    )
    res = subprocess.run(
        ["node", "-e", runner],
        input=json.dumps(cfg),
        text=True,
        capture_output=True,
    )
    if res.returncode != 0:
        print("NODE EXECUTION FAILED:", file=sys.stderr)
        print(res.stderr, file=sys.stderr)
        return 1

    out = json.loads(res.stdout)
    groups = {g["name"]: g for g in out.get("proxy-groups", [])}
    proxies = {p["name"]: p for p in out.get("proxies", [])}

    # Full DFS cycle check across proxy-groups and dialer-proxy links
    def check_cycle(node, path):
        if node in path:
            raise ValueError(f"CYCLE DETECTED: {' -> '.join(path + [node])}")
        if node in groups:
            for nxt in groups[node].get("proxies", []):
                check_cycle(nxt, path + [node])
        elif node in proxies and "dialer-proxy" in proxies[node]:
            check_cycle(proxies[node]["dialer-proxy"], path + [node])

    try:
        for gname in groups:
            check_cycle(gname, [])
    except ValueError as err:
        print(f"FAIL: {err}", file=sys.stderr)
        return 1

    visible_groups = [g["name"] for g in out.get("proxy-groups", []) if not g.get("hidden")]
    hidden_groups = [
        (g["name"], g.get("type"), len(g.get("proxies", [])))
        for g in out.get("proxy-groups", [])
        if g.get("hidden")
    ]
    isp_nodes = [
        {
            "name": p["name"],
            "type": p.get("type"),
            "server": p.get("server"),
            "port": p.get("port"),
            "dialer-proxy": p.get("dialer-proxy"),
        }
        for p in out.get("proxies", [])
        if p.get("dialer-proxy")
    ]

    print(f"PASS: ZERO CYCLES across {len(groups)} groups and {len(proxies)} proxies.")
    print("Chained ISP nodes:", json.dumps(isp_nodes, ensure_ascii=False))
    print("Hidden groups:", json.dumps(hidden_groups, ensure_ascii=False))
    if "美国ISP" in groups:
        print("美国ISP members:", json.dumps(groups["美国ISP"].get("proxies", []), ensure_ascii=False))
    for extra in ("🇺🇸美国ISP-自动容灾", "美国ISP-美国节点自动择优"):
        if extra in groups:
            print(
                f"{extra} ({groups[extra].get('type')}):",
                json.dumps(groups[extra].get("proxies", []), ensure_ascii=False),
            )
    print("First 6 visible groups:", json.dumps(visible_groups[:6], ensure_ascii=False))
    print("Top 5 rules:", json.dumps(out.get("rules", [])[:5], ensure_ascii=False))
    return 0


def curl_check(proxy, url, http11=False, timeout=12):
    cmd = ["curl", "-sS", "--max-time", str(timeout), "-x", proxy]
    if http11:
        cmd.append("--http1.1")
    cmd.extend(["-w", "\n__HTTP_CODE__=%{http_code}\n__TIME__=%{time_total}s\n", url])
    res = subprocess.run(cmd, text=True, capture_output=True)
    return res.returncode, res.stdout, res.stderr


def cmd_verify_live(args):
    proxy = args.proxy
    expected_ip = args.expected_ip
    failed = False

    for label, url in [
        ("ChatGPT", "https://chatgpt.com/cdn-cgi/trace"),
        ("Claude", "https://claude.ai/cdn-cgi/trace"),
    ]:
        rc, out, err = curl_check(proxy, url, http11=True)
        if rc != 0:
            print(f"[FAIL] {label}: curl error {rc}: {err.strip()}")
            failed = True
            continue
        kv = {}
        for line in out.splitlines():
            if "=" in line:
                k, v = line.split("=", 1)
                kv[k.strip()] = v.strip()
        ip = kv.get("ip", "unknown")
        loc = kv.get("loc", "unknown")
        colo = kv.get("colo", "unknown")
        elapsed = kv.get("__TIME__", "?")
        ok = (not expected_ip) or (ip == expected_ip)
        status = "PASS" if ok else "WARN"
        if not ok:
            failed = True
        print(f"[{status}] {label}: ip={ip} loc={loc} colo={colo} time={elapsed}")

    for label, url in [
        ("Google", "https://www.google.com/generate_204"),
        ("Gemini", "https://gemini.google.com/"),
    ]:
        rc, out, err = curl_check(proxy, url, http11=False)
        if rc != 0:
            print(f"[FAIL] {label}: curl error {rc}: {err.strip()}")
            failed = True
            continue
        kv = {}
        for line in out.splitlines():
            if line.startswith("__"):
                k, v = line.split("=", 1)
                kv[k.strip()] = v.strip()
        code = kv.get("__HTTP_CODE__", "?")
        elapsed = kv.get("__TIME__", "?")
        print(f"[PASS] {label}: HTTP {code} time={elapsed}")

    rc, out, err = curl_check(proxy, "https://api.ipify.org?format=json", http11=True)
    if rc == 0:
        first_line = out.splitlines()[0] if out.splitlines() else ""
        print(f"[INFO] General traffic (api.ipify.org): {first_line}")
    else:
        print(f"[WARN] General traffic check failed: {err.strip()}")

    return 1 if failed else 0


def main():
    parser = argparse.ArgumentParser(description="Verify FlClash US ISP chain proxy setup.")
    sub = parser.add_subparsers(dest="command", required=True)

    p_dry = sub.add_parser("dry-run", help="Execute JS override script and check for cycles.")
    p_dry.add_argument("--profile", required=True, help="Path to FlClash profile YAML.")
    p_dry.add_argument("--script", required=True, help="Path to FlClash JS override script.")
    p_dry.set_defaults(func=cmd_dry_run)

    p_live = sub.add_parser("verify-live", help="Verify live exit IPs through FlClash proxy.")
    p_live.add_argument("--proxy", default="http://127.0.0.1:7890", help="FlClash mixed proxy URL.")
    p_live.add_argument("--expected-ip", default="", help="Expected static residential exit IP.")
    p_live.set_defaults(func=cmd_verify_live)

    args = parser.parse_args()
    sys.exit(args.func(args))


if __name__ == "__main__":
    main()
