#!/usr/bin/env python3
"""
ISP NetPulse CLI - Lightweight Network & Gateway Diagnostic Tool for Telecom Engineers

Zero external dependencies (Python standard library only).
"""

import argparse
import json
import platform
import socket
import subprocess
import sys
import time
from datetime import datetime, timezone

__version__ = "0.1.0"


def check_tcp_port(host: str, port: int, timeout: float = 2.0) -> dict:
    """Try a TCP connection and measure how long it takes."""
    start = time.perf_counter()
    try:
        with socket.create_connection((host, port), timeout=timeout):
            latency_ms = round((time.perf_counter() - start) * 1000, 2)
            return {"host": host, "port": port, "status": "OPEN", "latency_ms": latency_ms}
    except (socket.timeout, ConnectionRefusedError, OSError) as exc:
        return {"host": host, "port": port, "status": "CLOSED_OR_UNREACHABLE", "error": str(exc)}


def check_dns(domain: str) -> dict:
    """Resolve a domain with the system resolver and measure latency."""
    start = time.perf_counter()
    try:
        ip_list = socket.gethostbyname_ex(domain)[2]
        latency_ms = round((time.perf_counter() - start) * 1000, 2)
        return {"domain": domain, "status": "RESOLVED", "ips": ip_list, "latency_ms": latency_ms}
    except socket.gaierror as exc:
        return {"domain": domain, "status": "FAILED", "error": str(exc)}


def ping_host(host: str, count: int = 4, timeout: int = 30) -> dict:
    """Run the system ping command and return a short summary."""
    param = "-n" if platform.system().lower() == "windows" else "-c"
    cmd = ["ping", param, str(count), host]
    try:
        output = subprocess.check_output(
            cmd, stderr=subprocess.STDOUT, universal_newlines=True, timeout=timeout
        )
        return {"host": host, "status": "REACHABLE", "raw_summary": output.strip().splitlines()[-2:]}
    except subprocess.CalledProcessError as exc:
        return {"host": host, "status": "UNREACHABLE", "error": exc.output.strip()}
    except FileNotFoundError:
        return {"host": host, "status": "ERROR", "error": "ping command not found on this system"}
    except subprocess.TimeoutExpired:
        return {"host": host, "status": "UNREACHABLE", "error": "ping timed out"}


def run_diagnostics(targets: list, ports: list, dns_targets: list) -> dict:
    """Run every check and return one report dictionary."""
    return {
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "ping_checks": [ping_host(t) for t in targets],
        "service_ports": [check_tcp_port(t, p) for t in targets for p in ports],
        "dns_checks": [check_dns(d) for d in dns_targets],
    }


def has_failures(results: dict) -> bool:
    """True if any ping, DNS or TCP check did not succeed."""
    ok = {"REACHABLE", "OPEN", "RESOLVED"}
    for key in ("ping_checks", "service_ports", "dns_checks"):
        if any(item["status"] not in ok for item in results.get(key, [])):
            return True
    return False


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="ISP NetPulse CLI - Telecom & Network Health Diagnostics"
    )
    parser.add_argument("--targets", nargs="+", default=["1.1.1.1", "8.8.8.8"], help="Gateway or core IPs to test")
    parser.add_argument("--ports", nargs="+", type=int, default=[22, 53, 443, 8291], help="TCP management/service ports")
    parser.add_argument("--dns", nargs="+", default=["google.com", "cloudflare.com"], help="Domains for DNS check")
    parser.add_argument("--json", action="store_true", help="Output report in JSON format for Zabbix/Prometheus")
    parser.add_argument("--strict", action="store_true", help="Exit with code 1 if any check fails (useful for monitoring)")
    parser.add_argument("--version", action="version", version="netpulse " + __version__)
    return parser


def print_report(results: dict) -> None:
    print("=== ISP NetPulse Diagnostic Report ===")
    print(f"Timestamp (UTC): {results['timestamp_utc']}\n")
    for p in results["ping_checks"]:
        print(f"[PING] {p['host']} -> {p['status']}")
    for s in results["service_ports"]:
        lat = f" ({s['latency_ms']} ms)" if "latency_ms" in s else ""
        print(f"[PORT] {s['host']}:{s['port']} -> {s['status']}{lat}")
    for d in results["dns_checks"]:
        lat = f" ({d['latency_ms']} ms)" if "latency_ms" in d else ""
        print(f"[DNS]  {d['domain']} -> {d['status']}{lat}")


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    results = run_diagnostics(args.targets, args.ports, args.dns)

    if args.json:
        print(json.dumps(results, indent=2))
    else:
        print_report(results)

    if args.strict and has_failures(results):
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
