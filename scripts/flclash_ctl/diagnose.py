"""Single-shot 5-layer read-only diagnostic inspector for FlClash US ISP setup."""

import glob
import json
import os
import platform
import stat
import subprocess
from typing import Any, Dict, List, Optional

from .env import (
    DEFAULT_LABEL,
    connect_sqlite_ro,
    find_profile,
    get_active_profile_id,
    get_clash_dir,
    get_persist_dir,
    get_ui_rules_drift,
    is_flclash_running,
    parse_js_config,
)


def _scan_cleaner_logs() -> List[str]:
    hits: List[str] = []
    if platform.system() != "Darwin":
        return hits
    for p in glob.glob(os.path.expanduser("~/Library/Logs/*Lemon*.log")):
        try:
            with open(p, "r", encoding="utf-8", errors="ignore") as f:
                lines = f.readlines()[-1000:]
            for line in lines:
                if "com.follow.clash" in line:
                    hits.append(f"{os.path.basename(p)}: {line.strip()[:160]}")
        except OSError:
            pass
    return hits[-6:]


def _latest_backup_extend_type(clash_dir: str, profile_id: int) -> Optional[Dict[str, Any]]:
    bdir = os.path.join(clash_dir, "backups")
    if not os.path.isdir(bdir):
        return None
    baks = sorted(glob.glob(os.path.join(bdir, "database.sqlite.bak.*")))
    if not baks:
        return None
    latest = baks[-1]
    try:
        conn = connect_sqlite_ro(latest)
        row = conn.execute(
            "SELECT extend_type, script_id FROM profiles WHERE id=?", (profile_id,)
        ).fetchone()
        rcount = conn.execute("SELECT count(*) FROM rules").fetchone()[0]
        conn.close()
        if row:
            return {
                "backup_file": os.path.basename(latest),
                "extend_type": row[0],
                "script_id": row[1],
                "rules_count": rcount,
            }
    except Exception:
        pass
    return None


def _scan_guard_failures(persist_dir: str) -> List[str]:
    """Return unresolved Auto-heal failures from guard.log (since last successful heal/backup)."""
    log_path = os.path.join(persist_dir, "guard.log")
    if not os.path.isfile(log_path):
        return []
    try:
        with open(log_path, "r", encoding="utf-8", errors="ignore") as f:
            lines = f.readlines()[-30:]
    except OSError:
        return []
    unresolved: List[str] = []
    for line in lines:
        s = line.strip()
        if "Auto-heal failed" in s:
            unresolved.append(s)
        elif "Healed profile" in s or "WAL-safe backup complete" in s:
            unresolved.clear()
    return unresolved


def _launchd_status(label: str = DEFAULT_LABEL) -> Dict[str, Any]:
    plist = os.path.expanduser(f"~/Library/LaunchAgents/{label}.plist")
    res: Dict[str, Any] = {
        "plist_exists": os.path.isfile(plist),
        "plist_path": plist,
        "loaded": False,
    }
    if platform.system() == "Darwin":
        uid = os.getuid()
        proc = subprocess.run(
            ["launchctl", "print", f"gui/{uid}/{label}"],
            capture_output=True,
            text=True,
        )
        res["loaded"] = proc.returncode == 0
    return res


def run_diagnose(
    clash_dir: Optional[str] = None,
    persist_dir: Optional[str] = None,
    profile_id: Optional[int] = None,
    profile_label: Optional[str] = None,
) -> Dict[str, Any]:
    """Inspect all 5 layers in one read-only shot and emit structured findings + error codes."""
    cdir = get_clash_dir(clash_dir)
    pdir = get_persist_dir(persist_dir)
    db_path = os.path.join(cdir, "database.sqlite")
    cfg_yaml = os.path.join(cdir, "config.yaml")

    findings: List[Dict[str, str]] = []

    # Layer 1: Process & directory
    layer1 = {
        "clash_dir": cdir,
        "clash_dir_exists": os.path.isdir(cdir),
        "flclash_running": is_flclash_running(),
        "database_exists": os.path.isfile(db_path),
        "config_yaml_exists": os.path.isfile(cfg_yaml),
    }

    # Layer 2: SQLite profile, scripts, rules, backup diff
    profile = find_profile(db_path, profile_id=profile_id, profile_label=profile_label)
    scripts_rows: List[Dict[str, Any]] = []
    rules_count = 0
    if os.path.isfile(db_path):
        conn = connect_sqlite_ro(db_path)
        try:
            for sid, slabel, lts in conn.execute(
                "SELECT id, label, last_update_time FROM scripts"
            ).fetchall():
                scripts_rows.append({"id": sid, "label": slabel, "last_update_time": lts})
            rules_count = conn.execute("SELECT count(*) FROM rules").fetchone()[0]
        finally:
            conn.close()

    backup_diff = _latest_backup_extend_type(cdir, profile["id"]) if profile else None

    # Layer 3: Script file, permissions, placeholders, unsynced rules, config.yaml check
    script_id = profile.get("script_id") if profile else None
    script_path = os.path.join(cdir, "scripts", f"{script_id}.js") if script_id else ""
    script_exists = bool(script_path and os.path.isfile(script_path))
    script_size = os.path.getsize(script_path) if script_exists else 0
    script_mode = oct(stat.S_IMODE(os.stat(script_path).st_mode)) if script_exists else None

    js_summary: Dict[str, Any] = {}
    unsynced_rules: List[str] = []
    stale_synced_rules: List[str] = []
    target_group = "美国ISP"
    if script_exists and script_size >= 200:
        meta = parse_js_config(script_path)
        target_group = meta["group_us_isp"]
        js_summary = {
            "name": meta["name"],
            "type": meta["type"],
            "server": meta["server"],
            "port": meta["port"],
            "group_us_isp": target_group,
            "placeholders_found": meta["placeholders_found"],
        }
        drift = get_ui_rules_drift(
            db_path, script_path, profile_id=profile["id"] if profile else None
        )
        unsynced_rules = drift["added"]
        stale_synced_rules = drift["removed"]
    else:
        findings.append(
            {
                "code": "FLC-E01",
                "severity": "HIGH",
                "message": f"Override script missing or truncated: {script_path or '<none>'}",
            }
        )

    if profile and profile.get("extend_type") != "script":
        findings.append(
            {
                "code": "FLC-E02",
                "severity": "HIGH",
                "message": f"Profile '{profile['label']}' extend_type is '{profile.get('extend_type')}' (expected 'script')",
            }
        )

    if unsynced_rules or stale_synced_rules:
        parts = []
        if unsynced_rules:
            parts.append(f"{len(unsynced_rules)} unsynced: {unsynced_rules}")
        if stale_synced_rules:
            parts.append(f"{len(stale_synced_rules)} stale: {stale_synced_rules}")
        findings.append(
            {
                "code": "FLC-E03",
                "severity": "MEDIUM",
                "message": f"UI rules out of sync with script ({'; '.join(parts)})",
            }
        )

    if js_summary.get("placeholders_found"):
        findings.append(
            {
                "code": "FLC-E08",
                "severity": "CRITICAL",
                "message": f"Unreplaced placeholders in script: {js_summary['placeholders_found']}",
            }
        )

    active_pid = get_active_profile_id()
    is_active_profile = (
        active_pid is None or not profile or int(active_pid) == int(profile["id"])
    )
    config_has_group = False
    config_yaml_checked = "checked" if is_active_profile else "skipped(inactive_profile)"
    if is_active_profile and os.path.isfile(cfg_yaml):
        try:
            with open(cfg_yaml, "r", encoding="utf-8", errors="ignore") as f:
                config_has_group = target_group in f.read()
        except OSError:
            pass
    if is_active_profile and not config_has_group:
        findings.append(
            {
                "code": "FLC-E02",
                "severity": "HIGH",
                "message": f"Generated config.yaml does not contain target group '{target_group}'",
            }
        )

    # Layer 4: Cleaner logs & unresolved guard failures (FLC-E11)
    cleaner_hits = _scan_cleaner_logs()
    guard_failures = _scan_guard_failures(pdir)
    if guard_failures:
        findings.append(
            {
                "code": "FLC-E11",
                "severity": "HIGH",
                "message": f"Unresolved background guard failure(s) in guard.log (check launchd PATH/node): {guard_failures[-1]}",
            }
        )

    # Layer 5: Persistence vault & LaunchAgent
    vault_cfg = os.path.join(pdir, "config.json")
    vault_script = os.path.join(pdir, "scripts", f"{script_id}.js") if script_id else ""
    layer5 = {
        "persist_dir": pdir,
        "vault_exists": os.path.isdir(pdir),
        "config_json_exists": os.path.isfile(vault_cfg),
        "vault_script_exists": bool(vault_script and os.path.isfile(vault_script)),
        "guard_disabled": os.path.exists(os.path.join(pdir, "GUARD_DISABLED")),
        "launchd": _launchd_status(),
        "unresolved_guard_failures": guard_failures,
    }

    return {
        "healthy": len(findings) == 0,
        "findings": findings,
        "layer1_env": layer1,
        "layer2_sqlite": {
            "profile": profile,
            "active_profile_id": active_pid,
            "scripts": scripts_rows,
            "rules_count": rules_count,
            "latest_backup": backup_diff,
        },
        "layer3_script": {
            "path": script_path,
            "exists": script_exists,
            "size": script_size,
            "mode": script_mode,
            "summary": js_summary,
            "unsynced_ui_rules": unsynced_rules,
            "stale_synced_ui_rules": stale_synced_rules,
            "config_yaml_checked": config_yaml_checked,
            "config_yaml_has_target_group": config_has_group,
        },
        "layer4_cleaner_logs": cleaner_hits,
        "layer5_persistence": layer5,
    }


def run_diagnose_all(
    clash_dir: Optional[str] = None,
    persist_dir: Optional[str] = None,
) -> Dict[str, Any]:
    """Run diagnose across all guarded profiles registered in config.json."""
    pdir = get_persist_dir(persist_dir)
    cfg_path = os.path.join(pdir, "config.json")
    targets: List[Dict[str, Any]] = []
    if os.path.isfile(cfg_path):
        try:
            with open(cfg_path, "r", encoding="utf-8") as f:
                cfg = json.load(f)
            if cfg.get("profile_id"):
                targets.append({"profile_id": int(cfg["profile_id"]), "label": cfg.get("profile_label")})
            for extra in cfg.get("extra_profiles") or []:
                if isinstance(extra, dict) and extra.get("profile_id"):
                    targets.append({"profile_id": int(extra["profile_id"]), "label": extra.get("profile_label")})
        except Exception:
            pass
    if not targets:
        rep = run_diagnose(clash_dir=clash_dir, persist_dir=persist_dir)
        return {"healthy": rep["healthy"], "profiles": [rep]}

    reports = [
        run_diagnose(
            clash_dir=clash_dir,
            persist_dir=persist_dir,
            profile_id=t["profile_id"],
        )
        for t in targets
    ]
    return {
        "healthy": all(r["healthy"] for r in reports),
        "profiles": reports,
    }


def print_diagnose_all_report(summary: Dict[str, Any]) -> None:
    overall = "HEALTHY" if summary["healthy"] else "ISSUES FOUND"
    print(f"=== FlClash US ISP Multi-Profile Diagnose ({len(summary['profiles'])} profiles): {overall} ===")
    for rep in summary["profiles"]:
        print("")
        print_diagnose_report(rep)


def print_diagnose_report(rep: Dict[str, Any]) -> None:
    status = "HEALTHY" if rep["healthy"] else f"ISSUES FOUND ({len(rep['findings'])})"
    print(f"=== FlClash US ISP Diagnose: {status} ===")
    for f in rep["findings"]:
        print(f"  [{f['code']}] ({f['severity']}) {f['message']}")

    l1 = rep["layer1_env"]
    print(f"1. Process & Dir : running={l1['flclash_running']} dir={l1['clash_dir']}")
    prof = rep["layer2_sqlite"].get("profile") or {}
    print(
        f"2. SQLite Profile: label={prof.get('label')} id={prof.get('id')} "
        f"extend_type={prof.get('extend_type')} script_id={prof.get('script_id')} "
        f"rules={rep['layer2_sqlite']['rules_count']}"
    )
    if rep["layer2_sqlite"].get("latest_backup"):
        print(f"   Latest Backup : {json.dumps(rep['layer2_sqlite']['latest_backup'], ensure_ascii=False)}")
    l3 = rep["layer3_script"]
    print(
        f"3. Script & YAML : exists={l3['exists']} size={l3['size']} mode={l3['mode']} "
        f"config_has_group={l3['config_yaml_has_target_group']} ({l3.get('config_yaml_checked', 'checked')})"
    )
    if l3.get("summary"):
        print(f"   ISP Metadata  : {json.dumps(l3['summary'], ensure_ascii=False)}")
    if rep["layer4_cleaner_logs"]:
        print(f"4. Cleaner Logs  : {len(rep['layer4_cleaner_logs'])} recent FlClash cache hit(s)")
    l5 = rep["layer5_persistence"]
    print(
        f"5. Persistence   : vault={l5['vault_exists']} config_json={l5['config_json_exists']} "
        f"vault_script={l5['vault_script_exists']} launchd_loaded={l5['launchd']['loaded']} "
        f"paused={l5['guard_disabled']}"
    )
