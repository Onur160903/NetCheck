import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from netcheck import MESSAGES, as_text, baseline, exit_code, report

GOOD = {"tcp": "tcp_ok", "localhost": "local_ok", "route": "via_router", "dns": "dns_skipped"}


def launch(*args):
    return subprocess.run(
        [sys.executable, "-B", "-X", "utf8", str(Path(__file__).with_name("netcheck.py")), *args],
        capture_output=True, encoding="utf-8", timeout=20,
    )


class ReportTests(unittest.TestCase):
    def test_change_with_action(self):
        changed = dict(GOOD, route="no_default")
        doc = report(changed, GOOD)
        self.assertEqual(list(doc["changes"]), ["route"])
        text = as_text(doc)
        self.assertIn("Prüfe Netzwerkverbindung", text)
        self.assertIn("Vorher", text)
        self.assertIn("Jetzt", text)
        self.assertEqual(exit_code(changed), 1)
        self.assertEqual(exit_code(GOOD), 0)

    def test_dns_choice_is_explained(self):
        doc = report(dict(GOOD, dns="dns_ok"), GOOD)
        self.assertIn("Auswahl des DNS-Tests", as_text(doc))

    def test_error_codes_have_advice(self):
        for key, statuses in MESSAGES.items():
            for code, (status, _, advice) in statuses.items():
                with self.subTest(key=key, code=code):
                    data = {**GOOD, key: code}
                    self.assertIn(status, as_text(report(data)))
                    if status not in {"OK", "AUS"}:
                        self.assertTrue(advice)
                        self.assertEqual(exit_code(data), 1)

    def test_invalid_or_sensitive_codes_are_rejected(self):
        for key, value in [("route", "192.0.2.1"), ("tcp", []), ("dns", "via_router"), ("name", "private")]:
            with self.subTest(key=key), self.assertRaises(ValueError):
                report({**GOOD, key: value})

    def test_save_compare_and_refuse_overwrite(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder, "first.json")
            result = launch("--save", path, "--json")
            self.assertIn(result.returncode, {0, 1})
            raw = path.read_bytes()
            doc = json.loads(result.stdout)
            self.assertEqual(doc, json.loads(raw))
            self.assertEqual(set(doc), {"schema", "checks"})
            self.assertEqual(set(doc["checks"]), set(GOOD))
            self.assertEqual(baseline(path)["dns"], "dns_skipped")
            again = launch("--compare", path, "--json")
            self.assertIn(again.returncode, {0, 1})
            self.assertIn("changes", json.loads(again.stdout))
            self.assertEqual(launch("--save", path).returncode, 2)
            self.assertEqual(raw, path.read_bytes())

    def test_reject_bad_baseline_without_echo(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder, "personal-file.json")
            path.write_text('{"private":"not-for-sharing"}')
            result = launch("--compare", path)
            self.assertEqual(result.returncode, 2)
            self.assertNotIn("not-for-sharing", result.stderr)
            self.assertNotIn("personal-file", result.stderr)
            self.assertFalse(result.stdout)
            path.write_text("x" * 8193)
            with self.assertRaises(ValueError):
                baseline(path)

    def test_ignore_untrusted_previous_details(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder, "previous.json")
            doc = {**report(GOOD), "changes": {"dns": "private text"}}
            path.write_text(json.dumps(doc), encoding="utf-16")
            result = report(GOOD, baseline(path))
            self.assertEqual(result["changes"], {})
            self.assertNotIn("private text", as_text(result))
