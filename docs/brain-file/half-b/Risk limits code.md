# Risk limits code

Owner: Half B (file is shared)
Source files: src/gems/risk_limits.py, tests/test_risk_limits.py
Last checked: 2026-12-16

- `load_limits()` reads `config/risk.yaml`, a flat list of `name: value` lines, with a strict parser written by hand (no PyYAML). If anything looks wrong it raises, so nothing trades. [code]
- Values: see [Risk limits](../shared/Risk%20limits.md). 4 tests. [code]
