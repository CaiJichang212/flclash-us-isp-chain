"""Environment detection, safe SQLite helpers, JS metadata parsing, and rule syncing."""

import datetime
import json
import os
import platform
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
    "IP_CIDR": "IP-CIDR",
    "IP_CIDR6": "IP-CIDR6",
    "SRC_IP_CIDR": "SRC-IP-CIDR",
    "GEOIP": "GEOIP",
    "GEOSITE": "GEOSITE",
    "PROCESS_NAME": "PROCESS-NAME",
}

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


def get_enabled_ui_rules(db_path: str) -> List[str]:
    """Read enabled global UI rules from FlClash database.sqlite in Clash rule format."""
    if not os.path.isfile(db_path):
        return []
    conn = connect_sqlite_ro(db_path)
    try:
        rows = conn.execute(
            "SELECT type, content, target, no_resolve FROM rules WHERE disabled = 0"
        ).fetchall()
    except sqlite3.Error:
        return []
    finally:
        conn.close()

    rules: List[str] = []
    for rtype, rcontent, target, no_resolve in rows:
        mapped = RULE_TYPE_MAP.get(rtype)
        if not mapped or not rcontent or not target:
            continue
        rule_str = f"{mapped},{rcontent},{target}"
        if no_resolve and mapped in ("IP-CIDR", "IP-CIDR6", "SRC-IP-CIDR"):
            rule_str += ",no-resolve"
        if rule_str not in rules:
            rules.append(rule_str)
    return rules


def find_unsynced_ui_rules(db_path: str, script_path: str) -> List[str]:
    if not os.path.isfile(script_path) or not os.path.isfile(db_path):
        return []
    with open(script_path, "r", encoding="utf-8") as f:
        content = f.read()
    return [r for r in get_enabled_ui_rules(db_path) if r not in content]


def sync_ui_rules_into_script(db_path: str, script_path: str) -> Tuple[int, List[str]]:
    """Idempotently sync enabled SQLite UI rules into CUSTOM_TOP_RULES or legacy DIRECT_RULES."""
    missing = find_unsynced_ui_rules(db_path, script_path)
    if not missing:
        return 0, []

    with open(script_path, "r", encoding="utf-8") as f:
        content = f.read()

    insert_lines = "".join(f'  "{r}",\n' for r in missing)

    # Priority 1: Explicit sync marker inside CUSTOM_TOP_RULES (v1.2+ template)
    end_marker = "// END:SYNCED_UI_RULES"
    if end_marker in content:
        idx = content.index(end_marker)
        line_start = content.rfind("\n", 0, idx) + 1
        new_content = content[:line_start] + insert_lines + content[line_start:]
    else:
        # Priority 2: CUSTOM_TOP_RULES = [...] or legacy DIRECT_RULES = [...]
        m = re.search(r"const\s+(?:CUSTOM_TOP_RULES|DIRECT_RULES)\s*=\s*\[(.*?)\];", content, re.S)
        if not m:
            return 0, []
        inner = m.group(1)
        if inner.strip() == "":
            replacement = f"\n{insert_lines}"
        else:
            sep = "" if inner.endswith("\n") else "\n"
            replacement = f"{inner}{sep}{insert_lines}"
        new_content = content[: m.start(1)] + replacement + content[m.end(1) :]

    with open(script_path, "w", encoding="utf-8") as f:
        f.write(new_content)
    try:
        os.chmod(script_path, 0o600)
    except OSError:
        pass
    return len(missing), missing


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
