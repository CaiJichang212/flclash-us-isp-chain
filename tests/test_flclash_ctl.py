"""Pure-stdlib regression test suite for flclash_ctl (v1.4)."""

import json
import os
import plistlib
import sqlite3
import sys
import tempfile
import unittest
from unittest import mock

SKILL_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(SKILL_ROOT, "scripts"))

from flclash_ctl import diagnose, dry_run, env, guard, installer  # noqa: E402


SAMPLE_SCRIPT = """// test override script
const US_ISP_CONFIG = {
  name: "🇺🇸美国静态住宅ISP",
  type: "socks5",
  server: "198.51.100.10",
  port: 20001,
  username: "u",
  password: "p",
  udp: true,
};
const GROUP_US_ISP = "美国ISP";
const GROUP_AUTO_FAILOVER = "🇺🇸美国ISP-自动容灾";
const CUSTOM_TOP_RULES = [
  "AND,((DST-PORT,443),(NETWORK,UDP)),REJECT",
  "DOMAIN-SUFFIX,already-static.com,DIRECT",
  // BEGIN:SYNCED_UI_RULES
  // END:SYNCED_UI_RULES
];
function main(config) { return config; }
"""


def _init_modern_db(db_path: str) -> None:
    conn = sqlite3.connect(db_path)
    conn.execute(
        """
        CREATE TABLE profiles (
            id INTEGER PRIMARY KEY,
            type TEXT NOT NULL,
            label TEXT NOT NULL,
            extend_type TEXT NOT NULL,
            script_id INTEGER,
            selected_map TEXT NOT NULL,
            last_update_date INTEGER
        )
        """
    )
    conn.execute(
        """
        CREATE TABLE scripts (
            id INTEGER PRIMARY KEY,
            label TEXT NOT NULL,
            last_update_time INTEGER NOT NULL,
            url TEXT,
            "order" INTEGER
        )
        """
    )
    conn.execute(
        """
        CREATE TABLE rules (
            id INTEGER PRIMARY KEY,
            profile_id INTEGER,
            rule_action TEXT NOT NULL,
            content TEXT,
            rule_target TEXT,
            rule_provider TEXT,
            sub_rule TEXT,
            no_resolve INTEGER NOT NULL DEFAULT 0,
            src INTEGER NOT NULL DEFAULT 0,
            "order" TEXT
        )
        """
    )
    conn.execute(
        """
        CREATE TABLE disabled_rules (
            profile_id INTEGER NOT NULL,
            rule_id INTEGER NOT NULL,
            PRIMARY KEY (profile_id, rule_id)
        )
        """
    )
    conn.execute(
        "INSERT INTO profiles VALUES (100, 'url', 'bigme', 'script', 900, '{}', 1700000000)"
    )
    conn.execute(
        "INSERT INTO profiles VALUES (200, 'url', 'vps', 'script', 901, '{}', 1700000000)"
    )
    conn.execute(
        "INSERT INTO rules VALUES (1, NULL, 'DOMAIN_SUFFIX', 'already-static.com', 'DIRECT', NULL, NULL, 0, 0, 'Zx')"
    )
    conn.execute(
        "INSERT INTO rules VALUES (2, NULL, 'DOMAIN_SUFFIX', 'hf-mirror.com', 'DIRECT', NULL, NULL, 0, 0, 'Zv')"
    )
    conn.execute(
        "INSERT INTO rules VALUES (3, NULL, 'IP_CIDR', '203.0.113.53/32', 'DIRECT', NULL, NULL, 1, 0, 'Zw')"
    )
    conn.execute(
        "INSERT INTO rules VALUES (4, 999, 'DOMAIN_SUFFIX', 'other-profile.com', 'DIRECT', NULL, NULL, 0, 0, 'Zu')"
    )
    conn.commit()
    conn.close()


def _init_legacy_db(db_path: str) -> None:
    conn = sqlite3.connect(db_path)
    conn.execute(
        """
        CREATE TABLE rules (
            id INTEGER PRIMARY KEY,
            type TEXT,
            content TEXT,
            target TEXT,
            no_resolve INTEGER DEFAULT 0,
            disabled INTEGER DEFAULT 0
        )
        """
    )
    conn.execute("INSERT INTO rules VALUES (1, 'DOMAIN_SUFFIX', 'legacy.example', 'DIRECT', 0, 0)")
    conn.execute("INSERT INTO rules VALUES (2, 'DOMAIN_SUFFIX', 'disabled.example', 'DIRECT', 0, 1)")
    conn.commit()
    conn.close()


class TestFlClashCtl(unittest.TestCase):
    def test_modern_and_legacy_schema_rule_read_and_declarative_sync(self):
        with tempfile.TemporaryDirectory() as td:
            db = os.path.join(td, "database.sqlite")
            js = os.path.join(td, "900.js")
            _init_modern_db(db)
            with open(js, "w", encoding="utf-8") as f:
                f.write(SAMPLE_SCRIPT)

            enabled = env.get_enabled_ui_rules(db, profile_id=100)
            self.assertEqual(
                enabled,
                [
                    "DOMAIN-SUFFIX,hf-mirror.com,DIRECT",
                    "IP-CIDR,203.0.113.53/32,DIRECT,no-resolve",
                    "DOMAIN-SUFFIX,already-static.com,DIRECT",
                ],
            )

            cnt, changed = env.sync_ui_rules_into_script(db, js, profile_id=100)
            self.assertEqual(cnt, 2)
            self.assertEqual(
                changed,
                [
                    "DOMAIN-SUFFIX,hf-mirror.com,DIRECT",
                    "IP-CIDR,203.0.113.53/32,DIRECT,no-resolve",
                ],
            )
            self.assertTrue(env.get_ui_rules_drift(db, js, profile_id=100)["in_sync"])
            self.assertEqual(env.sync_ui_rules_into_script(db, js, profile_id=100), (0, []))

            # Disable rule 2 via disabled_rules -> declarative sync removes it
            conn = sqlite3.connect(db)
            conn.execute("INSERT INTO disabled_rules VALUES (100, 2)")
            conn.commit()
            conn.close()

            cnt2, changed2 = env.sync_ui_rules_into_script(db, js, profile_id=100)
            self.assertEqual(cnt2, 1)
            self.assertEqual(changed2, ["-DOMAIN-SUFFIX,hf-mirror.com,DIRECT"])
            with open(js, "r", encoding="utf-8") as f:
                self.assertNotIn("hf-mirror.com", f.read())

            # Legacy schema fallback
            legacy_db = os.path.join(td, "legacy.sqlite")
            _init_legacy_db(legacy_db)
            self.assertEqual(
                env.get_enabled_ui_rules(legacy_db),
                ["DOMAIN-SUFFIX,legacy.example,DIRECT"],
            )

    def test_installer_dry_run_failure_and_exception_rollback(self):
        with tempfile.TemporaryDirectory() as td:
            os.makedirs(os.path.join(td, "scripts"))
            os.makedirs(os.path.join(td, "profiles"))
            db = os.path.join(td, "database.sqlite")
            js = os.path.join(td, "scripts", "900.js")
            prof_yaml = os.path.join(td, "profiles", "100.yaml")
            _init_modern_db(db)
            with open(js, "w", encoding="utf-8") as f:
                f.write(SAMPLE_SCRIPT)
            with open(prof_yaml, "w", encoding="utf-8") as f:
                f.write("proxies: []\n")

            # Case 1: run_dry_run returns False
            with mock.patch.object(
                installer, "run_dry_run", return_value=(False, {"errors": ["bad"], "warnings": []})
            ), mock.patch.object(installer, "print_dry_run_report"):
                with self.assertRaises(RuntimeError):
                    installer.install_or_restore(
                        profile_id=100, script_id=900, defer_restart=True, clash_dir=td
                    )
            with open(js, "r", encoding="utf-8") as f:
                self.assertEqual(f.read(), SAMPLE_SCRIPT)

            # Case 2: run_dry_run raises FileNotFoundError (e.g. missing node)
            with mock.patch.object(
                installer, "run_dry_run", side_effect=FileNotFoundError("node")
            ):
                with self.assertRaises(FileNotFoundError):
                    installer.install_or_restore(
                        profile_id=100, script_id=900, defer_restart=True, clash_dir=td
                    )
            with open(js, "r", encoding="utf-8") as f:
                self.assertEqual(f.read(), SAMPLE_SCRIPT)

    def test_find_node_bin_under_minimal_path(self):
        with mock.patch.dict(os.environ, {"PATH": "/usr/bin:/bin"}, clear=False):
            found = dry_run._find_node_bin()
            self.assertTrue(os.path.isfile(found) or found == "node")

    def test_active_profile_id_plist_reader(self):
        with tempfile.TemporaryDirectory() as td:
            plist = os.path.join(td, "com.follow.clash.plist")
            with open(plist, "wb") as f:
                plistlib.dump({"flutter.config": json.dumps({"currentProfileId": 370177860456943616})}, f)
            self.assertEqual(env.get_active_profile_id(plist), 370177860456943616)

    def test_multi_profile_guard_and_add_remove(self):
        with tempfile.TemporaryDirectory() as td:
            cdir = os.path.join(td, "clash")
            pdir = os.path.join(td, "persist")
            os.makedirs(os.path.join(cdir, "scripts"))
            os.makedirs(pdir)
            db = os.path.join(cdir, "database.sqlite")
            js1 = os.path.join(cdir, "scripts", "900.js")
            js2 = os.path.join(cdir, "scripts", "901.js")
            cfg_yaml = os.path.join(cdir, "config.yaml")
            _init_modern_db(db)
            for js in (js1, js2):
                with open(js, "w", encoding="utf-8") as f:
                    f.write(SAMPLE_SCRIPT)
            with open(cfg_yaml, "w", encoding="utf-8") as f:
                f.write("proxy-groups:\n  - {name: Proxies}\n")  # Missing 美国ISP

            with open(os.path.join(pdir, "config.json"), "w", encoding="utf-8") as f:
                json.dump(
                    {
                        "clash_dir": cdir,
                        "profile_id": 100,
                        "profile_label": "bigme",
                        "script_id": 900,
                        "group_name": "美国ISP",
                    },
                    f,
                )

            # Add second guarded profile via guard_add_profile
            res_add = guard.guard_add_profile(profile_label="vps", persist_dir=pdir)
            self.assertEqual(res_add["action"], "added")
            self.assertEqual(res_add["extra_profiles_count"], 1)

            # Both profiles have unsynced UI rules; active profile is 200 (vps) -> restart ONLY once (for 200)
            calls = []

            def fake_install(**kwargs):
                calls.append(kwargs)
                return {
                    "profile_label": "bigme" if kwargs["profile_id"] == 100 else "vps",
                    "synced_rules_count": 2,
                    "restarted": not kwargs["defer_restart"],
                }

            with mock.patch.object(guard, "get_active_profile_id", return_value=200), mock.patch.object(
                guard, "install_or_restore", side_effect=fake_install
            ), mock.patch.object(guard, "notify_macos"):
                rc = guard.guard_run(persist_dir=pdir, force_restore=False)
                self.assertEqual(rc, 0)

            self.assertEqual(len(calls), 2)
            restarts = [c["profile_id"] for c in calls if not c["defer_restart"]]
            self.assertEqual(restarts, [200])

            # Remove extra profile
            res_rem = guard.guard_remove_profile(profile_label="vps", persist_dir=pdir)
            self.assertEqual(len(res_rem["removed"]), 1)
            self.assertEqual(res_rem["extra_profiles_count"], 0)

    def test_diagnose_inactive_profile_and_flc_e11(self):
        with tempfile.TemporaryDirectory() as td:
            cdir = os.path.join(td, "clash")
            pdir = os.path.join(td, "persist")
            os.makedirs(os.path.join(cdir, "scripts"))
            os.makedirs(pdir)
            db = os.path.join(cdir, "database.sqlite")
            js = os.path.join(cdir, "scripts", "900.js")
            cfg_yaml = os.path.join(cdir, "config.yaml")
            _init_modern_db(db)
            with open(js, "w", encoding="utf-8") as f:
                f.write(SAMPLE_SCRIPT)
            env.sync_ui_rules_into_script(db, js, profile_id=100)
            with open(cfg_yaml, "w", encoding="utf-8") as f:
                f.write("proxy-groups:\n  - {name: OtherOnly}\n")
            with open(os.path.join(pdir, "guard.log"), "w", encoding="utf-8") as f:
                f.write("[2026-12-16 17:13:47] Auto-heal failed: [Errno 2] No such file or directory: 'node'\n")

            with mock.patch.object(diagnose, "get_active_profile_id", return_value=200), mock.patch.object(
                diagnose, "_launchd_status", return_value={"plist_exists": True, "loaded": True}
            ):
                rep = diagnose.run_diagnose(clash_dir=cdir, persist_dir=pdir, profile_id=100)

            codes = [f["code"] for f in rep["findings"]]
            self.assertNotIn("FLC-E02", codes)
            self.assertIn("FLC-E11", codes)
            self.assertEqual(rep["layer3_script"]["config_yaml_checked"], "skipped(inactive_profile)")

    def test_vps_template_dry_run_passes(self):
        tpl = os.path.join(SKILL_ROOT, "resources", "vps-us-isp-chain.template.js")
        self.assertTrue(os.path.isfile(tpl))
        with tempfile.TemporaryDirectory() as td:
            prof = os.path.join(td, "vps.yaml")
            with open(prof, "w", encoding="utf-8") as f:
                f.write(
                    "proxies:\n"
                    "  - name: JP-HY2\n"
                    "    type: hysteria2\n"
                    "    server: 198.51.100.2\n"
                    "    port: 443\n"
                    "  - name: JP-Trojan\n"
                    "    type: trojan\n"
                    "    server: 198.51.100.2\n"
                    "    port: 443\n"
                    "proxy-groups:\n"
                    "  - name: AUTO\n"
                    "    type: fallback\n"
                    "    proxies: [JP-HY2, JP-Trojan]\n"
                    "  - name: PROXY\n"
                    "    type: select\n"
                    "    proxies: [AUTO, JP-HY2, JP-Trojan, DIRECT]\n"
                    "rules:\n"
                    "  - MATCH,PROXY\n"
                )
            ok, rep = dry_run.run_dry_run(prof, tpl, allow_placeholders=True)
            self.assertTrue(ok, msg=rep.get("errors"))
            self.assertEqual(rep["target_group"], "美国ISP")
            self.assertEqual(len(rep["chained_nodes"]), 5)


if __name__ == "__main__":
    unittest.main(verbosity=2)
