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
    output = parser.add_mutually_exclusive_group()
    output.add_argument("--json", action="store_true", help="Output report in JSON format")
    output.add_argument("--prometheus", action="store_true", help="Output Prometheus text metrics")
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


def _prometheus_label(value: object) -> str:
    return str(value).replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n")


def render_prometheus(results: dict) -> str:
    """Render existing check results as Prometheus text exposition."""
    ping_up = {}
    port_up = {}
    tcp_ms = {}
    dns_ms = {}
    for ping in results["ping_checks"]:
        labels = f'host="{_prometheus_label(ping["host"])}"'
        ping_up[labels] = int(ping["status"] == "REACHABLE")
    for port in results["service_ports"]:
        labels = f'host="{_prometheus_label(port["host"])}",port="{_prometheus_label(port["port"])}"'
        port_up[labels] = int(port["status"] == "OPEN")
        if "latency_ms" in port:
            tcp_ms[labels] = port["latency_ms"]
        else:
            tcp_ms.pop(labels, None)
    for dns in results["dns_checks"]:
        labels = f'domain="{_prometheus_label(dns["domain"])}"'
        if "latency_ms" in dns:
            dns_ms[labels] = dns["latency_ms"]
        else:
            dns_ms.pop(labels, None)

    groups = (
        ("netpulse_ping_up", "Whether the ping check succeeded.", ping_up),
        ("netpulse_tcp_port_up", "Whether the TCP connection succeeded.", port_up),
        ("netpulse_tcp_connect_ms", "TCP connection latency in milliseconds.", tcp_ms),
        ("netpulse_dns_resolve_ms", "DNS resolution latency in milliseconds.", dns_ms),
    )
    lines = []
    for name, description, values in groups:
        lines.extend((f"# HELP {name} {description}", f"# TYPE {name} gauge"))
        lines.extend(f"{name}{{{labels}}} {value}" for labels, value in values.items())
    return "\n".join(lines) + "\n"


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    results = run_diagnostics(args.targets, args.ports, args.dns)

    if args.json:
        print(json.dumps(results, indent=2))
    elif args.prometheus:
        print(render_prometheus(results), end="")
    else:
        print_report(results)

    if args.strict and has_failures(results):
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
