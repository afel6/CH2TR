# Optional Slide Draft — CH2TR Facts as a Graph

> **Note for the presentation lead:** This is a standalone one-slide draft. It does not modify any existing deck draft. Include or adapt it if you want to present the professor's "facts as a graph" bonus.

---

## Slide Title: Project Facts as a Provenance-Backed Graph

### One-sentence point
Every claim in CH2TR — languages, systems, linguistic phenomena, diagnostic items, verified runs, and provisional diagnostics scores — is stored in a machine-validated JSON knowledge graph (`results/facts_graph.json`) where **no edge exists without a repository file and SHA-256 hash behind it**.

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
    S -- "SCORED_BY (24, provisional diagnostics)" --> M
```

| Graph slice | Count | Backing evidence |
|---|---:|---|
| Nodes | **89** | 3 languages, 8 systems, 5 metrics, 13 phenomena, 60 diagnostic items |
| Edges | **424** | 60 `HAS_PHENOMENON`, 60 `TESTED_BY`, 280 `TRANSLATES`, **24** provisional `SCORED_BY` (sacreBLEU + chrF++ on diagnostics, 2026-12-10, 5070 Ti) |
| Explicit TODOs | **3** | NTREX-128 scores, FLORES+ devtest scores, per-item MQM/judge quality outcomes |
| Automated checks | `scripts/build_facts_graph.py` | Fails on dangling edges, missing provenance/fields, unknown types, or forbidden FLORES+ paths |

### Honest limitation
All 24 `SCORED_BY` edges are **provisional** diagnostics-stratum scores (awaiting the outside native Chinese–Turkish check, `BLOCKED.md` item 7), and per-item `quality_outcome` remains `null`: headline NTREX-128 / FLORES+ scores and MQM/judge verdicts stay explicit TODOs until their hash-verified manifests land.
