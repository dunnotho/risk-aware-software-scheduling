# EACGR Prototype — Executable Reference Implementation

Executable reference implementation of the Evidence-based Admissibility and
Claim-Governance Rule (EACGR), synchronized with the companion manuscript
"Evidence-Governed Semantic Assurance for Multi-Agent Decision Models:
Decision Rights, Model Admissibility, and Claim Governance," submitted to
SN Computer Science (Springer Nature).

## Contents

- `eacgr_metamorphic_checks.py` — dependency-free evaluator implementing the
  Critical Guard Map, the four-state Gamma-status procedure (Admissible /
  Conditional / Prohibited / Abstain), the six audited case profiles, the
  label-driven and structure-only baseline comparisons, controlled
  counterfactual mutations, uniform and one-requirement-at-a-time threshold
  sweeps, and 90 deterministic metamorphic conformance checks tied to the
  five formal safety properties (Theorems 1-5).
- `eacgr_metamorphic_results.json` — machine-readable results of the 90
  checks (90/90 passed in the supplied run), broken down by property
  category.

## Reproducing the results

```
python3 eacgr_metamorphic_checks.py
```

This regenerates `eacgr_metamorphic_results.json` deterministically; no
external dependencies are required.

## Scope

This artifact supports internal conformance and reproducibility checking of
the EACGR guard evaluator and its formal safety properties. It does not
constitute external or independent empirical validation of EACGR: the six
case audits were coded by the manuscript's authors, not by independent
blinded coders.

## License

MIT License. See `LICENSE` for the full text.
