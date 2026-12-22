# Sparse Computing

**Get more from your compute. Know what you got.**

Free, open-source software for people who rent, buy, sell, lend against or run computers and GPUs. It shows what you pay for and do not use, finds the fastest way to run a job with exactly the same answer, and keeps a **signed record** anyone can check of what a machine or an AI decision really did. "Independent" means we sell no GPU, no cloud and no hardware, so no result helps or hurts our income.

| If you... | Sparse gives you | Command |
|---|---|---|
| **rent a GPU** | a test against limits you and the provider agreed in advance, and a signed result a script (or an escrow) can act on | `sparse accept` |
| **buy or sell used GPUs** | the same test, with each unit's serial number, temperature and power during a sustained run | `sparse accept`, `sparse passport` |
| **pay an AI or GPU bill** | hours paid and not used, a cost range before you launch a job, a bill checked against the jobs you ran | `sparse waste`, `sparse budget` |
| **must show how an AI result was made** | a record anyone can run again to get the same output, digit for digit | `sparse replay` |
| **score ads, credit, claims, health cases, alerts or fraud at scale** | the cost and the best place to run a batch of scores (twelve sector presets, synthetic data), and a re-run of any decision to compare outputs; see [use cases](https://sparse-computing.vercel.app/docs/usecases.html) | `sparse optimize compute --family pk_credit`, `sparse replay` |
| **want a job done sooner** | the fastest way that gives exactly the same answer | `sparse accelerate`, `sparse algos` |

It does not add RAM, cores or GPUs, and it says plainly what it could not test.

> **Status: early-stage open-source toolkit, no customer yet** (latest version and changes: [CHANGELOG](CHANGELOG.md)). Everything here was built and measured on a single 2017 MacBook Pro (Intel i7-7660U, 2 cores, 16 GB). Nothing has run on a second machine or on a data-center GPU: the NVIDIA readings of `accept`, `waste` and `energy` were written from NVIDIA's documentation and never met a real NVIDIA GPU. See [Limitations](docs/LIMITATIONS.md), [what is not tested](docs/TESTS_NOT_DONE.md) and the [site](https://sparse-computing.vercel.app).

[Français](README.fr.md)

## Four verbs

| | Question | Commands |
|---|---|---|
| **Prove** | Can I show someone else what ran, on which machine, and that the answer was right? | `accept`, `passport`, `replay`, `verify`, `screen`, `attest` |
| **Find waste** | What am I paying for and not using? What will this cost? | `waste`, `budget`, `energy`, `audit`, `status`, `devices`, `agent` / `fleet`, `watch`, `dashboard`, `market` |
| **Run faster** | Where should this job run, and how do I get the same answer sooner? | `optimize`, `accelerate`, `algos`, `bench` |
| **Run anywhere** | Can this program, built for another system, run here, and by which route? | `plan`, `run`, `desktop`, `automotive` |

## Prove before you pay: `sparse accept`

You and the provider (or the buyer, or the lender) write the limits down first, in a small JSON file. The test loads the machine for that long with calculations whose answer is known exactly, reads each GPU's own temperature, power and memory-error counter, serial number and count, compares every reading with the file, and signs the result together with the file's hash. Anyone can check the result against the same file.

```bash
cat > agreed.json <<'EOF2'
{"name": "8x H100 rental", "duration_s": 3600, "gpu_count": 8, "serials": ["1650000000001"],
 "max_temp_c": 85, "max_power_w": 700, "max_uncorrected_ecc": 0}
EOF2
sparse attest init                                          # once: your signing key
sparse accept run --spec agreed.json --out result.json      # exit 0 pass, 1 fail, 2 incomplete
sparse accept check result.json --spec agreed.json --pubkey <hex>
```

It fails closed: a limit that could not be measured (no serial reported, no ECC counter, a GPU that ran no calculation) makes the result `incomplete`, never `pass`. A `check` also fails if the result was made against a different file than the one you hold.

Not tested: any NVIDIA GPU. Here it was run on a Mac with no temperature sensor, where it correctly answered `incomplete`. A passing result is not a clean bill of health: a unit can pass every known-answer calculation and still corrupt other data ([docs/VERIFY.md](docs/VERIFY.md)).

## Find waste: `sparse waste`, `sparse budget`, `sparse energy`

```bash
sparse waste sample readings.jsonl --duration 3600          # utilisation of every NVIDIA GPU (the CPU if none)
sparse waste report readings.jsonl --usd-per-hour 2.5       # hours observed, hours idle, what the idle hours cost
sparse budget forecast --estimate 12 --ceiling 20           # typical and bad-case cost, from how wrong past estimates were
sparse budget reconcile --invoice bill.csv --jobs jobs.jsonl  # charges no job explains, jobs never billed
sparse energy run --usd-per-kwh 0.2 -- python train.py      # electricity used while the command ran
```

Only what was observed is counted: no extrapolation to a month, and no money figure unless you give a price. `forecast` needs at least 5 past jobs in the planner's ledger and says "not measured" otherwise. `energy` reads NVIDIA power and Intel RAPL counters and says "not measured" when the machine has neither, as this Mac does; it never substitutes a rated power. Utilisation is how busy a device was, not whether the work was useful. All three were tested with simulated and hand-made data only.

## Replay an AI decision: `sparse replay`

A log says what a system claims it did. A replay bundle lets a second person run the same input through the same model and compare the output. It works only when the model's arithmetic is exactly reproducible (integers, no rounding that depends on the machine); otherwise replay can only fail, and it says so.

```bash
sparse replay verify bundle.json --replay my_model.py:replay --pubkey <hex>
```

The bundle (`sparse_computing.replay`) stores a hash of each input and of each output, the model's fingerprint, and optionally the inputs themselves, all signed. Leave the inputs out to keep personal data out of the record: the verifier then supplies them and they are checked against the stored hash. Sparse does not run your model: you give it a function returning the output digest. A match shows the model reproduces this output on this input, not that the model is right or fair. Tested on a small all-integer model; not tested at the size of a production model.

Sample inputs for these tools are in [examples/](examples/README.md); they are made up, and a test keeps them working.

## Run anywhere: `sparse plan`, `sparse run`, `sparse desktop`

`sparse plan app.exe` reads a program (Linux, Windows or WebAssembly; x86-64 or ARM64), says which systems it was built for, and lists the ways to run it here: directly, in a micro-VM (QEMU), under Wine, through WASI, or in a container. `sparse run` takes the first route that works. `sparse desktop xterm` runs a small Linux graphical program in a container and shows it in your browser (loopback only, one-time password).

What has run: Linux and WebAssembly programs through the micro-VM and WASI; a static Linux program in a container; Wine's own Notepad (a window appeared; we could not capture its contents). **No other Windows program was tried, and there is no Windows virtual machine route (no licence).** This engine chooses among Wine, QEMU and Docker, which already exist; CrossOver, Parallels and UTM are more complete. What we add is choosing the route automatically and a record of how the result was produced.

## Use the whole machine

`sparse accelerate` runs a calculation written as a Sparse kernel on the CPU (vectorised, every core), the GPU, and both at once, keeps the fastest way **that gives exactly the CPU's result**, and remembers it.

```bash
sparse accelerate mandelbrot --n 1536 --params '{"iters":2000}' --runs 100
sparse accelerate my_kernels.py:score --n 4096 --params '{"signals":64}'      # your own kernel
```

Measured on one 2017 MacBook Pro (2 cores, integrated Intel GPU): the vectorised CPU was 4x to 8x faster than the previous CPU back end with identical output. Sharing one calculation between CPU and GPU gained 1.6x on one kernel, 1.2x on another and was slower than the GPU alone on the third (`benchmarks/results/coexec.json`), so `accelerate` only shares when it measured a gain. Not measured: a PC with a separate graphics card, NVIDIA, AMD, Linux. It does not speed up programs you did not write as kernels. Float `sin`/`exp` differ slightly between CPU and GPU, so such kernels stay on the CPU unless you pass `--allow-rounding`.

## Your own PC: `sparse home`

```bash
sparse home --open
```

A local page about one machine, yours: what it is and how busy it is; what it costs to leave on (you type the draw in watts and your tariff, because most PCs have no power sensor, and it says "not measured" when that is the case); how fast it really is at one task on the CPU, the GPU and both, with any device whose answer differs from the CPU's left out; how many hours it sat idle, watched over time (off until you click; a pause is a gap, never idle time); whether renting your GPU out would earn more than the electricity (it reads Vast.ai's public offer list when you click, nothing about you is sent, and it says "almost nothing" when that is the answer); and a signed passport you can show a buyer.

A panel also gives the line that adds Sparse to your AI agent (Claude Code, Cursor or any MCP client) so you can just ask it; see `sparse mcp` below.

It is served on `127.0.0.1` only, behind a random key. Nothing is sent anywhere except that one price lookup. Not tried: Windows, a PC with a separate NVIDIA card (tested on one 2017 MacBook Pro with an integrated Intel GPU, where the price lookup correctly says there is no NVIDIA card to compare). The passport needs a signing key made once with `sparse attest init`.

## For a team: `sparse team`

`sparse team` starts the console and the fleet hub in one process, creates the master key and the credentials on first use, and prints the line to run on each other machine (`sparse agent --hub HOST:7700 --token-file node.token`). It listens on this machine only; `--lan` opens the hub port to your local network, which is plain TCP without TLS, so use it on a network you trust. Tried on one machine over loopback.

## When the machine overheats: `sparse cool`

Several heavy jobs at once (test suites from two coding agents, a virtual machine, a dev server) can push a two-core laptop into thermal throttling, where the system cuts the CPU to a fraction of its speed and everything stalls.

```
sparse cool                      # verdict, what uses the machine most, what would help (changes nothing)
sparse cool watch                # the same, refreshed
sparse cool wait                 # block until the machine is cool and not overloaded
sparse cool run -- pytest -q     # one heavy job at a time on this machine, low priority, paused while throttled
```

`run` pauses only the command you gave it, never another process, and stops pausing after a cap (`--max-pause`) so a hot machine cannot hold a job forever. On a Mac no temperature is readable without administrator rights, so the heat signal is the system's own CPU speed limit; a missing limit is reported as "no limit recorded", not as cool. Linux reads the thermal zones when present. Not supported on Windows. Tried on one 2017 two-core MacBook.

## For your coding agent: `sparse mcp`

`sparse mcp` is a Model Context Protocol server (standard input and output), so an agent such as Claude Code or Cursor can answer "can my PC run this?", "what does it cost to leave on?" or "is this report genuine?" for someone who does not type commands. Add it to the agent's MCP settings with the command `sparse` and the argument `mcp`.

It is read-only on purpose: eight tools for machine and load, heat and overload, power, electricity cost and rent-out estimate (arithmetic on numbers you give it, never guessed), one short speed test, a check of a signed document, and idle hours from a utilisation file. It never signs, so the agent cannot use your private key; it writes no file, makes no network request and runs no command you supply (it reads system information through fixed read-only calls). Not tried with a real agent client yet.

## Hosted layer: `sparse hosted`

```bash
sparse hosted account "my lab"     # prints an API key once
sparse hosted serve --trial-ends 2027-06-30
```

A small service for the person who does not want to install anything, and for the sender who wants a third party to vouch that a document existed. `POST /v1/verify` checks any signed Sparse document with no account and stores nothing. An account can register a public key with a label, ask for a **receipt** (the service countersigns "this exact document, validly signed by this key, was seen at this time"), optionally archive the body, and read its usage. Anyone can fetch a receipt by report hash and check it offline with `sparse hosted verify-receipt --file receipt.json --notary-pubkey <key>`. If one key signs two different reports that claim the same previous report, the receipt says so.

A receipt does not prove the measurement is true, who owns the key (the label is not checked), or that the machine ran unmodified software; the text is inside every receipt. The service takes no payment: prices come only from a file you pass with `--pricing` (default: free), and until `--trial-ends` each charge is recorded as free next to what it would have cost. It listens on `127.0.0.1` unless you pass `--host`; put TLS in front before exposing it. Tried on one laptop over loopback only: not deployed, no real traffic.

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
| Acceptance test against agreed limits (`sparse accept`), waste, budget and energy reports, replayable AI-decision records (`sparse replay`); simulated and hand-made data only | first components | `tests/test_proof_tools.py`, [docs/VERIFY.md](docs/VERIFY.md) |
| AI, Intelligence | first components (toy model) | `tests/test_engines.py`, `tests/test_domains.py` |

Measured on the reference machine (AC power): Numba JIT ×31.6 over pure Python with an identical result; 0.88 s to boot an isolated Linux micro-VM on macOS; −75 % local RAM for a skewed-access dataset at 107× the mean access latency. Full table and conditions: [docs/RESULTATS.fr.md](docs/RESULTATS.fr.md).

## Words used here

- **Kernel**: a small calculation function that runs the same way on a CPU or a GPU.
- **Same result, digit for digit**: not "close", the exact same numbers. This is what we check before keeping a faster way.
- **Passport**: a signed record of one machine (its GPUs, the tests it passed, how fast it was). It proves the file was not altered; it does not prove who made it.
- **Independent**: we sell no GPU, no cloud and no hardware, so no result helps or hurts our income.
- **Replay**: running the same input through the same model again, to see whether the output is identical.
- **Spec**: the limits both sides agree on before a test, in a small JSON file whose hash goes into the signed result.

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
