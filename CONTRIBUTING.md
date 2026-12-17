# Contributing

Thanks for helping. This is a research prototype with one rule: **no claim without a measurement**.

## Ground rules

1. **Do not simulate results.** A feature that cannot work on a machine must say so (see how `qpu` and the Windows route refuse). No faked benchmarks, no placeholder numbers.
2. **Measure before claiming.** A performance or cost claim needs a reproducible benchmark in `benchmarks/` and a result that equals the reference.
3. **Never present non-RAM as RAM.** Compressed, on-disk and remote memory are `far_memory`.
4. **Safe by default.** Network servers bind to loopback; exposing a machine needs an explicit flag. No code is executed because a peer sent it.
5. **Small, tested changes.** Every change comes with a test (`pytest`).

## How we write

Anyone should understand a page without knowing our code. These rules come from public style guides (Google developer documentation, Digital.gov plain language, Splunk, Fuchsia) and from how positioning work is done (say what the product is, for whom, against what they use today).

1. **Start with who it is for and what they do with it.** Two sentences, no category words. Not "control layer for compute infrastructure", but "free software that checks what your computers really do and picks the fastest way to run a job that gives the same answer".
2. **One idea per sentence.** If a sentence has a dash, a list inside it, and a "which", cut it in three.
3. **Keep the technical word you need, and define it the first time.** "Kernel" is fine once you write "a small calculation function (a kernel)". Drop words that only sound technical.
4. **Put the proof and the limit in the same place as the claim.** What was measured, on what machine, and what was not tested. Never a claim here and its limit three pages later.
5. **Numbers come with a source.** A benchmark file, the machine, the date. A gain against a weak baseline says so ("against plain Python").
6. **Same word for the same thing** in docs, site, command help and error messages (table below). French text uses a French word when one exists.

| Do not write | Write |
|---|---|
| control layer, orchestrate, leverage, execution strategy | what it does: measure, choose, run, check |
| back end | way of running (engine) |
| probe, known-answer probe | test with a known answer |
| bit-identical, bit-exact | same result, digit for digit |
| attest, ledger entry | signed record |
| third-party neutral | independent: we sell no GPU, no cloud, no hardware, so we gain nothing from a given result |
| workload | job, or the calculation itself |

## Setup

```bash
git clone https://github.com/abraham1116/sparse-computing && cd sparse-computing
python3 -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
pytest
```

## Where help is most useful

See [ROADMAP.md](ROADMAP.md). Good first areas: a Linux/NVIDIA port of `sparse audit`, English translations of the reports in `docs/`, more workloads for the compute scheduler, and tests on a second real machine.

## Pull requests

- Open an issue first for anything large.
- Describe the hardware and OS you ran the tests on, and attach benchmark output when performance is involved.
- By contributing you agree that your contribution is licensed under Apache-2.0.
