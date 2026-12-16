import io
import json
import os
import socket
import subprocess
import sys
import unittest
from contextlib import redirect_stdout
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import netpulse  # noqa: E402


class TcpPortTests(unittest.TestCase):
    def test_open_port(self):
        with mock.patch("netpulse.socket.create_connection") as conn:
            conn.return_value.__enter__.return_value = object()
            result = netpulse.check_tcp_port("10.0.0.1", 22)
        self.assertEqual(result["status"], "OPEN")
        self.assertEqual(result["port"], 22)
        self.assertIn("latency_ms", result)

    def test_refused_port(self):
        with mock.patch("netpulse.socket.create_connection", side_effect=ConnectionRefusedError("refused")):
            result = netpulse.check_tcp_port("10.0.0.1", 8291)
        self.assertEqual(result["status"], "CLOSED_OR_UNREACHABLE")
        self.assertIn("refused", result["error"])

    def test_timeout(self):
        with mock.patch("netpulse.socket.create_connection", side_effect=socket.timeout("timed out")):
            result = netpulse.check_tcp_port("10.0.0.1", 443)
        self.assertEqual(result["status"], "CLOSED_OR_UNREACHABLE")


class DnsTests(unittest.TestCase):
    def test_resolved(self):
        with mock.patch("netpulse.socket.gethostbyname_ex", return_value=("example.com", [], ["93.184.216.34"])):
            result = netpulse.check_dns("example.com")
        self.assertEqual(result["status"], "RESOLVED")
        self.assertEqual(result["ips"], ["93.184.216.34"])

    def test_failed(self):
        with mock.patch("netpulse.socket.gethostbyname_ex", side_effect=socket.gaierror("no such host")):
            result = netpulse.check_dns("nope.invalid")
        self.assertEqual(result["status"], "FAILED")


class PingTests(unittest.TestCase):
    def test_reachable(self):
        out = "4 packets transmitted, 4 received, 0% packet loss\nrtt min/avg/max = 1/2/3 ms\n"
        with mock.patch("netpulse.subprocess.check_output", return_value=out):
            result = netpulse.ping_host("1.1.1.1")
        self.assertEqual(result["status"], "REACHABLE")
        self.assertEqual(len(result["raw_summary"]), 2)

    def test_unreachable(self):
        err = subprocess.CalledProcessError(1, "ping", output="100% packet loss")
        with mock.patch("netpulse.subprocess.check_output", side_effect=err):
            result = netpulse.ping_host("192.0.2.1")
        self.assertEqual(result["status"], "UNREACHABLE")

    def test_ping_missing(self):
        with mock.patch("netpulse.subprocess.check_output", side_effect=FileNotFoundError()):
            result = netpulse.ping_host("1.1.1.1")
        self.assertEqual(result["status"], "ERROR")

    def test_ping_timeout(self):
        err = subprocess.TimeoutExpired("ping", 30)
        with mock.patch("netpulse.subprocess.check_output", side_effect=err):
            result = netpulse.ping_host("1.1.1.1")
        self.assertEqual(result["status"], "UNREACHABLE")


class ReportTests(unittest.TestCase):
    def _fake_report(self, ok=True):
        return {
            "timestamp_utc": "2026-01-01T00:00:00+00:00",
            "ping_checks": [{"host": "1.1.1.1", "status": "REACHABLE" if ok else "UNREACHABLE"}],
            "service_ports": [{"host": "1.1.1.1", "port": 53, "status": "OPEN", "latency_ms": 1.2}],
            "dns_checks": [{"domain": "a.com", "status": "RESOLVED", "latency_ms": 2.0}],
        }

    def test_has_failures(self):
        self.assertFalse(netpulse.has_failures(self._fake_report(ok=True)))
        self.assertTrue(netpulse.has_failures(self._fake_report(ok=False)))

    def test_prometheus_repeated_labels_use_latest_observation(self):
        report = {
            "ping_checks": [
                {"host": "edge.example", "status": "REACHABLE"},
                {"host": "edge.example", "status": "UNREACHABLE"},
            ],
            "service_ports": [
                {"host": "edge.example", "port": 443, "status": "OPEN", "latency_ms": 1.25},
                {"host": "edge.example", "port": 443, "status": "CLOSED_OR_UNREACHABLE"},
                {"host": "edge.example", "port": 53, "status": "CLOSED_OR_UNREACHABLE"},
                {"host": "edge.example", "port": 53, "status": "OPEN", "latency_ms": 2.5},
            ],
            "dns_checks": [
                {"domain": "first.example", "status": "RESOLVED", "latency_ms": 3.5},
                {"domain": "first.example", "status": "FAILED"},
                {"domain": "second.example", "status": "FAILED"},
                {"domain": "second.example", "status": "RESOLVED", "latency_ms": 4.5},
            ],
        }
        output = netpulse.render_prometheus(report)
        samples = [line for line in output.splitlines() if not line.startswith("#")]
        self.assertEqual(samples, [
            'netpulse_ping_up{host="edge.example"} 0',
            'netpulse_tcp_port_up{host="edge.example",port="443"} 0',
            'netpulse_tcp_port_up{host="edge.example",port="53"} 1',
            'netpulse_tcp_connect_ms{host="edge.example",port="53"} 2.5',
            'netpulse_dns_resolve_ms{domain="second.example"} 4.5',
        ])

    def test_run_diagnostics_structure(self):
        with mock.patch("netpulse.ping_host", return_value={"host": "h", "status": "REACHABLE"}), \
             mock.patch("netpulse.check_tcp_port", return_value={"host": "h", "port": 1, "status": "OPEN"}), \
             mock.patch("netpulse.check_dns", return_value={"domain": "d", "status": "RESOLVED"}):
            report = netpulse.run_diagnostics(["h1", "h2"], [22, 53], ["d1"])
        self.assertEqual(len(report["ping_checks"]), 2)
        self.assertEqual(len(report["service_ports"]), 4)
        self.assertEqual(len(report["dns_checks"]), 1)
        self.assertIn("timestamp_utc", report)


class CliTests(unittest.TestCase):
    def _run(self, argv, ok=True):
        report = ReportTests()._fake_report(ok=ok)
        buf = io.StringIO()
        with mock.patch("netpulse.run_diagnostics", return_value=report), redirect_stdout(buf):
            code = netpulse.main(argv)
        return code, buf.getvalue()

    def test_json_output_is_valid(self):
        code, out = self._run(["--json"])
        self.assertEqual(code, 0)
        self.assertIn("ping_checks", json.loads(out))

    def test_prometheus_cli_and_json_compatibility(self):
        report = {
            "timestamp_utc": "2026-01-01T00:00:00+00:00",
            "ping_checks": [
                {"host": "up.example", "status": "REACHABLE"},
                {"host": "down.example", "status": "UNREACHABLE"},
            ],
            "service_ports": [
                {"host": "up.example", "port": 443, "status": "OPEN", "latency_ms": 1.25},
                {"host": "down.example", "port": 53, "status": "CLOSED_OR_UNREACHABLE"},
            ],
            "dns_checks": [
                {"domain": "ok.example", "status": "RESOLVED", "latency_ms": 2.5},
                {"domain": "missing.example", "status": "FAILED"},
            ],
        }

        with mock.patch("netpulse.run_diagnostics", return_value=report):
            text = io.StringIO()
            with redirect_stdout(text):
                self.assertEqual(netpulse.main(["--prometheus", "--strict"]), 1)
            output = text.getvalue()
            samples = [line for line in output.splitlines() if not line.startswith("#")]
            self.assertEqual(samples, [
                'netpulse_ping_up{host="up.example"} 1',
                'netpulse_ping_up{host="down.example"} 0',
                'netpulse_tcp_port_up{host="up.example",port="443"} 1',
                'netpulse_tcp_port_up{host="down.example",port="53"} 0',
                'netpulse_tcp_connect_ms{host="up.example",port="443"} 1.25',
                'netpulse_dns_resolve_ms{domain="ok.example"} 2.5',
            ])
            for name in ("ping_up", "tcp_port_up", "tcp_connect_ms", "dns_resolve_ms"):
                self.assertIn(f"# TYPE netpulse_{name} gauge", output.splitlines())
            self.assertTrue(output.endswith("\n"))

            text = io.StringIO()
            with redirect_stdout(text):
                self.assertEqual(netpulse.main(["--json"]), 0)
            self.assertEqual(text.getvalue(), json.dumps(report, indent=2) + "\n")

    def test_prometheus_and_json_are_mutually_exclusive(self):
        with mock.patch("netpulse.run_diagnostics") as diagnostics, mock.patch("sys.stderr"):
            with self.assertRaises(SystemExit) as error:
                netpulse.main(["--json", "--prometheus"])
        self.assertEqual(error.exception.code, 2)
        diagnostics.assert_not_called()

    def test_text_output(self):
        _, out = self._run([])
        self.assertIn("ISP NetPulse Diagnostic Report", out)
        self.assertIn("[PORT] 1.1.1.1:53 -> OPEN (1.2 ms)", out)

    def test_strict_exit_code(self):
        code_ok, _ = self._run(["--strict"], ok=True)
        code_bad, _ = self._run(["--strict"], ok=False)
        self.assertEqual(code_ok, 0)
        self.assertEqual(code_bad, 1)

    def test_default_exit_code_without_strict(self):
        code, _ = self._run([], ok=False)
        self.assertEqual(code, 0)


if __name__ == "__main__":
    unittest.main()
