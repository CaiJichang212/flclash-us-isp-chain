"""Dry-run JS override script validation: syntax, cycles, placeholders, dangling refs, US purity."""

import glob
import json
import os
import re
import shutil
import subprocess
from typing import Any, Dict, List, Optional, Tuple

from .env import BUILTIN_TARGETS, parse_js_config

US_NODE_RE = re.compile(r"🇺🇸|美国|(?<![A-Za-z])US(?![A-Za-z])", re.I)


def _find_node_bin() -> str:
    found = shutil.which("node")
    if found:
        return found
    candidates = [
        os.path.expanduser("~/.local/bin/node"),
        "/opt/homebrew/bin/node",
        "/usr/local/bin/node",
    ]
    candidates.extend(sorted(glob.glob(os.path.expanduser("~/.nvm/versions/node/*/bin/node")), reverse=True))
    for cand in candidates:
        if os.path.isfile(cand) and os.access(cand, os.X_OK):
            return cand
    return "node"


def _load_yaml(path: str) -> Dict[str, Any]:
    try:
        import yaml  # type: ignore

        with open(path, "r", encoding="utf-8") as f:
            return yaml.safe_load(f) or {}
    except ImportError:
        # Fallback: parse YAML via ruby (built-in on macOS) or node
        proc = subprocess.run(
            ["ruby", "-ryaml", "-rjson", "-e", "puts JSON.generate(YAML.load_file(ARGV[0]))", path],
            capture_output=True,
            text=True,
        )
        if proc.returncode != 0:
            raise RuntimeError(
                f"PyYAML not installed and ruby YAML fallback failed: {proc.stderr.strip()}"
            )
        return json.loads(proc.stdout)


def _find_cycles(groups: List[Dict[str, Any]], proxies: List[Dict[str, Any]]) -> List[List[str]]:
    graph: Dict[str, List[str]] = {}
    for g in groups:
        graph[g["name"]] = list(g.get("proxies") or [])
    for p in proxies:
        dp = p.get("dialer-proxy")
        if dp:
            graph[p["name"]] = [dp]

    visited = set()
    in_stack = set()
    cycles: List[List[str]] = []

    def dfs(node: str, path: List[str]) -> None:
        visited.add(node)
        in_stack.add(node)
        for nxt in graph.get(node, []):
            if nxt in in_stack:
                cycles.append(path[path.index(nxt) :] + [nxt])
            elif nxt not in visited and nxt in graph:
                dfs(nxt, path + [nxt])
        in_stack.remove(node)

    for name in list(graph.keys()):
        if name not in visited:
            dfs(name, [name])
    return cycles


def run_dry_run(
    profile_path: str,
    script_path: str,
    allow_placeholders: bool = False,
) -> Tuple[bool, Dict[str, Any]]:
    """Run FlClash override script via node and perform full static & structural validation."""
    errors: List[str] = []
    warnings: List[str] = []

    if not os.path.isfile(profile_path):
        return False, {"errors": [f"Profile YAML not found: {profile_path}"], "warnings": []}
    if not os.path.isfile(script_path):
        return False, {"errors": [f"Override script not found: {script_path}"], "warnings": []}

    js_meta = parse_js_config(script_path)
    if js_meta["placeholders_found"] and not allow_placeholders:
        errors.append(
            f"[FLC-E08] Unreplaced placeholders in script: {js_meta['placeholders_found']}"
        )

    cfg = _load_yaml(profile_path)
    node_code = (
        "const fs = require('fs');\n"
        "const cfg = JSON.parse(fs.readFileSync(0, 'utf8'));\n"
        "const script = fs.readFileSync(process.argv[1], 'utf8');\n"
        "const fn = new Function(script + '\\nreturn main;');\n"
        "const out = fn()(cfg);\n"
        "process.stdout.write(JSON.stringify(out));\n"
    )
    proc = subprocess.run(
        [_find_node_bin(), "-e", node_code, script_path],
        input=json.dumps(cfg),
        text=True,
        capture_output=True,
    )
    if proc.stderr.strip():
        warnings.append(f"node stderr: {proc.stderr.strip()}")
    if proc.returncode != 0:
        errors.append(f"[FLC-E08] node execution failed (exit {proc.returncode}): {proc.stderr.strip()}")
        return False, {"errors": errors, "warnings": warnings}

    out = json.loads(proc.stdout)
    groups: List[Dict[str, Any]] = out.get("proxy-groups") or []
    proxies: List[Dict[str, Any]] = out.get("proxies") or []
    rules: List[str] = out.get("rules") or []

    # 1. Cycle check
    cycles = _find_cycles(groups, proxies)
    if cycles:
        errors.append(f"[FLC-E08] ProxyGroup/dialer-proxy cycle detected: {cycles}")

    # 2. Dangling reference check
    known_names = (
        {p["name"] for p in proxies if isinstance(p, dict) and p.get("name")}
        | {g["name"] for g in groups if isinstance(g, dict) and g.get("name")}
        | BUILTIN_TARGETS
    )
    dangling: List[str] = []
    for g in groups:
        for ref in g.get("proxies") or []:
            if ref not in known_names:
                dangling.append(f"group:{g['name']}->{ref}")
    for p in proxies:
        dp = p.get("dialer-proxy")
        if dp and dp not in known_names:
            dangling.append(f"proxy:{p['name']}(dialer-proxy)->{dp}")
    if dangling:
        errors.append(f"[FLC-E08] Dangling references found: {dangling[:10]}")

    # 3. Dynamic group discovery & US-only purity check
    group_us_isp = js_meta["group_us_isp"]
    group_auto_failover = js_meta["group_auto_failover"]
    group_us_backup = js_meta["group_us_backup_auto"]
    isp_name = js_meta["name"]

    group_map = {g["name"]: g for g in groups if isinstance(g, dict) and g.get("name")}
    us_group = group_map.get(group_us_isp)
    if not us_group:
        errors.append(f"[FLC-E08] Target visible group '{group_us_isp}' missing from output")
    else:
        allowed_special = {group_auto_failover, isp_name, group_us_backup}
        non_us = [
            m
            for m in (us_group.get("proxies") or [])
            if m not in allowed_special and not US_NODE_RE.search(m)
        ]
        if non_us:
            errors.append(f"[FLC-E08] Non-US members leaked into '{group_us_isp}': {non_us}")

    chained = [
        {
            "name": p["name"],
            "type": p.get("type"),
            "server": p.get("server"),
            "port": p.get("port"),
            "dialer-proxy": p.get("dialer-proxy"),
        }
        for p in proxies
        if p.get("dialer-proxy")
    ]
    if not chained:
        errors.append("[FLC-E08] No chained ISP proxy (dialer-proxy) found in output")

    hidden_groups = [
        [g["name"], g.get("type"), len(g.get("proxies") or [])]
        for g in groups
        if g.get("hidden")
    ]
    visible_groups = [g["name"] for g in groups if not g.get("hidden")]

    report = {
        "passed": len(errors) == 0,
        "errors": errors,
        "warnings": warnings,
        "group_count": len(groups),
        "proxy_count": len(proxies),
        "chained_nodes": chained,
        "hidden_groups": hidden_groups,
        "target_group": group_us_isp,
        "target_group_members": (us_group.get("proxies") or []) if us_group else [],
        "failover_group": group_auto_failover,
        "failover_members": (group_map[group_auto_failover].get("proxies") or [])
        if group_auto_failover in group_map
        else [],
        "us_backup_group": group_us_backup,
        "us_backup_members": (group_map[group_us_backup].get("proxies") or [])
        if group_us_backup in group_map
        else [],
        "first_visible_groups": visible_groups[:6],
        "top_rules": rules[:6],
    }
    return len(errors) == 0, report


def print_dry_run_report(report: Dict[str, Any]) -> None:
    for w in report.get("warnings") or []:
        print(f"[WARN] {w}")
    if not report.get("passed"):
        for e in report.get("errors") or []:
            print(f"FAIL: {e}")
        return
    print(
        f"PASS: ZERO CYCLES, ZERO DANGLING REFS across {report['group_count']} groups and {report['proxy_count']} proxies."
    )
    print("Chained ISP nodes:", json.dumps(report["chained_nodes"], ensure_ascii=False))
    print("Hidden groups:", json.dumps(report["hidden_groups"], ensure_ascii=False))
    print(
        f"{report['target_group']} members:",
        json.dumps(report["target_group_members"], ensure_ascii=False),
    )
    if report["failover_members"]:
        print(
            f"{report['failover_group']} (fallback):",
            json.dumps(report["failover_members"], ensure_ascii=False),
        )
    if report["us_backup_members"]:
        print(
            f"{report['us_backup_group']} (url-test):",
            json.dumps(report["us_backup_members"], ensure_ascii=False),
        )
    print("First 6 visible groups:", json.dumps(report["first_visible_groups"], ensure_ascii=False))
    print("Top 6 rules:", json.dumps(report["top_rules"], ensure_ascii=False))
