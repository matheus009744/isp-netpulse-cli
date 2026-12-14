# ISP NetPulse CLI

A zero-dependency Python command-line utility built for **Telecom engineers, NOC teams, and regional ISPs** to quickly audit gateway reachability, TCP management ports (SSH, DNS, HTTPS, RouterOS Winbox), and DNS resolution health.

## Features
- **ICMP Reachability Checks:** Quick packet-loss and gateway health verification.
- **TCP Service & Management Port Audits:** Measure connection latency across DNS (53), HTTPS (443), SSH (22), Winbox (8291), or custom router ports.
- **DNS Resolution Latency:** Benchmark upstream recursive resolvers.
- **JSON Output Mode:** Native `--json` flag ready for Zabbix, Prometheus, or automated alerting pipelines.

## Quick Start

Requires **Python 3.8+** (standard library only, no `pip install` needed).

```bash
git clone https://github.com/matheus009744/isp-netpulse-cli.git
cd isp-netpulse-cli
python3 netpulse.py --targets 1.1.1.1 8.8.8.8 --ports 53 443 8291
```

## JSON Output for Monitoring Systems

```bash
python3 netpulse.py --targets 1.1.1.1 --ports 53 443 --json
```

## License

Distributed under the MIT License. See LICENSE for more information.
