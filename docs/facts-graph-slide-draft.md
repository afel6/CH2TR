# Optional Slide Draft — CH2TR Facts as a Graph

> **Note for the presentation lead:** This is a standalone one-slide draft. It does not modify any existing deck draft. Include or adapt it if you want to present the professor's "facts as a graph" bonus.

---

## Slide Title: Project Facts as a Provenance-Backed Graph

### One-sentence point
Every claim in CH2TR — languages, systems, linguistic phenomena, diagnostic items, verified runs, and provisional diagnostics + NTREX-128 scores (OPUS-MT pivot leads at BLEU 10.48 / chrF++ 38.88; pivot beats direct for NLLB, M2M100 goes the other way) — is stored in a machine-validated JSON knowledge graph (`results/facts_graph.json`) where **no edge exists without a repository file and SHA-256 hash behind it**.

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
    S -- "SCORED_BY (46, provisional: 24 diag + 22 NTREX-128)" --> M
```

| Graph slice | Count | Backing evidence |
|---|---:|---|
| Nodes | **89** | 3 languages, 8 systems, 5 metrics, 13 phenomena, 60 diagnostic items |
| Edges | **446** | 60 `HAS_PHENOMENON`, 60 `TESTED_BY`, 280 `TRANSLATES`, **46** provisional `SCORED_BY` (24 diagnostics + 22 NTREX-128 `n = 1,997`, 2026-12-10, 5070 Ti) |
| Explicit TODOs | **2** | FLORES+ devtest scores (`todo:scored_by_flores_devtest`), per-item MQM/judge quality outcomes (`todo:translates_quality_outcomes`) |
| Automated checks | `scripts/build_facts_graph.py` | Fails on dangling edges, missing provenance/fields, unknown types, or forbidden FLORES+ paths |

### Honest limitation
All 46 `SCORED_BY` edges remain **provisional** pending the outside native Chinese–Turkish check (`BLOCKED.md` item 7), NTREX-128 carries the English-original confound, and per-item `quality_outcome` remains `null` until FLORES+ devtest and MQM/judge manifests land.
