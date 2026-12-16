"""Unified CLI entrypoint for flclash_ctl."""

import argparse
import json
import sys
from typing import List, Optional

from . import __version__
from .diagnose import (
    print_diagnose_all_report,
    print_diagnose_report,
    run_diagnose,
    run_diagnose_all,
)
from .dry_run import print_dry_run_report, run_dry_run
from .guard import (
    guard_add_profile,
    guard_backup,
    guard_install,
    guard_pause,
    guard_remove_profile,
    guard_run,
    guard_status,
    guard_uninstall,
)
from .installer import install_or_restore
from .live_check import print_live_report, run_verify_live
from .probe import probe_isp_from_script


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="flclash_ctl",
        description=f"FlClash Static Residential US ISP Chain Proxy CLI (v{__version__})",
    )
    parser.add_argument("--version", action="version", version=f"flclash_ctl {__version__}")
    sub = parser.add_subparsers(dest="cmd", required=True)

    # dry-run
    p_dry = sub.add_parser("dry-run", help="Execute override JS via node and validate graph/placeholders")
    p_dry.add_argument("--profile", required=True, help="Path to FlClash profile YAML")
    p_dry.add_argument("--script", required=True, help="Path to FlClash override JS script")
    p_dry.add_argument("--allow-placeholders", action="store_true", help="Allow template placeholders")
    p_dry.add_argument("--json", action="store_true", dest="as_json", help="Emit JSON output")

    # verify-live
    p_live = sub.add_parser("verify-live", help="End-to-end live routing & 3-state verdict check")
    p_live.add_argument("--proxy", default="http://127.0.0.1:7890", help="Local FlClash HTTP proxy URL")
    p_live.add_argument("--expected-ip", default=None, help="Expected static residential ISP exit IP")
    p_live.add_argument("--script", default=None, help="Optional JS script for auto-probe on mismatch")
    p_live.add_argument("--no-auto-probe", action="store_true", help="Disable automatic ISP handshake probe")
    p_live.add_argument("--json", action="store_true", dest="as_json", help="Emit JSON output")

    # probe-isp
    p_probe = sub.add_parser("probe-isp", help="Probe SOCKS5/HTTP auth directly and via transit proxy")
    p_probe.add_argument("--script", required=True, help="Path to local JS script holding US_ISP_CONFIG")
    p_probe.add_argument("--via-proxy", default="http://127.0.0.1:7890", help="Local transit HTTP proxy")
    p_probe.add_argument("--timeout", type=float, default=8.0, help="Socket timeout in seconds")
    p_probe.add_argument("--json", action="store_true", dest="as_json", help="Emit JSON output")

    # diagnose
    p_diag = sub.add_parser("diagnose", help="Single-shot 5-layer read-only diagnostic check")
    p_diag.add_argument("--clash-dir", default=None, help="Override FlClash data directory")
    p_diag.add_argument("--persist-dir", default=None, help="Override persistence vault directory")
    p_diag.add_argument("--profile-id", type=int, default=None, help="Target profile ID")
    p_diag.add_argument("--profile-label", default=None, help="Target profile label (e.g. bigme)")
    p_diag.add_argument("--all", action="store_true", dest="diagnose_all", help="Diagnose all guarded profiles")
    p_diag.add_argument("--json", action="store_true", dest="as_json", help="Emit JSON output")

    # install
    p_inst = sub.add_parser("install", help="Atomically backup, sync rules, dry-run, bind script & restart")
    p_inst.add_argument("--profile-id", type=int, default=None)
    p_inst.add_argument("--profile-label", default=None)
    p_inst.add_argument("--script", default=None, help="Source JS script path")
    p_inst.add_argument("--script-id", type=int, default=None)
    p_inst.add_argument("--label", default="美国ISP 链式自动择优")
    p_inst.add_argument("--no-sync-rules", action="store_true")
    p_inst.add_argument("--defer-restart", action="store_true", help="Update SQLite without restarting FlClash")
    p_inst.add_argument("--clash-dir", default=None)

    # restore
    p_rest = sub.add_parser("restore", help="One-click restore from persistence vault & restart FlClash")
    p_rest.add_argument("--persist-dir", default=None)

    # guard
    p_guard = sub.add_parser("guard", help="Manage persistent vault & macOS LaunchAgent auto-heal guard")
    gsub = p_guard.add_subparsers(dest="guard_cmd", required=True)

    g_inst = gsub.add_parser("install", help="Configure vault and load macOS LaunchAgent")
    g_inst.add_argument("--profile-id", type=int, default=None)
    g_inst.add_argument("--profile-label", default=None)
    g_inst.add_argument("--script-id", type=int, default=None)
    g_inst.add_argument("--clash-dir", default=None)
    g_inst.add_argument("--persist-dir", default=None)

    g_add = gsub.add_parser("add-profile", help="Add an additional guarded profile to extra_profiles")
    g_add.add_argument("--profile-id", type=int, default=None)
    g_add.add_argument("--profile-label", default=None)
    g_add.add_argument("--script-id", type=int, default=None)
    g_add.add_argument("--label", default=None, dest="script_label")
    g_add.add_argument("--persist-dir", default=None)

    g_rem = gsub.add_parser("remove-profile", help="Remove an extra guarded profile from config.json")
    g_rem.add_argument("--profile-id", type=int, default=None)
    g_rem.add_argument("--profile-label", default=None)
    g_rem.add_argument("--persist-dir", default=None)

    for name in ("uninstall", "status", "run", "backup", "pause", "resume"):
        gp = gsub.add_parser(name)
        gp.add_argument("--persist-dir", default=None)

    return parser


def main(argv: Optional[List[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.cmd == "dry-run":
        ok, rep = run_dry_run(
            args.profile,
            args.script,
            allow_placeholders=args.allow_placeholders,
        )
        if args.as_json:
            print(json.dumps(rep, ensure_ascii=False, indent=2))
        else:
            print_dry_run_report(rep)
        return 0 if ok else 1

    if args.cmd == "verify-live":
        rep = run_verify_live(
            proxy=args.proxy,
            expected_ip=args.expected_ip,
            script_path=args.script,
            auto_probe=not args.no_auto_probe,
        )
        if args.as_json:
            print(json.dumps(rep, ensure_ascii=False, indent=2))
        else:
            print_live_report(rep)
        return 0 if rep["passed"] else 1

    if args.cmd == "probe-isp":
        rep = probe_isp_from_script(
            args.script,
            via_proxy=args.via_proxy,
            timeout=args.timeout,
        )
        if args.as_json:
            print(json.dumps(rep, ensure_ascii=False, indent=2))
        else:
            print(
                f"ISP Probe ({rep.get('protocol')}://{rep.get('server')}:{rep.get('port')}): "
                f"verdict={rep.get('verdict')} code={rep.get('error_code')}"
            )
            if rep.get("direct"):
                print(f"  direct : {rep['direct'].get('status')} - {rep['direct'].get('detail')}")
            if rep.get("chained"):
                print(f"  chained: {rep['chained'].get('status')} - {rep['chained'].get('detail')}")
        return 0 if rep.get("verdict") in ("OK", "OK_VIA_CHAIN_ONLY") else 1

    if args.cmd == "diagnose":
        if args.diagnose_all:
            rep = run_diagnose_all(
                clash_dir=args.clash_dir,
                persist_dir=args.persist_dir,
            )
            if args.as_json:
                print(json.dumps(rep, ensure_ascii=False, indent=2))
            else:
                print_diagnose_all_report(rep)
            return 0 if rep["healthy"] else 1
        rep = run_diagnose(
            clash_dir=args.clash_dir,
            persist_dir=args.persist_dir,
            profile_id=args.profile_id,
            profile_label=args.profile_label,
        )
        if args.as_json:
            print(json.dumps(rep, ensure_ascii=False, indent=2))
        else:
            print_diagnose_report(rep)
        return 0 if rep["healthy"] else 1

    if args.cmd == "install":
        res = install_or_restore(
            profile_id=args.profile_id,
            profile_label=args.profile_label,
            script_path=args.script,
            script_id=args.script_id,
            script_label=args.label,
            sync_rules=not args.no_sync_rules,
            defer_restart=args.defer_restart,
            clash_dir=args.clash_dir,
        )
        print(json.dumps(res, ensure_ascii=False, indent=2))
        return 0

    if args.cmd == "restore":
        return guard_run(persist_dir=args.persist_dir, force_restore=True)

    if args.cmd == "guard":
        gcmd = args.guard_cmd
        if gcmd == "install":
            res = guard_install(
                profile_id=args.profile_id,
                profile_label=args.profile_label,
                script_id=args.script_id,
                clash_dir=args.clash_dir,
                persist_dir=args.persist_dir,
            )
            print(json.dumps(res, ensure_ascii=False, indent=2))
            return 0
        if gcmd == "add-profile":
            res = guard_add_profile(
                profile_id=args.profile_id,
                profile_label=args.profile_label,
                script_id=args.script_id,
                script_label=args.script_label,
                persist_dir=args.persist_dir,
            )
            print(json.dumps(res, ensure_ascii=False, indent=2))
            return 0
        if gcmd == "remove-profile":
            res = guard_remove_profile(
                profile_id=args.profile_id,
                profile_label=args.profile_label,
                persist_dir=args.persist_dir,
            )
            print(json.dumps(res, ensure_ascii=False, indent=2))
            return 0
        if gcmd == "uninstall":
            guard_uninstall(persist_dir=args.persist_dir)
            return 0
        if gcmd == "status":
            print(json.dumps(guard_status(persist_dir=args.persist_dir), ensure_ascii=False, indent=2))
            return 0
        if gcmd == "run":
            return guard_run(persist_dir=args.persist_dir, force_restore=False)
        if gcmd == "backup":
            guard_backup(persist_dir=args.persist_dir, force=True)
            return 0
        if gcmd == "pause":
            guard_pause(persist_dir=args.persist_dir, pause=True)
            return 0
        if gcmd == "resume":
            guard_pause(persist_dir=args.persist_dir, pause=False)
            return 0

    return 1
