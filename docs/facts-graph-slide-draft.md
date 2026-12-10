# Optional Slide Draft — CH2TR Facts as a Graph

> **Note for the presentation lead:** This is a standalone one-slide draft. It does not modify any existing deck draft. Include or adapt it if you want to present the professor's "facts as a graph" bonus.

---

## Slide Title: Project Facts as a Provenance-Backed Graph

### One-sentence point
Every claim in CH2TR — languages, systems, linguistic phenomena, diagnostic items, and verified runs — is stored in a machine-validated JSON knowledge graph (`results/facts_graph.json`) where **no edge exists without a repository file and hash behind it**.

### The picture it makes

```mermaid
flowchart LR
    L["language (3): zh, tr, en (pivot)"]
    S["system (8): 5 zh->tr, 3 tr->zh"]
    D["diagnostic_item (60): 50 primary, 10 reverse"]
    P["phenomenon (13): 10 primary, 3 reverse"]
    M["metric (5): BLEU, chrF++, COMETKiwi, COMET-da, METEOR"]

    S -- "TRANSLATES (280, run-manifest SHA-256)" --> D
    D -- "HAS_PHENOMENON (60)" --> P
    P -- "TESTED_BY (60)" --> D
    S -. "SCORED_BY (0 — TODO: results/handoff_manifest.json)" .-> M
```

| Graph slice | Count | Backing evidence |
|---|---:|---|
| Nodes | **89** | 3 languages, 8 systems, 5 metrics, 13 phenomena, 60 diagnostic items |
| Edges | **400** | 60 `HAS_PHENOMENON`, 60 `TESTED_BY`, 280 `TRANSLATES`, **0** `SCORED_BY` |
| Explicit TODOs | **4** | NTREX-128 scores, FLORES+ devtest scores, diagnostics-stratum scores, MQM/judge outcomes |
| Automated checks | `scripts/build_facts_graph.py` | Fails on dangling edges, missing provenance, unknown types, or forbidden FLORES+ paths |

### Honest limitation
The graph currently proves **experimental structure and completed diagnostic runs**, not a quality winner: `SCORED_BY` edges stay at zero and per-item `quality_outcome` stays `null` until hash-verified NTREX-128 / FLORES+ metric manifests and native-checked MQM/judge results land in `results/handoff_manifest.json`.
