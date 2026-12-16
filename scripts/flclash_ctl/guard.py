"""Config-driven persistence vault and macOS LaunchAgent auto-heal guard."""

import datetime
import json
import os
import platform
import shutil
import subprocess
import sys
import time
from typing import Any, Dict, List, Optional

from .env import (
    DEFAULT_LABEL,
    connect_sqlite_ro,
    find_profile,
    get_active_profile_id,
    get_clash_dir,
    get_persist_dir,
    get_skill_root,
    get_ui_rules_drift,
    notify_macos,
    parse_js_config,
    safe_sqlite_backup,
)
from .installer import install_or_restore

HEAL_COOLDOWN_SEC = 60
BACKUP_MIN_INTERVAL_SEC = 3600
MAX_ROLLING_BACKUPS = 5


def _paths(persist_dir: Optional[str] = None) -> Dict[str, str]:
    pdir = get_persist_dir(persist_dir)
    return {
        "dir": pdir,
        "scripts": os.path.join(pdir, "scripts"),
        "backups": os.path.join(pdir, "backups"),
        "config": os.path.join(pdir, "config.json"),
        "disable": os.path.join(pdir, "GUARD_DISABLED"),
        "last_heal": os.path.join(pdir, ".last_heal"),
        "last_backup": os.path.join(pdir, ".last_backup"),
        "log": os.path.join(pdir, "guard.log"),
        "restore_sh": os.path.join(pdir, "restore.sh"),
        "plist": os.path.expanduser(f"~/Library/LaunchAgents/{DEFAULT_LABEL}.plist"),
    }


def _ensure_vault(p: Dict[str, str]) -> None:
    os.makedirs(p["scripts"], mode=0o700, exist_ok=True)
    os.makedirs(p["backups"], mode=0o700, exist_ok=True)
    try:
        os.chmod(p["dir"], 0o700)
    except OSError:
        pass


def _log(p: Dict[str, str], msg: str) -> None:
    _ensure_vault(p)
    ts = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    line = f"[{ts}] {msg}\n"
    with open(p["log"], "a", encoding="utf-8") as f:
        f.write(line)
    print(line, end="")


def _load_config(p: Dict[str, str]) -> Dict[str, Any]:
    if not os.path.isfile(p["config"]):
        raise FileNotFoundError(
            f"Guard config not found: {p['config']}. Run `flclash_ctl.py guard install` first."
        )
    with open(p["config"], "r", encoding="utf-8") as f:
        return json.load(f)


def _sync_script_to_vault(clash_dir: str, p: Dict[str, str], script_id: int) -> bool:
    src = os.path.join(clash_dir, "scripts", f"{script_id}.js")
    dst = os.path.join(p["scripts"], f"{script_id}.js")
    if not os.path.isfile(src) or os.path.getsize(src) < 200:
        return False
    need_copy = True
    if os.path.isfile(dst):
        with open(src, "rb") as f1, open(dst, "rb") as f2:
            if f1.read() == f2.read():
                need_copy = False
    if need_copy:
        shutil.copy2(src, dst)
        os.chmod(dst, 0o600)
        _log(p, f"Backed up {script_id}.js to persistent vault")
    return True


def _restore_script_from_vault(clash_dir: str, p: Dict[str, str], script_id: int) -> bool:
    src = os.path.join(p["scripts"], f"{script_id}.js")
    dst_dir = os.path.join(clash_dir, "scripts")
    dst = os.path.join(dst_dir, f"{script_id}.js")
    if not os.path.isfile(src):
        _log(p, f"ERROR: Vault backup missing: {src}")
        return False
    os.makedirs(dst_dir, exist_ok=True)
    shutil.copy2(src, dst)
    os.chmod(dst, 0o600)
    _log(p, f"Restored missing {script_id}.js from persistent vault")
    return True


def _iter_guarded_profiles(cfg: Dict[str, Any]) -> List[Dict[str, Any]]:
    primary = {
        "profile_id": int(cfg["profile_id"]),
        "profile_label": cfg.get("profile_label", ""),
        "script_id": int(cfg["script_id"]),
        "script_label": cfg.get("script_label", "美国ISP 链式自动故障转移"),
        "group_name": str(cfg.get("group_name") or "美国ISP"),
        "default_selection": cfg.get("default_selection"),
        "include_google": bool(cfg.get("include_google", True)),
    }
    items = [primary]
    for extra in cfg.get("extra_profiles") or []:
        if not isinstance(extra, dict) or not extra.get("profile_id") or not extra.get("script_id"):
            continue
        items.append(
            {
                "profile_id": int(extra["profile_id"]),
                "profile_label": extra.get("profile_label", ""),
                "script_id": int(extra["script_id"]),
                "script_label": extra.get("script_label", "美国ISP 链式自动故障转移"),
                "group_name": str(extra.get("group_name") or "美国ISP"),
                "default_selection": extra.get("default_selection"),
                "include_google": bool(extra.get("include_google", True)),
            }
        )
    return items


def guard_backup(persist_dir: Optional[str] = None, force: bool = True) -> None:
    p = _paths(persist_dir)
    _ensure_vault(p)
    cfg = _load_config(p)
    cdir = cfg["clash_dir"]
    for prof_cfg in _iter_guarded_profiles(cfg):
        _sync_script_to_vault(cdir, p, int(prof_cfg["script_id"]))

    db = os.path.join(cdir, "database.sqlite")
    if not os.path.isfile(db):
        return
    now = time.time()
    if not force and os.path.isfile(p["last_backup"]):
        try:
            if now - float(open(p["last_backup"]).read().strip()) < BACKUP_MIN_INTERVAL_SEC:
                return
        except Exception:
            pass

    ts = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    dst = os.path.join(p["backups"], f"database.sqlite.{ts}")
    latest = os.path.join(p["backups"], "database.sqlite.latest")
    safe_sqlite_backup(db, dst)
    shutil.copy2(dst, latest)
    os.chmod(latest, 0o600)

    baks = sorted(f for f in os.listdir(p["backups"]) if f.startswith("database.sqlite.20"))
    for old in baks[:-MAX_ROLLING_BACKUPS]:
        try:
            os.remove(os.path.join(p["backups"], old))
        except OSError:
            pass

    with open(p["last_backup"], "w", encoding="utf-8") as f:
        f.write(str(now))
    _log(p, f"WAL-safe backup complete: {os.path.basename(dst)}")


def guard_run(persist_dir: Optional[str] = None, force_restore: bool = False) -> int:
    p = _paths(persist_dir)
    _ensure_vault(p)
    if not force_restore and os.path.exists(p["disable"]):
        return 0
    cfg = _load_config(p)
    cdir = cfg["clash_dir"]
    db_path = os.path.join(cdir, "database.sqlite")
    cfg_yaml_path = os.path.join(cdir, "config.yaml")
    active_pid = get_active_profile_id()

    cfg_yaml_text: Optional[str] = None
    if os.path.isfile(cfg_yaml_path):
        try:
            with open(cfg_yaml_path, "r", encoding="utf-8", errors="ignore") as f:
                cfg_yaml_text = f.read()
        except OSError as e:
            _log(p, f"config.yaml inspect error: {e}")

    pending_heals: List[Dict[str, Any]] = []
    for prof_cfg in _iter_guarded_profiles(cfg):
        pid = prof_cfg["profile_id"]
        sid = prof_cfg["script_id"]
        group_name = prof_cfg["group_name"]
        script_path = os.path.join(cdir, "scripts", f"{sid}.js")

        reasons: List[str] = []
        if force_restore:
            reasons.append("force_restore")

        # 1. Script integrity check
        if not os.path.isfile(script_path) or os.path.getsize(script_path) < 200:
            if not _restore_script_from_vault(cdir, p, sid):
                return 1
            reasons.append("script_missing")

        # 2. SQLite extend_type / script_id binding check
        if os.path.isfile(db_path):
            try:
                conn = connect_sqlite_ro(db_path)
                row = conn.execute(
                    "SELECT extend_type, script_id FROM profiles WHERE id=?", (pid,)
                ).fetchone()
                conn.close()
                if not row or row[0] != "script" or row[1] != sid:
                    _log(p, f"Drift detected on profile {pid}: {row}")
                    reasons.append("sqlite_mode_drift")
            except Exception as e:
                _log(p, f"SQLite inspect error: {e}")
                return 1

        # 3. UI rules drift check (new / edited / disabled / deleted rules in SQLite)
        if os.path.isfile(db_path) and os.path.isfile(script_path):
            drift = get_ui_rules_drift(db_path, script_path, profile_id=pid)
            if not drift["in_sync"]:
                _log(
                    p,
                    f"UI rules drift detected on profile {pid}: added={drift['added']} removed={drift['removed']}",
                )
                reasons.append("ui_rules_drift")

        # 4. Runtime config.yaml target group check (only when this guarded profile is active)
        if cfg_yaml_text is not None and (active_pid is None or active_pid == pid):
            if group_name not in cfg_yaml_text:
                _log(
                    p,
                    f"Runtime config.yaml missing target group '{group_name}' (active_profile={active_pid})",
                )
                reasons.append("config_yaml_missing_group")

        if reasons:
            pending_heals.append({"prof_cfg": prof_cfg, "reasons": reasons})

    if not pending_heals:
        guard_backup(persist_dir=persist_dir, force=False)
        return 0

    now = time.time()
    all_reasons = [r for item in pending_heals for r in item["reasons"]]
    if not force_restore and os.path.isfile(p["last_heal"]):
        try:
            if now - float(open(p["last_heal"]).read().strip()) < HEAL_COOLDOWN_SEC:
                _log(p, f"Auto-heal skipped (cooldown active; reasons={all_reasons})")
                return 0
        except Exception:
            pass
    with open(p["last_heal"], "w", encoding="utf-8") as f:
        f.write(str(now))

    # Restart FlClash at most once (on the active profile if present, else last pending heal)
    restart_idx = len(pending_heals) - 1
    for idx, item in enumerate(pending_heals):
        if active_pid is not None and item["prof_cfg"]["profile_id"] == active_pid:
            restart_idx = idx
            break

    healed_labels: List[str] = []
    total_synced = 0
    for idx, item in enumerate(pending_heals):
        prof_cfg = item["prof_cfg"]
        reasons = item["reasons"]
        should_restart = idx == restart_idx
        try:
            res = install_or_restore(
                profile_id=prof_cfg["profile_id"],
                script_id=prof_cfg["script_id"],
                script_label=prof_cfg["script_label"],
                default_selection=prof_cfg["default_selection"],
                include_google=prof_cfg["include_google"],
                sync_rules=True,
                defer_restart=not should_restart,
                clash_dir=cdir,
            )
        except Exception as e:
            _log(p, f"Auto-heal failed on profile {prof_cfg['profile_id']} (reasons={reasons}): {e}")
            return 1
        _sync_script_to_vault(cdir, p, prof_cfg["script_id"])
        healed_labels.append(res["profile_label"])
        total_synced += int(res["synced_rules_count"])
        _log(
            p,
            f"Healed profile '{res['profile_label']}' (reasons={reasons}, synced_rules={res['synced_rules_count']}, restarted={res['restarted']})",
        )

    reason_zh = "、".join(dict.fromkeys(all_reasons))
    notify_macos(
        "FlClash 美国ISP 配置已自动恢复",
        f"原因({reason_zh})：已同步 {total_synced} 条规则并恢复 {' / '.join(healed_labels)} 脚本模式。",
    )
    return 0


def guard_install(
    profile_id: Optional[int] = None,
    profile_label: Optional[str] = None,
    script_id: Optional[int] = None,
    clash_dir: Optional[str] = None,
    persist_dir: Optional[str] = None,
) -> Dict[str, Any]:
    p = _paths(persist_dir)
    _ensure_vault(p)
    cdir = get_clash_dir(clash_dir)
    db_path = os.path.join(cdir, "database.sqlite")
    prof = find_profile(db_path, profile_id=profile_id, profile_label=profile_label)
    if not prof:
        raise ValueError("Target profile not found in database.sqlite")

    pid = int(prof["id"])
    sid = int(script_id or prof.get("script_id") or 390000000000000001)
    script_path = os.path.join(cdir, "scripts", f"{sid}.js")
    meta = parse_js_config(script_path) if os.path.isfile(script_path) else {}

    # Preserve existing selected_map preference if present, else default to auto-failover
    group_us = meta.get("group_us_isp", "美国ISP")
    default_sel = (prof.get("selected_map") or {}).get(group_us) or meta.get(
        "group_auto_failover", "🇺🇸美国ISP-自动容灾"
    )

    existing_extra = []
    if os.path.isfile(p["config"]):
        try:
            prev_cfg = _load_config(p)
            existing_extra = prev_cfg.get("extra_profiles") or []
        except Exception:
            existing_extra = []

    cfg = {
        "clash_dir": cdir,
        "profile_id": pid,
        "profile_label": prof["label"],
        "script_id": sid,
        "script_label": "美国ISP 链式自动故障转移",
        "group_name": group_us,
        "default_selection": default_sel,
        "include_google": True,
    }
    if existing_extra:
        cfg["extra_profiles"] = existing_extra
    with open(p["config"], "w", encoding="utf-8") as f:
        json.dump(cfg, f, ensure_ascii=False, indent=2)
    os.chmod(p["config"], 0o600)

    cli_path = os.path.join(get_skill_root(), "scripts", "flclash_ctl.py")
    py_bin = sys.executable or "/usr/bin/python3"

    # Generate convenient restore.sh wrapper
    with open(p["restore_sh"], "w", encoding="utf-8") as f:
        f.write(
            "#!/usr/bin/env bash\n"
            "set -euo pipefail\n"
            f'"{py_bin}" "{cli_path}" restore --persist-dir "{p["dir"]}"\n'
        )
    os.chmod(p["restore_sh"], 0o755)

    guard_backup(persist_dir=persist_dir, force=True)

    loaded = False
    if platform.system() == "Darwin":
        tpl_path = os.path.join(get_skill_root(), "resources", "launchd.guard.plist.template")
        with open(tpl_path, "r", encoding="utf-8") as f:
            tpl = f.read()
        path_parts = []
        for entry in [
            os.path.dirname(py_bin),
            os.path.expanduser("~/.local/bin"),
            "/opt/homebrew/bin",
            "/usr/local/bin",
            "/usr/bin",
            "/bin",
            "/usr/sbin",
            "/sbin",
        ] + os.environ.get("PATH", "").split(os.pathsep):
            if entry and entry not in path_parts:
                path_parts.append(entry)
        launchd_path = os.pathsep.join(path_parts)

        plist_xml = (
            tpl.replace("__PYTHON_BIN__", py_bin)
            .replace("__CLI_PATH__", cli_path)
            .replace("__CLASH_DIR__", cdir)
            .replace("__PERSIST_DIR__", p["dir"])
            .replace("__PATH__", launchd_path)
        )
        os.makedirs(os.path.dirname(p["plist"]), exist_ok=True)
        with open(p["plist"], "w", encoding="utf-8") as f:
            f.write(plist_xml)
        uid = os.getuid()
        subprocess.run(
            ["launchctl", "bootout", f"gui/{uid}/{DEFAULT_LABEL}"],
            capture_output=True,
            check=False,
        )
        boot = subprocess.run(
            ["launchctl", "bootstrap", f"gui/{uid}", p["plist"]],
            capture_output=True,
            text=True,
        )
        loaded = boot.returncode == 0
        if not loaded:
            raise RuntimeError(f"launchctl bootstrap failed: {boot.stderr.strip()}")

    return {
        "config_path": p["config"],
        "restore_sh": p["restore_sh"],
        "plist_path": p["plist"],
        "launchd_loaded": loaded,
        "config": cfg,
    }


def guard_add_profile(
    profile_id: Optional[int] = None,
    profile_label: Optional[str] = None,
    script_id: Optional[int] = None,
    script_label: Optional[str] = None,
    persist_dir: Optional[str] = None,
) -> Dict[str, Any]:
    """Register an additional FlClash profile into config.json extra_profiles and back up its script."""
    p = _paths(persist_dir)
    _ensure_vault(p)
    cfg = _load_config(p)
    cdir = cfg["clash_dir"]
    db_path = os.path.join(cdir, "database.sqlite")
    prof = find_profile(db_path, profile_id=profile_id, profile_label=profile_label)
    if not prof:
        raise ValueError("Target profile not found in database.sqlite")

    pid = int(prof["id"])
    if pid == int(cfg["profile_id"]):
        return {"action": "already_primary", "profile_id": pid, "profile_label": prof["label"]}

    sid = int(script_id or prof.get("script_id") or 0)
    if not sid:
        raise ValueError(f"Profile '{prof['label']}' has no script_id; specify --script-id")
    script_path = os.path.join(cdir, "scripts", f"{sid}.js")
    if not os.path.isfile(script_path):
        raise FileNotFoundError(f"Override script not found at {script_path}")

    meta = parse_js_config(script_path)
    group_us = meta.get("group_us_isp", "美国ISP")
    default_sel = (prof.get("selected_map") or {}).get(group_us) or meta.get(
        "group_auto_failover", "🇺🇸美国ISP-自动容灾"
    )
    entry = {
        "profile_id": pid,
        "profile_label": prof["label"],
        "script_id": sid,
        "script_label": script_label or f"{prof['label']} (含美国ISP)",
        "group_name": group_us,
        "default_selection": default_sel,
        "include_google": True,
    }

    extras = [
        e for e in (cfg.get("extra_profiles") or []) if int(e.get("profile_id", 0)) != pid
    ]
    extras.append(entry)
    cfg["extra_profiles"] = extras
    with open(p["config"], "w", encoding="utf-8") as f:
        json.dump(cfg, f, ensure_ascii=False, indent=2)
    os.chmod(p["config"], 0o600)

    _sync_script_to_vault(cdir, p, sid)
    _log(p, f"Added guarded extra profile '{prof['label']}' (id={pid}, script_id={sid})")
    return {"action": "added", "entry": entry, "extra_profiles_count": len(extras)}


def guard_remove_profile(
    profile_id: Optional[int] = None,
    profile_label: Optional[str] = None,
    persist_dir: Optional[str] = None,
) -> Dict[str, Any]:
    """Remove an extra guarded profile from config.json."""
    p = _paths(persist_dir)
    cfg = _load_config(p)
    extras = list(cfg.get("extra_profiles") or [])
    kept = []
    removed = []
    for e in extras:
        match_id = profile_id is not None and int(e.get("profile_id", 0)) == int(profile_id)
        match_label = profile_label is not None and e.get("profile_label") == profile_label
        if match_id or match_label:
            removed.append(e)
        else:
            kept.append(e)
    cfg["extra_profiles"] = kept
    if not kept:
        cfg.pop("extra_profiles", None)
    with open(p["config"], "w", encoding="utf-8") as f:
        json.dump(cfg, f, ensure_ascii=False, indent=2)
    os.chmod(p["config"], 0o600)
    if removed:
        _log(p, f"Removed guarded extra profile(s): {[r.get('profile_label') for r in removed]}")
    return {"removed": removed, "extra_profiles_count": len(kept)}


def guard_uninstall(persist_dir: Optional[str] = None) -> None:
    p = _paths(persist_dir)
    if platform.system() == "Darwin":
        uid = os.getuid()
        subprocess.run(
            ["launchctl", "bootout", f"gui/{uid}/{DEFAULT_LABEL}"],
            capture_output=True,
            check=False,
        )
        if os.path.isfile(p["plist"]):
            os.remove(p["plist"])
    print(f"Uninstalled LaunchAgent {DEFAULT_LABEL} (vault backups preserved at {p['dir']}).")


def guard_pause(persist_dir: Optional[str] = None, pause: bool = True) -> None:
    p = _paths(persist_dir)
    _ensure_vault(p)
    if pause:
        open(p["disable"], "w").close()
        print(f"Guard paused ({p['disable']} created).")
    else:
        if os.path.exists(p["disable"]):
            os.remove(p["disable"])
        print("Guard resumed.")


def guard_status(persist_dir: Optional[str] = None) -> Dict[str, Any]:
    p = _paths(persist_dir)
    loaded = False
    if platform.system() == "Darwin":
        uid = os.getuid()
        loaded = (
            subprocess.run(
                ["launchctl", "print", f"gui/{uid}/{DEFAULT_LABEL}"],
                capture_output=True,
            ).returncode
            == 0
        )
    cfg = None
    if os.path.isfile(p["config"]):
        with open(p["config"], "r", encoding="utf-8") as f:
            cfg = json.load(f)
    baks = (
        sorted(os.listdir(p["backups"])) if os.path.isdir(p["backups"]) else []
    )
    return {
        "persist_dir": p["dir"],
        "config_exists": cfg is not None,
        "config": cfg,
        "paused": os.path.exists(p["disable"]),
        "launchd_loaded": loaded,
        "plist_path": p["plist"],
        "backups": baks,
    }
