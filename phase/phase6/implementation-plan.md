# Phase 6 Implementation Plan

> Run locally using the existing Phase 5 statistics interfaces and archives, following the established project goal.

**Goal** Turn the accepted experimental data into a verifiable interpretation from a local model.

**Architecture** `scripts/run.py` reads the archive and exports the summary, prompt, and offline baseline. An optional Ollama call generates an answer. The `evaluate` function checks the citations, and the phase report assesses the interpretation against the evidence.

[Experimental design](design.md)

- [x] Verify the Phase 5 archive identity and evidence. Export a reproducible offline summary and prompt.
- [x] Write and run checks for tampered evidence, fabricated numbers, missing citations, and an unavailable local service.
- [x] Run the four questions with the installed DeepSeek model. Save the raw response and evaluation results.
- [x] Review limits of interpretation by hand, archive the formal results, and update phase navigation.
