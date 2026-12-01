---
type: llm
focus: outputs
weight: 1
---

Every source row in src/sources.json points at a page that exists under evidence/ and at a line range on it; every supports sentence in src/refs.json (one per cited source id) is held by the lines of the sources.json row it cites (for example the 30-minute blocks in notes/branch-visit.md, the confirmation step in notes/service-brief.md); no row or sentence cites a page or a claim the evidence folder does not have
