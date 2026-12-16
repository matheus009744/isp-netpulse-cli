# ISP NetPulse CLI

[![CI](https://github.com/matheus009744/isp-netpulse-cli/actions/workflows/ci.yml/badge.svg)](https://github.com/matheus009744/isp-netpulse-cli/actions/workflows/ci.yml)
![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-blue)
![License: MIT](https://img.shields.io/badge/license-MIT-green)
![Dependencies: none](https://img.shields.io/badge/dependencies-none-brightgreen)

A zero-dependency Python command-line utility built for **Telecom engineers, NOC teams, and regional ISPs** to quickly audit gateway reachability, TCP management ports (SSH, DNS, HTTPS, RouterOS Winbox), and DNS resolution health.

## Features
- **ICMP Reachability Checks:** Quick packet-loss and gateway health verification.
- **TCP Service & Management Port Audits:** Measure connection latency across DNS (53), HTTPS (443), SSH (22), Winbox (8291), or custom router ports.
- **DNS Resolution Latency:** Benchmark upstream recursive resolvers.
- **JSON Output Mode:** Native `--json` flag for automated alerting pipelines.
- **Prometheus Output:** `--prometheus` emits text metrics for the node_exporter textfile collector. It cannot be combined with `--json`. If label sets repeat, the last result wins; latency samples are omitted when that result has no measurement.
- **Monitoring-friendly exit code:** `--strict` returns exit code 1 when any check fails.
- **Cross-platform:** Linux, macOS and Windows. Tested in CI on Python 3.10 and 3.12.

## Install

```bash
pip install git+https://github.com/matheus009744/isp-netpulse-cli.git
netpulse --version
```

Or just run it without installing (standard library only, no `pip install` needed):

```bash
git clone https://github.com/matheus009744/isp-netpulse-cli.git
cd isp-netpulse-cli
python3 netpulse.py --targets 1.1.1.1 8.8.8.8 --ports 53 443 8291
```

## Usage

```bash
# Human-readable report
python3 netpulse.py --targets 10.0.0.1 10.0.0.2 --ports 22 8291 --dns google.com

# JSON for monitoring systems
python3 netpulse.py --targets 1.1.1.1 --ports 53 443 --json

# Exit code 1 if anything fails (cron, Zabbix external check, scripts)
python3 netpulse.py --targets 10.0.0.1 --strict
```

Example output:

```text
=== ISP NetPulse Diagnostic Report ===
Timestamp (UTC): 2026-01-01T12:00:00+00:00

[PING] 1.1.1.1 -> REACHABLE
[PORT] 1.1.1.1:53 -> OPEN (12.4 ms)
[PORT] 1.1.1.1:8291 -> CLOSED_OR_UNREACHABLE
[DNS]  google.com -> RESOLVED (8.1 ms)
```

## Roadmap
These are **planned**, not implemented yet. Contributions are welcome (see [CONTRIBUTING.md](CONTRIBUTING.md)):
- [ ] SNMP GET checks using only the standard library
- [ ] BGP session reachability check (TCP/179)
- [ ] Port presets for PPPoE concentrators and OLT management planes
- [ ] Configuration file with named device groups
- [ ] Documentation in Portuguese and Spanish

## Português (resumo)
Ferramenta de linha de comando, sem dependências, para equipes de NOC e provedores regionais de internet: testa ping, portas TCP de gerência (SSH, DNS, HTTPS, Winbox) e resolução de DNS, com saída em JSON para Zabbix/Prometheus e código de saída para monitoramento (`--strict`).

## Tests

```bash
python -m unittest discover -s tests -v
```

## License

Distributed under the MIT License. See LICENSE for more information.
