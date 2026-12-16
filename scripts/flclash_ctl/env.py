"""Environment detection, safe SQLite helpers, JS metadata parsing, and rule syncing."""

import datetime
import json
import os
import platform
import plistlib
import re
import sqlite3
import subprocess
from typing import Any, Dict, List, Optional, Tuple

DEFAULT_PERSIST_DIR = os.path.expanduser("~/.config/flclash-persist")
DEFAULT_LABEL = "com.user.flclash-us-isp-guard"

PLACEHOLDER_VALUES = {
    "YOUR_ISP_SERVER_IP",
    "YOUR_USERNAME",
    "YOUR_PASSWORD",
    "YOUR_ISP_EXIT_IP",
}

RULE_TYPE_MAP = {
    "DOMAIN": "DOMAIN",
    "DOMAIN_SUFFIX": "DOMAIN-SUFFIX",
    "DOMAIN_KEYWORD": "DOMAIN-KEYWORD",
    "DOMAIN_REGEX": "DOMAIN-REGEX",
    "IP_CIDR": "IP-CIDR",
    "IP_CIDR6": "IP-CIDR6",
    "SRC_IP_CIDR": "SRC-IP-CIDR",
    "SRC_PORT": "SRC-PORT",
    "DST_PORT": "DST-PORT",
    "IN_PORT": "IN-PORT",
    "NETWORK": "NETWORK",
    "GEOIP": "GEOIP",
    "GEOSITE": "GEOSITE",
    "PROCESS_NAME": "PROCESS-NAME",
    "PROCESS_PATH": "PROCESS-PATH",
    "RULE_SET": "RULE-SET",
    "UID": "UID",
    "DSCP": "DSCP",
    "MATCH": "MATCH",
}

BEGIN_SYNC_MARKER = "// BEGIN:SYNCED_UI_RULES"
END_SYNC_MARKER = "// END:SYNCED_UI_RULES"

BUILTIN_TARGETS = {"DIRECT", "REJECT", "REJECT-DROP", "PASS", "COMPATIBLE"}


def get_clash_dir(override: Optional[str] = None) -> str:
    if override:
        return os.path.expanduser(override)
    sys_name = platform.system()
    if sys_name == "Darwin":
        return os.path.expanduser("~/Library/Application Support/com.follow.clash")
    if sys_name == "Windows":
        appdata = os.environ.get("APPDATA", os.path.expanduser("~"))
        return os.path.join(appdata, "com.follow.clash")
    return os.path.expanduser("~/.local/share/com.follow.clash")


def get_skill_root() -> str:
    return os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def get_persist_dir(override: Optional[str] = None) -> str:
    return os.path.expanduser(override) if override else DEFAULT_PERSIST_DIR


def connect_sqlite_ro(db_path: str) -> sqlite3.Connection:
    return sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)


def safe_sqlite_backup(src_db: str, dst_db: str) -> None:
    """Create a WAL-safe, consistent SQLite snapshot using sqlite3.Connection.backup()."""
    os.makedirs(os.path.dirname(dst_db), exist_ok=True)
    tmp_dst = dst_db + ".tmp"
    src_conn = connect_sqlite_ro(src_db)
    try:
        dst_conn = sqlite3.connect(tmp_dst)
        try:
            src_conn.backup(dst_conn)
        finally:
            dst_conn.close()
    finally:
        src_conn.close()
    os.replace(tmp_dst, dst_db)
    try:
        os.chmod(dst_db, 0o600)
    except OSError:
        pass


def redact_secrets(text: str) -> str:
    text = re.sub(r'(password\s*[:=]\s*["\']?)[^"\',\s}]+(["\']?)', r"\1<REDACTED>\2", text, flags=re.I)
    text = re.sub(r'(username\s*[:=]\s*["\']?)[^"\',\s}]+(["\']?)', r"\1<REDACTED>\2", text, flags=re.I)
    return text


def parse_js_config(script_path: str) -> Dict[str, Any]:
    """Parse US_ISP_CONFIG and group constants from a FlClash JS override script without executing it."""
    with open(script_path, "r", encoding="utf-8") as f:
        src = f.read()

    info: Dict[str, Any] = {
        "name": "🇺🇸美国静态住宅ISP",
        "type": "socks5",
        "server": "",
        "port": 0,
        "username": "",
        "password": "",
        "group_us_isp": "美国ISP",
        "group_auto_failover": "🇺🇸美国ISP-自动容灾",
        "group_us_backup_auto": "美国ISP-美国节点自动择优",
        "group_transit_hidden": "美国ISP-前置自动择优",
        "placeholders_found": [],
    }

    block_m = re.search(r"const\s+US_ISP_CONFIG\s*=\s*\{([^}]*)\}", src, re.S)
    if block_m:
        blk = block_m.group(1)
        for key in ("name", "type", "server", "username", "password"):
            m = re.search(rf'\b{key}\s*:\s*["\']([^"\']*)["\']', blk)
            if m:
                info[key] = m.group(1)
        pm = re.search(r"\bport\s*:\s*(\d+)", blk)
        if pm:
            info["port"] = int(pm.group(1))

    const_map = {
        "GROUP_US_ISP": "group_us_isp",
        "GROUP_AUTO_FAILOVER": "group_auto_failover",
        "GROUP_US_BACKUP_AUTO": "group_us_backup_auto",
        "GROUP_TRANSIT_HIDDEN": "group_transit_hidden",
    }
    for js_const, key in const_map.items():
        m = re.search(rf'const\s+{js_const}\s*=\s*["\']([^"\']+)["\']', src)
        if m:
            info[key] = m.group(1)

    for ph in PLACEHOLDER_VALUES:
        if ph in src:
            info["placeholders_found"].append(ph)

    return info


def _format_rule_string(
    rtype: Optional[str],
    rcontent: Optional[str],
    target: Optional[str],
    no_resolve: Any = 0,
    rule_provider: Optional[str] = None,
) -> Optional[str]:
    if not rtype or not target:
        return None
    norm_type = str(rtype).strip().upper().replace("-", "_")
    mapped = RULE_TYPE_MAP.get(norm_type)
    if not mapped:
        return None
    if mapped == "MATCH":
        return f"MATCH,{target}"
    if mapped == "RULE-SET":
        payload = (rule_provider or rcontent or "").strip()
        if not payload:
            return None
        return f"RULE-SET,{payload},{target}"
    payload = (rcontent or "").strip()
    if not payload:
        return None
    rule_str = f"{mapped},{payload},{target}"
    if no_resolve and mapped in ("IP-CIDR", "IP-CIDR6", "SRC-IP-CIDR", "GEOIP"):
        rule_str += ",no-resolve"
    return rule_str


def get_enabled_ui_rules(db_path: str, profile_id: Optional[int] = None) -> List[str]:
    """Read enabled UI rules from FlClash database.sqlite in Clash rule format.

    Supports both modern FlClash schema (`rule_action`, `rule_target`, `disabled_rules`)
    and legacy schema (`type`, `target`, `disabled`).
    """
    if not os.path.isfile(db_path):
        return []
    conn = connect_sqlite_ro(db_path)
    try:
        cols = {
            row[1]
            for row in conn.execute("PRAGMA table_info(rules)").fetchall()
        }
        if not cols:
            return []

        rules: List[str] = []
        if "rule_action" in cols and "rule_target" in cols:
            has_disabled_tbl = bool(
                conn.execute(
                    "SELECT 1 FROM sqlite_master WHERE type='table' AND name='disabled_rules'"
                ).fetchone()
            )
            disabled_ids = set()
            if has_disabled_tbl:
                if profile_id is not None:
                    disabled_ids = {
                        r[0]
                        for r in conn.execute(
                            "SELECT rule_id FROM disabled_rules WHERE profile_id = ?",
                            (profile_id,),
                        ).fetchall()
                    }
                else:
                    disabled_ids = {
                        r[0]
                        for r in conn.execute(
                            "SELECT rule_id FROM disabled_rules"
                        ).fetchall()
                    }

            has_provider = "rule_provider" in cols
            has_order = "order" in cols
            prov_expr = "rule_provider" if has_provider else "NULL"
            order_sql = 'ORDER BY "order" ASC, id DESC' if has_order else "ORDER BY id DESC"

            if profile_id is not None and "profile_id" in cols:
                rows = conn.execute(
                    f"SELECT id, rule_action, content, rule_target, no_resolve, {prov_expr} "
                    f"FROM rules WHERE profile_id IS NULL OR profile_id = ? {order_sql}",
                    (profile_id,),
                ).fetchall()
            else:
                rows = conn.execute(
                    f"SELECT id, rule_action, content, rule_target, no_resolve, {prov_expr} "
                    f"FROM rules {order_sql}"
                ).fetchall()

            for rid, rtype, rcontent, target, no_resolve, rprovider in rows:
                if rid in disabled_ids:
                    continue
                rule_str = _format_rule_string(
                    rtype, rcontent, target, no_resolve=no_resolve, rule_provider=rprovider
                )
                if rule_str and rule_str not in rules:
                    rules.append(rule_str)
            return rules

        # Legacy schema fallback
        rows = conn.execute(
            "SELECT type, content, target, no_resolve FROM rules WHERE disabled = 0"
        ).fetchall()
        for rtype, rcontent, target, no_resolve in rows:
            rule_str = _format_rule_string(rtype, rcontent, target, no_resolve=no_resolve)
            if rule_str and rule_str not in rules:
                rules.append(rule_str)
        return rules
    except sqlite3.Error:
        return []
    finally:
        conn.close()


def _parse_sync_block(content: str) -> Tuple[bool, str, str, str, List[str]]:
    """Split script content around BEGIN/END SYNCED_UI_RULES markers."""
    if BEGIN_SYNC_MARKER not in content or END_SYNC_MARKER not in content:
        return False, content, "", "", []
    b_idx = content.index(BEGIN_SYNC_MARKER)
    e_idx = content.index(END_SYNC_MARKER)
    if e_idx < b_idx:
        return False, content, "", "", []
    b_line_end = content.find("\n", b_idx)
    if b_line_end == -1:
        b_line_end = len(content)
    else:
        b_line_end += 1
    e_line_start = content.rfind("\n", 0, e_idx) + 1
    before = content[:b_line_end]
    inner = content[b_line_end:e_line_start]
    after = content[e_line_start:]
    current_rules = re.findall(r'["\']([^"\']+)["\']', inner)
    return True, before, inner, after, current_rules


def get_ui_rules_drift(
    db_path: str, script_path: str, profile_id: Optional[int] = None
) -> Dict[str, Any]:
    """Compare SQLite enabled UI rules against the script's SYNCED_UI_RULES block."""
    if not os.path.isfile(script_path) or not os.path.isfile(db_path):
        return {
            "in_sync": True,
            "has_markers": False,
            "added": [],
            "removed": [],
            "desired_managed": [],
            "current_managed": [],
        }
    with open(script_path, "r", encoding="utf-8") as f:
        content = f.read()

    enabled = get_enabled_ui_rules(db_path, profile_id=profile_id)
    has_markers, before, _inner, after, current_managed = _parse_sync_block(content)
    if has_markers:
        outside = before + "\n" + after
        desired_managed = [
            r for r in enabled if f'"{r}"' not in outside and f"'{r}'" not in outside
        ]
        added = [r for r in desired_managed if r not in current_managed]
        removed = [r for r in current_managed if r not in desired_managed]
        in_sync = current_managed == desired_managed
        return {
            "in_sync": in_sync,
            "has_markers": True,
            "added": added,
            "removed": removed,
            "desired_managed": desired_managed,
            "current_managed": current_managed,
        }

    added = [r for r in enabled if r not in content]
    return {
        "in_sync": len(added) == 0,
        "has_markers": False,
        "added": added,
        "removed": [],
        "desired_managed": enabled,
        "current_managed": [],
    }


def find_unsynced_ui_rules(
    db_path: str, script_path: str, profile_id: Optional[int] = None
) -> List[str]:
    drift = get_ui_rules_drift(db_path, script_path, profile_id=profile_id)
    return list(drift["added"])


def sync_ui_rules_into_script(
    db_path: str, script_path: str, profile_id: Optional[int] = None
) -> Tuple[int, List[str]]:
    """Declaratively sync enabled SQLite UI rules into SYNCED_UI_RULES (or append for legacy scripts)."""
    if not os.path.isfile(script_path) or not os.path.isfile(db_path):
        return 0, []

    with open(script_path, "r", encoding="utf-8") as f:
        content = f.read()

    drift = get_ui_rules_drift(db_path, script_path, profile_id=profile_id)
    if drift["in_sync"]:
        return 0, []

    has_markers, before, _inner, after, _current = _parse_sync_block(content)
    if has_markers:
        desired = drift["desired_managed"]
        insert_lines = "".join(f'  "{r}",\n' for r in desired)
        new_content = before + insert_lines + after
        changed = list(drift["added"]) + [f"-{r}" for r in drift["removed"]]
        change_count = len(changed) if changed else len(desired)
    else:
        missing = drift["added"]
        if not missing:
            return 0, []
        insert_lines = "".join(f'  "{r}",\n' for r in missing)
        if END_SYNC_MARKER in content:
            idx = content.index(END_SYNC_MARKER)
            line_start = content.rfind("\n", 0, idx) + 1
            new_content = content[:line_start] + insert_lines + content[line_start:]
        else:
            m = re.search(
                r"const\s+(?:CUSTOM_TOP_RULES|DIRECT_RULES)\s*=\s*\[(.*?)\];",
                content,
                re.S,
            )
            if not m:
                return 0, []
            inner = m.group(1)
            if inner.strip() == "":
                replacement = f"\n{insert_lines}"
            else:
                sep = "" if inner.endswith("\n") else "\n"
                replacement = f"{inner}{sep}{insert_lines}"
            new_content = content[: m.start(1)] + replacement + content[m.end(1) :]
        changed = list(missing)
        change_count = len(missing)

    with open(script_path, "w", encoding="utf-8") as f:
        f.write(new_content)
    try:
        os.chmod(script_path, 0o600)
    except OSError:
        pass
    return change_count, changed


def get_active_profile_id(plist_path: Optional[str] = None) -> Optional[int]:
    """Read FlClash's currently active profile ID from macOS UserDefaults plist."""
    if platform.system() != "Darwin" and not plist_path:
        return None
    path = os.path.expanduser(
        plist_path or "~/Library/Preferences/com.follow.clash.plist"
    )
    if not os.path.isfile(path):
        return None
    try:
        with open(path, "rb") as f:
            prefs = plistlib.load(f)
        raw_cfg = prefs.get("flutter.config")
        if isinstance(raw_cfg, str):
            cfg = json.loads(raw_cfg)
        elif isinstance(raw_cfg, dict):
            cfg = raw_cfg
        else:
            return None
        pid = cfg.get("currentProfileId")
        return int(pid) if pid is not None else None
    except Exception:
        return None


def find_profile(db_path: str, profile_id: Optional[int] = None, profile_label: Optional[str] = None) -> Optional[Dict[str, Any]]:
    if not os.path.isfile(db_path):
        return None
    conn = connect_sqlite_ro(db_path)
    try:
        rows = conn.execute(
            "SELECT id, type, label, extend_type, script_id, selected_map, last_update_date FROM profiles"
        ).fetchall()
    finally:
        conn.close()

    for r in rows:
        pid, ptype, label, extend_type, script_id, selected_map, last_update = r
        if profile_id is not None and pid == profile_id:
            return _profile_dict(r)
        if profile_label is not None and label == profile_label:
            return _profile_dict(r)
    if profile_id is None and profile_label is None and rows:
        # Prefer profile referencing US ISP script or first url profile
        for r in rows:
            if r[5] and "美国ISP" in str(r[5]):
                return _profile_dict(r)
        return _profile_dict(rows[0])
    return None


def _profile_dict(row: tuple) -> Dict[str, Any]:
    pid, ptype, label, extend_type, script_id, selected_map, last_update = row
    sm = {}
    if selected_map:
        try:
            sm = json.loads(selected_map)
        except Exception:
            sm = {}
    return {
        "id": pid,
        "type": ptype,
        "label": label,
        "extend_type": extend_type,
        "script_id": script_id,
        "selected_map": sm,
        "last_update_date": last_update,
        "last_update_iso": datetime.datetime.fromtimestamp(last_update).isoformat()
        if isinstance(last_update, (int, float)) and last_update > 0
        else None,
    }


def is_flclash_running() -> bool:
    if platform.system() == "Darwin":
        return subprocess.run(["pgrep", "-x", "FlClash"], capture_output=True).returncode == 0
    return subprocess.run(["pgrep", "-f", "FlClash"], capture_output=True).returncode == 0


def escape_applescript(text: str) -> str:
    return text.replace("\\", "\\\\").replace('"', '\\"').replace("\n", " ")


def notify_macos(title: str, message: str) -> None:
    if platform.system() != "Darwin":
        return
    t = escape_applescript(title)
    m = escape_applescript(message)
    try:
        subprocess.run(
            ["osascript", "-e", f'display notification "{m}" with title "{t}"'],
            check=False,
            capture_output=True,
            timeout=5,
        )
    except Exception:
        pass
