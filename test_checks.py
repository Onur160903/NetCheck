import sys
import unittest

import checks


class LocalChecks(unittest.TestCase):
    def test_real_tcp_exchange(self):
        self.assertEqual(checks.loopback(), "tcp_ok")

    def test_local_name(self):
        self.assertEqual(checks.resolve(True), "local_ok")

    def test_read_system_routes(self):
        if sys.platform == "win32" or sys.platform.startswith("linux"):
            self.assertIn(checks.route(), {"via_router", "direct_route", "mixed_routes", "no_default"})
        else:
            self.assertEqual(checks.route(), "route_unknown")

    def test_default_skips_public_query(self):
        self.assertEqual(checks.diagnose()["dns"], "dns_skipped")


class RouteFormats(unittest.TestCase):
    # Hand-written examples use documentation networks and generic interface names.
    direct = "0.0.0.0 0.0.0.0 Auf Verbindung 192.0.2.10 30\n"
    via = "0.0.0.0 0.0.0.0 192.0.2.1 192.0.2.10 4\n"
    header = "Iface Destination Gateway Flags RefCnt Use Metric Mask MTU Window IRTT\n"

    def test_windows_ignores_persistent_routes(self):
        table = "127.0.0.0 255.0.0.0 On-link 127.0.0.1 1\n0.0.0.0 0.0.0.0 192.0.2.1 5\n"
        self.assertEqual(checks.windows_routes(table), "no_default")

    def test_windows_metric_and_localized_direct(self):
        self.assertEqual(checks.windows_routes(self.direct), "direct_route")
        self.assertEqual(checks.windows_routes(self.via + self.direct), "via_router")
        tie = self.direct.replace(" 30", " 4") + self.via
        self.assertEqual(checks.windows_routes(tie), "mixed_routes")

    def test_linux_gateway_and_link(self):
        row = "eth0 00000000 010200C0 0003 0 0 100 00000000 0 0 0\n"
        self.assertEqual(checks.linux_routes(self.header + row), "via_router")
        direct = "dev0 00000000 00000000 0001 0 0 10 00000000 0 0 0\n"
        self.assertEqual(checks.linux_routes(self.header + row + direct), "direct_route")

    def test_linux_ignores_rejected_inactive_and_specific_routes(self):
        rows = ("eth0 00000000 010200C0 0203 0 0 2 00000000\n"
                "eth0 00000000 010200C0 0002 0 0 3 00000000\n"
                "eth0 00000000 010200C0 0003 0 0 4 00000080\n")
        self.assertEqual(checks.linux_routes(self.header + rows), "no_default")

    def test_unrecognized_tables_do_not_claim_absent_default(self):
        self.assertEqual(checks.windows_routes("unrecognized"), "route_unknown")
        self.assertEqual(checks.linux_routes(self.header + "short"), "route_unknown")
        self.assertEqual(checks.linux_routes("unrecognized"), "route_unknown")
