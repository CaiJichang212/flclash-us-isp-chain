"""Atomic installer, rule sync, and single-command restore for FlClash US ISP override."""

import datetime
import json
import os
import platform
import shutil
import sqlite3
import subprocess
import time
from typing import Any, Dict, Optional

from .dry_run import print_dry_run_report, run_dry_run
from .env import (
    find_profile,
    get_clash_dir,
    is_flclash_running,
    parse_js_config,
    safe_sqlite_backup,
    sync_ui_rules_into_script,
)


def _stop_flclash() -> bool:
    was_running = is_flclash_running()
    if not was_running:
        return False
    if platform.system() == "Darwin":
        subprocess.run(["pkill", "-TERM", "-x", "FlClash"], check=False)
    else:
        subprocess.run(["pkill", "-TERM", "-f", "FlClash"], check=False)
    for _ in range(12):
        if not is_flclash_running():
            break
        time.sleep(0.5)
    return True


def _start_flclash() -> None:
    if platform.system() == "Darwin":
        subprocess.run(["open", "-a", "FlClash"], check=False)


def install_or_restore(
    profile_id: Optional[int] = None,
    profile_label: Optional[str] = None,
    script_path: Optional[str] = None,
    script_id: Optional[int] = None,
    script_label: str = "美国ISP 链式自动择优",
    default_selection: Optional[str] = None,
    include_google: bool = True,
    sync_rules: bool = True,
    defer_restart: bool = False,
    clash_dir: Optional[str] = None,
) -> Dict[str, Any]:
    """Atomically backup DB, sync UI rules, enforce dry-run gate, bind SQLite, and restart FlClash."""
    cdir = get_clash_dir(clash_dir)
    db_path = os.path.join(cdir, "database.sqlite")
    if not os.path.isfile(db_path):
        raise FileNotFoundError(f"FlClash database.sqlite not found at {db_path}")

    profile = find_profile(db_path, profile_id=profile_id, profile_label=profile_label)
    if not profile:
        raise ValueError("Target FlClash profile not found in database.sqlite")

    pid = profile["id"]
    sid = script_id or profile.get("script_id") or 390000000000000001
    target_script = os.path.join(cdir, "scripts", f"{sid}.js")
    os.makedirs(os.path.dirname(target_script), exist_ok=True)

    if script_path and os.path.abspath(script_path) != os.path.abspath(target_script):
        shutil.copy2(script_path, target_script)
        os.chmod(target_script, 0o600)

    if not os.path.isfile(target_script):
        raise FileNotFoundError(f"Override script not found at {target_script}")

    try:
        os.chmod(target_script, 0o600)
    except OSError:
        pass

    # 1. WAL-safe SQLite backup before any modification
    ts = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    bak_path = os.path.join(cdir, "backups", f"database.sqlite.bak.{ts}")
    safe_sqlite_backup(db_path, bak_path)

    # 2. Lossless declarative UI rules sync (with snapshot for rollback on dry-run failure)
    with open(target_script, "r", encoding="utf-8") as f:
        orig_script_content = f.read()

    synced_count = 0
    synced_rules = []
    if sync_rules:
        synced_count, synced_rules = sync_ui_rules_into_script(
            db_path, target_script, profile_id=pid
        )

    # 3. Mandatory dry-run gate BEFORE touching FlClash or SQLite
    profile_yaml = os.path.join(cdir, "profiles", f"{pid}.yaml")
    if os.path.isfile(profile_yaml):
        def _rollback_script() -> None:
            if sync_rules and synced_count > 0:
                with open(target_script, "w", encoding="utf-8") as f:
                    f.write(orig_script_content)
                try:
                    os.chmod(target_script, 0o600)
                except OSError:
                    pass

        try:
            ok, dry_rep = run_dry_run(profile_yaml, target_script, allow_placeholders=False)
        except Exception:
            _rollback_script()
            raise
        if not ok:
            _rollback_script()
            print_dry_run_report(dry_rep)
            raise RuntimeError("Aborted install/restore: dry-run validation failed.")

    js_meta = parse_js_config(target_script)
    group_us = js_meta["group_us_isp"]
    preferred_sel = default_selection or js_meta["group_auto_failover"]

    # 4. Atomic stop -> SQLite update -> relaunch
    was_running = False
    if not defer_restart:
        was_running = _stop_flclash()

    conn = sqlite3.connect(db_path)
    try:
        cur = conn.cursor()
        cur.execute(
            'INSERT OR REPLACE INTO scripts (id, label, last_update_time, url, "order") '
            "VALUES (?, ?, ?, NULL, 1)",
            (sid, script_label, int(time.time())),
        )
        row = cur.execute("SELECT selected_map FROM profiles WHERE id=?", (pid,)).fetchone()
        sm = json.loads(row[0]) if row and row[0] else {}
        if group_us not in sm:
            sm[group_us] = preferred_sel
        if include_google:
            sm["Google"] = group_us
        cur.execute(
            "UPDATE profiles SET extend_type=?, script_id=?, selected_map=? WHERE id=?",
            ("script", sid, json.dumps(sm, ensure_ascii=False), pid),
        )
        conn.commit()
    finally:
        conn.close()

    restarted = False
    if not defer_restart and was_running:
        _start_flclash()
        restarted = True

    return {
        "profile_id": pid,
        "profile_label": profile["label"],
        "script_id": sid,
        "script_path": target_script,
        "backup_path": bak_path,
        "synced_rules_count": synced_count,
        "synced_rules": synced_rules,
        "restarted": restarted,
        "deferred_restart": defer_restart,
    }
