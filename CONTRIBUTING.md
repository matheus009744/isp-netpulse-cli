# Contributing to ISP NetPulse CLI

Thanks for your interest! This project aims to stay **small, dependency-free and easy to read** so any ISP engineer can audit it and run it on a bastion host.

## Ground rules
- Python standard library only. No third-party runtime dependencies.
- Python 3.10+ must keep working (Linux and Windows).
- Every new check needs unit tests that mock the network (no real traffic in tests).
- Keep the JSON output stable: only add fields, do not rename or remove them.

## Run the tests
```bash
python -m unittest discover -s tests -v
```

## Ideas where help is welcome
See the issues labelled `good first issue` and the Roadmap in the README:
SNMP checks, BGP session reachability, PPPoE / OLT management-port presets, Prometheus text output, translations of the docs.

## Pull requests
1. Fork the repo and create a branch.
2. Add or update tests.
3. Make sure `python -m unittest discover -s tests` passes.
4. Open a PR describing what problem it solves for ISP / NOC work.
