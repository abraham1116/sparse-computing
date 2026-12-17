# Sparse Computing

**Measure. Decide. Prove.**

Free, open-source software that does three things for people who run computers, GPUs or servers:

1. **It measures** what your machines really do and how much of their power sits unused.
2. **It picks the fastest way to run a job that still gives exactly the same answer**, and refuses any shortcut that changes the result.
3. **It gives you a signed record** you can show to someone else, for example to check that a rented GPU does the calculation correctly.

It does not add RAM, cores or GPUs. It gets more from the ones you have, and it says plainly what it could not test.

> **Status: early-stage open-source toolkit** (latest version and changes: [CHANGELOG](CHANGELOG.md)). Everything here was built and measured on a single 2017 MacBook Pro (Intel i7-7660U, 2 cores, 16 GB). Nothing has been proven on a second machine or a data-center GPU. See [Limitations](docs/LIMITATIONS.md) and the [site](https://sparse-computing.vercel.app).

[Français](README.fr.md)

## Three verbs

| | Question | Commands |
|---|---|---|
| **Measure** | What is in this machine, and what does it do? | `audit`, `devices`, `agent` / `fleet` |
| **Decide** | Where should this job run, and at what price? | `plan`, `optimize`, `market`, `accelerate` |
| **Prove** | Can I show someone else what ran and whether it was right? | `passport`, `verify`, `screen`, `attest` |

## Use the whole machine

`sparse accelerate` runs a calculation written as a Sparse kernel on the CPU (vectorised, every core), the GPU, and both at once, keeps the fastest way **that gives exactly the CPU's result**, and remembers it.

```bash
sparse accelerate mandelbrot --n 1536 --params '{"iters":2000}' --runs 100
sparse accelerate my_kernels.py:score --n 4096 --params '{"signals":64}'      # your own kernel
```

Measured on one 2017 MacBook Pro (2 cores, integrated Intel GPU): the vectorised CPU was 4x to 8x faster than the previous CPU back end with identical output. Sharing one calculation between CPU and GPU gained 1.6x on one kernel, 1.2x on another and was slower than the GPU alone on the third (`benchmarks/results/coexec.json`), so `accelerate` only shares when it measured a gain. Not measured: a PC with a separate graphics card, NVIDIA, AMD, Linux. It does not speed up programs you did not write as kernels. Float `sin`/`exp` differ slightly between CPU and GPU, so such kernels stay on the CPU unless you pass `--allow-rounding`.

## Algorithms with a proof of identity

`sparse algos` holds algorithms that each come with a plain **reference**, one or more faster **variants** (numpy, the standard library, compiled Numba), and a check that every variant returns the reference's exact result. A variant that differs by one element is reported and never chosen.

```bash
sparse algos --list
sparse algos popcount sha256 --json out.json        # time every variant, check it against the reference
```
```python
from sparse_computing import algos
algos.run("gcd", a, b)                              # fastest variant that matched the reference on a probe input
algos.register(algos.Algorithm(...))                # add your own: reference + variants + input generator
```

15 algorithms so far (prefix sum, popcount, CRC-32, SHA-256, edit distance, prime sieve, integer matrix product, byte histogram, run-length encoding, Collatz, gcd, knapsack, Floyd-Warshall, game of life, sort); all variants matched on every test seed (`benchmarks/results/algos.json`). Speed-ups are measured against the plain-Python reference, so they are large by construction. The `vs library` column compares with the numpy or standard-library way, and the `spread` column (slowest run / fastest run) shows the noise: the machine was loaded, and sub-millisecond runs varied up to 17x, so a difference under about 2x between two variants means nothing. What held in two separate runs: Numba beat numpy on popcount (44x to 78x), byte histogram (5x) and gcd (2x), and lost to the library on Floyd-Warshall (0.1x) and to zlib on CRC-32 (0.1x). `algos.run` picks the variant by timing the verified ones on your input size, because the winner depends on size. Each new algorithm needs its fast variant written by hand: nothing here speeds up code automatically. Measured on one 2017 laptop, never calm; integer and byte algorithms only, so exact equality is reachable.

## Machine passport

One command, one signed record: the GPUs found (NVIDIA, AMD, Intel, Apple), probes whose answer is known exactly, timings against a saved baseline, result files from other test tools, and optionally a public market price.

```bash
sparse attest init                                   # once: the signing key
sparse passport run --out passport.json --ocp run.jsonl --history history.jsonl
sparse passport run --save-baseline base.json        # keep a known-good reference
sparse passport run --baseline base.json             # later: slower than 1.5x is "degraded"
sparse passport run --attach other-tool.jsonl        # include another tool's OCP results
sparse passport verify passport.json --pubkey <hex>
```

The verdict is `pass`, `fail`, `degraded` or `incomplete`, and it fails closed: a GPU that was detected but not probed is never a `pass`. Output can be written in the [OCP Test and Validation](https://github.com/opencomputeproject/ocp-diag-core) format, checked in the tests against the project's own schemas.

What it has actually run on: one Intel Mac (CPU, Intel Iris GPU through Metal) and PyTorch on CPU. The AMD and Intel detectors are written from the vendors' source code and never met that hardware; CUDA, ROCm and XPU probes have never been run. A passing probe is not a clean bill of health: see [docs/VERIFY.md](docs/VERIFY.md).

## Install

Python 3.10 or newer.

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install sparse-computing
sparse audit
```

From source, to develop:

```bash
git clone https://github.com/abraham1116/sparse-computing && cd sparse-computing
pip install -e ".[dev]"
pytest
```

Optional Linux micro-VM route (needs QEMU and two files, checked by SHA-256):

```bash
mkdir -p vendor && cd vendor
curl -O https://dl-cdn.alpinelinux.org/alpine/v3.22/releases/x86_64/netboot/vmlinuz-virt
curl -o busybox-x86_64 https://busybox.net/downloads/binaries/1.35.0-x86_64-linux-musl/busybox
shasum -a 256 -c SHA256SUMS
```

## Console (accounts, apps, API keys, jobs, billing)
```bash
sparse token init --master-key-file hub.key
sparse serve hub --master-key-file hub.key --port 7700 --usage-file usage.jsonl --revoked-file revoked.txt
sparse platform serve --master-key-file hub.key --hub 127.0.0.1:7700 --usage-file usage.jsonl --revoked-file revoked.txt
# open http://127.0.0.1:8090/ : sign up, create an app, create a node key and a client key
sparse agent --hub 127.0.0.1:7700 --token-file node.tok     # the machine appears in Fleet; submit jobs from Jobs
```
Production (hub, console, HTTPS): `docker compose --env-file deploy/.env up -d --build`. See [docs/PLATFORM.md](docs/PLATFORM.md) and [docs/DEPLOY.md](docs/DEPLOY.md).

## Use

```bash
sparse audit                       # hardware, current usage, limits of this machine
sparse status                      # honest status of every engine
sparse plan app.exe                # detected format + execution routes, with reasons
sparse run  app.elf 600 300        # run through the first feasible route (micro-VM here)
sparse bench all                   # redo every measurement and regenerate the results table
```

Tiered memory as a library:

```python
from sparse_computing.memory import TieredStore, FileBackend
st = TieredStore(hot_bytes=16 << 20, compressed_bytes=16 << 20,
                 far=FileBackend("/tmp/far.bin"), prefetch=16, keep_far_copy=True)
st.put(0, b"..." * 1000); st.get(0); print(st.stats())
```

## What is in the box

| Engine | Level | Evidence |
|---|---|---|
| Virtual accelerator fabric (one job, several devices: CPU, Metal GPU, NVIDIA when present) | first components | `tests/test_fabric.py`, `benchmarks/bench_unified.py` |
| Planner (the one objective: price every option across all engines, choose, run, check) | operational prototype | `tests/test_unified.py`, `benchmarks/bench_unified.py` |
| Fleet (agent on every machine + hub: measure, place, recommend, audit) | operational prototype | `tests/test_fleet.py`, `benchmarks/bench_fleet.py` |
| Compute Engine (detect, monitor, compare strategies, offload, cost) | operational prototype | `tests/test_compute.py`, `benchmarks/bench_cpu.py` |
| Tiered memory (hot / compressed / far) | operational prototype | `tests/test_memory.py`, `benchmarks/bench_memory.py` |
| Runtime Engine (inspect binaries, route, micro-VM, WASI, containers incl. ARM64 via emulation) | operational prototype | `tests/test_runtime.py`, `benchmarks/bench_runtime.py` |
| Portable kernels (one source, CPU/Metal/CUDA/HIP/Triton; market-vertical presets) | first components | `tests/test_kernel.py`, `benchmarks/bench_kernel.py` |
| Live GPU market prices (`sparse market`, read-only, no account) | first components | `tests/test_market.py`, [docs/MARKET.md](docs/MARKET.md) |
| In-vehicle multi-chip placement (`sparse automotive`, declared chip specs, no real silicon) | first components | `tests/test_automotive.py`, [docs/AUTOMOTIVE.md](docs/AUTOMOTIVE.md) |
| Redundant-execution verification, fleet screening and signed attestations (`sparse verify`, `sparse screen`, `sparse attest`; faults injected in tests, not cryptographic proof, see limits) | first components | `tests/test_verify.py`, `tests/test_screen.py`, `tests/test_attest.py`, [docs/VERIFY.md](docs/VERIFY.md) |
| Machine passport (`sparse passport`: exact probes, baseline, OCP in and out, signed; run on one Intel Mac only) | first components | `tests/test_passport.py`, [docs/VERIFY.md](docs/VERIFY.md) |
| AI, Intelligence | first components (toy model) | `tests/test_engines.py`, `tests/test_domains.py` |

Measured on the reference machine (AC power): Numba JIT ×31.6 over pure Python with an identical result; 0.88 s to boot an isolated Linux micro-VM on macOS; −75 % local RAM for a skewed-access dataset at 107× the mean access latency. Full table and conditions: [docs/RESULTATS.fr.md](docs/RESULTATS.fr.md).

## Words used here

- **Kernel**: a small calculation function that runs the same way on a CPU or a GPU.
- **Same result, digit for digit**: not "close", the exact same numbers. This is what we check before keeping a faster way.
- **Passport**: a signed record of one machine (its GPUs, the tests it passed, how fast it was). It proves the file was not altered; it does not prove who made it.
- **Independent**: we sell no GPU, no cloud and no hardware, so no result helps or hurts our income.

## What it does not do

- It does not add RAM. Compressed, on-disk or remote memory is typed `far_memory`, never `ram`, and a test enforces it.
- It does not confuse virtualization with extra resources.
- It never exposes your machine: servers bind to `127.0.0.1` and refuse anything else without an explicit `--allow-remote`.

## Open core

The core in this repository is licensed under [Apache-2.0](LICENSE). Advanced placement and cost policies are developed in a separate private package and are not part of this repository.

## Documentation

The site has the full reference: <https://sparse-computing.vercel.app> (English and French). [`docs/LIMITATIONS.md`](docs/LIMITATIONS.md) is current and in English; the other in-repo reports are historical v0.1 notes in French, and English translations are welcome (see [CONTRIBUTING](CONTRIBUTING.md)).

## Contributing

Issues and pull requests are welcome. Start with [CONTRIBUTING.md](CONTRIBUTING.md) and the [ROADMAP](ROADMAP.md). Report security problems privately, see [SECURITY.md](SECURITY.md).
