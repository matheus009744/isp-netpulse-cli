#!/usr/bin/env python3
"""
ISP NetPulse CLI - Lightweight Network & Gateway Diagnostic Tool for Telecom Engineers
"""

import argparse
import json
import platform
import socket
import subprocess
import time
from datetime import datetime, timezone


def check_tcp_port(host: str, port: int, timeout: float = 2.0) -> dict:
    start = time.perf_counter()
    try:
        with socket.create_connection((host, port), timeout=timeout):
            latency_ms = round((time.perf_counter() - start) * 1000, 2)
            return {"host": host, "port": port, "status": "OPEN", "latency_ms": latency_ms}
    except (socket.timeout, ConnectionRefusedError, OSError) as exc:
        return {"host": host, "port": port, "status": "CLOSED_OR_UNREACHABLE", "error": str(exc)}


def check_dns(domain: str) -> dict:
    start = time.perf_counter()
    try:
        ip_list = socket.gethostbyname_ex(domain)[2]
        latency_ms = round((time.perf_counter() - start) * 1000, 2)
        return {"domain": domain, "status": "RESOLVED", "ips": ip_list, "latency_ms": latency_ms}
    except socket.gaierror as exc:
        return {"domain": domain, "status": "FAILED", "error": str(exc)}


def ping_host(host: str, count: int = 4) -> dict:
    param = "-n" if platform.system().lower() == "windows" else "-c"
    cmd = ["ping", param, str(count), host]
    try:
        output = subprocess.check_output(cmd, stderr=subprocess.STDOUT, universal_newlines=True)
        return {"host": host, "status": "REACHABLE", "raw_summary": output.strip().splitlines()[-2:]}
    except subprocess.CalledProcessError as exc:
        return {"host": host, "status": "UNREACHABLE", "error": exc.output.strip()}


def run_diagnostics(targets: list, ports: list, dns_targets: list) -> dict:
    return {
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "ping_checks": [ping_host(t) for t in targets],
        "service_ports": [check_tcp_port(t, p) for t in targets for p in ports],
        "dns_checks": [check_dns(d) for d in dns_targets],
    }


def main():
    parser = argparse.ArgumentParser(description="ISP NetPulse CLI - Telecom & Network Health Diagnostics")
    parser.add_argument("--targets", nargs="+", default=["1.1.1.1", "8.8.8.8"], help="Gateway or core IPs to test")
    parser.add_argument("--ports", nargs="+", type=int, default=[22, 53, 443, 8291], help="TCP management/service ports")
    parser.add_argument("--dns", nargs="+", default=["google.com", "cloudflare.com"], help="Domains for DNS check")
    parser.add_argument("--json", action="store_true", help="Output report in JSON format for Zabbix/Prometheus")
    args = parser.parse_args()

    results = run_diagnostics(args.targets, args.ports, args.dns)

    if args.json:
        print(json.dumps(results, indent=2))
    else:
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


if __name__ == "__main__":
    main()
