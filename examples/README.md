# Examples

Small inputs for the proof and cost tools. **Everything here is made up** (simulated readings, invented invoice, a toy model with made-up weights). None of it comes from a real GPU, bill or customer. `tests/test_examples.py` runs them, so they stay working.

| Folder | Try |
|---|---|
| `accept/` | `sparse accept run --spec examples/accept/agreed.json --out result.json` then `sparse accept check result.json --spec examples/accept/agreed.json`. On a machine without NVIDIA readings the answer is `incomplete` (exit 2), never `pass`. |
| `waste/` | `sparse waste report examples/waste/readings.jsonl --usd-per-hour 2.5` |
| `budget/` | `sparse budget reconcile --invoice examples/budget/invoice.csv --jobs examples/budget/jobs.jsonl` finds one charge no job explains and one job never billed (exit 1). |
| `replay/` | `cd examples/replay && python make_bundle.py`, then `sparse replay verify bundle.json --replay my_model.py:replay --pubkey <key printed>` |
