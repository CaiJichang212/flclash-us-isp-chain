"""End-to-end live verification with 3-state verdict, ASN check, and automatic ISP probe."""

import json
import subprocess
from typing import Any, Dict, List, Optional

from .env import parse_js_config
from .probe import probe_isp_from_script


def _curl(proxy: str, url: str, extra: Optional[List[str]] = None, timeout: int = 12) -> str:
    cmd = [
        "curl",
        "-sS",
        "--max-time",
        str(timeout),
        "-x",
        proxy,
    ]
    if extra:
        cmd.extend(extra)
    cmd.append(url)
    proc = subprocess.run(cmd, capture_output=True, text=True)
    if proc.returncode != 0:
        raise RuntimeError(proc.stderr.strip() or f"curl exit {proc.returncode}")
    return proc.stdout


def _ipinfo_asn(proxy: str, ip: str) -> Dict[str, Any]:
    if not ip:
        return {}
    try:
        raw = _curl(proxy, f"https://ipinfo.io/{ip}/json", timeout=6)
        data = json.loads(raw)
        return {
            "ip": data.get("ip", ip),
            "country": data.get("country"),
            "city": data.get("city"),
            "org": data.get("org"),
        }
    except Exception as e:
        return {"ip": ip, "error": str(e)}


def _parse_trace(text: str) -> Dict[str, str]:
    kv: Dict[str, str] = {}
    for line in text.splitlines():
        if "=" in line:
            k, v = line.split("=", 1)
            kv[k.strip()] = v.strip()
    return kv


def run_verify_live(
    proxy: str = "http://127.0.0.1:7890",
    expected_ip: Optional[str] = None,
    script_path: Optional[str] = None,
    auto_probe: bool = True,
) -> Dict[str, Any]:
    """Run live routing check with strict HTTP status codes, 3-state verdict, and auto-probe on mismatch."""
    if not expected_ip and script_path:
        try:
            expected_ip = parse_js_config(script_path).get("server") or None
        except Exception:
            expected_ip = None

    traces: Dict[str, Dict[str, Any]] = {}
    for label, url in (
        ("ChatGPT", "https://chatgpt.com/cdn-cgi/trace"),
        ("Claude", "https://claude.ai/cdn-cgi/trace"),
    ):
        try:
            out = _curl(proxy, url, ["--http1.1", "-w", "\ntime=%{time_total}"])
            kv = _parse_trace(out)
            traces[label] = {
                "ok": True,
                "ip": kv.get("ip", ""),
                "loc": kv.get("loc", ""),
                "colo": kv.get("colo", ""),
                "time": kv.get("time", ""),
            }
        except Exception as e:
            traces[label] = {"ok": False, "error": str(e)}

    http_checks: Dict[str, Dict[str, Any]] = {}
    for label, url, valid_codes in (
        ("Google", "https://www.google.com/generate_204", {"204"}),
        ("Gemini", "https://gemini.google.com", {"200", "301", "302"}),
    ):
        try:
            out = _curl(
                proxy,
                url,
                ["-o", "/dev/null", "-w", "%{http_code} %{time_total}"],
            ).strip()
            parts = out.split()
            code = parts[0] if parts else "000"
            elapsed = parts[1] if len(parts) > 1 else ""
            http_checks[label] = {
                "passed": code in valid_codes,
                "http_code": code,
                "time": elapsed,
            }
        except Exception as e:
            http_checks[label] = {"passed": False, "http_code": "000", "error": str(e)}

    general_ip = ""
    general_err = None
    try:
        raw_ip = _curl(proxy, "https://api.ipify.org?format=json", timeout=8).strip()
        general_ip = json.loads(raw_ip).get("ip", "")
    except Exception as e:
        general_err = str(e)

    # 3-state verdict across ChatGPT & Claude
    ai_ips = [t.get("ip", "") for t in traces.values() if t.get("ok")]
    ai_locs = [t.get("loc", "") for t in traces.values() if t.get("ok")]
    all_traces_ok = all(t.get("ok") for t in traces.values())
    all_http_ok = all(c.get("passed") for c in http_checks.values())

    if not all_traces_ok or not ai_ips:
        verdict = "FAILED"
    elif expected_ip and all(ip == expected_ip for ip in ai_ips) and all(loc == "US" for loc in ai_locs):
        verdict = "RESIDENTIAL_ISP"
    elif all(loc == "US" for loc in ai_locs):
        verdict = "DEGRADED_US_FALLBACK" if expected_ip else "US_OK"
    else:
        verdict = "NON_US_LEAK"

    bandwidth_isolated = True
    if expected_ip and general_ip and general_ip == expected_ip:
        bandwidth_isolated = False

    asn_compare: Dict[str, Any] = {}
    isp_probe: Optional[Dict[str, Any]] = None
    if verdict in ("DEGRADED_US_FALLBACK", "NON_US_LEAK", "FAILED"):
        if expected_ip:
            asn_compare["expected"] = _ipinfo_asn(proxy, expected_ip)
        for label, t in traces.items():
            ip = t.get("ip", "")
            if ip and ":" not in ip and ip != expected_ip:
                asn_compare[label] = _ipinfo_asn(proxy, ip)
        if auto_probe and script_path:
            isp_probe = probe_isp_from_script(script_path, via_proxy=proxy)

    passed = (
        verdict in ("RESIDENTIAL_ISP", "US_OK")
        and all_http_ok
        and bandwidth_isolated
    )

    return {
        "passed": passed,
        "verdict": verdict,
        "expected_ip": expected_ip,
        "traces": traces,
        "http_checks": http_checks,
        "general_traffic": {
            "ip": general_ip,
            "isolated": bandwidth_isolated,
            "error": general_err,
        },
        "asn_compare": asn_compare,
        "isp_probe": isp_probe,
    }


def print_live_report(rep: Dict[str, Any]) -> None:
    expected = rep.get("expected_ip")
    for label, t in rep["traces"].items():
        if not t.get("ok"):
            print(f"[FAIL] {label}: {t.get('error')}")
            continue
        ip = t.get("ip", "")
        loc = t.get("loc", "")
        colo = t.get("colo", "")
        tm = t.get("time", "")
        tag = "PASS" if (not expected or ip == expected) and loc == "US" else "WARN"
        print(f"[{tag}] {label}: ip={ip} loc={loc} colo={colo} time={tm}s")

    for label, c in rep["http_checks"].items():
        tag = "PASS" if c.get("passed") else "FAIL"
        if c.get("error"):
            print(f"[{tag}] {label}: {c['error']}")
        else:
            print(f"[{tag}] {label}: HTTP {c['http_code']} time={c['time']}s")

    gt = rep["general_traffic"]
    iso_tag = "PASS" if gt.get("isolated") else "WARN"
    if gt.get("error"):
        print(f"[WARN] General traffic (api.ipify.org): {gt['error']}")
    else:
        print(
            f"[{iso_tag}] General traffic (api.ipify.org): ip={gt['ip']} (isolated={gt['isolated']})"
        )

    print(f"VERDICT: {rep['verdict']}")
    if rep.get("asn_compare"):
        print("ASN comparison (ipinfo.io):")
        for k, v in rep["asn_compare"].items():
            print(f"  {k}: {json.dumps(v, ensure_ascii=False)}")
    if rep.get("isp_probe"):
        p = rep["isp_probe"]
        print(
            f"Auto ISP Probe ({p.get('protocol')}://{p.get('server')}:{p.get('port')}): "
            f"verdict={p.get('verdict')} code={p.get('error_code')}"
        )
        if p.get("direct"):
            print(f"  direct : {p['direct'].get('status')} - {p['direct'].get('detail')}")
        if p.get("chained"):
            print(f"  chained: {p['chained'].get('status')} - {p['chained'].get('detail')}")
