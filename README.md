# Configurable Cache Simulator (COAL Assignment)

Python cache simulator + workload trace generators + experiment runner.

Group: Abdul Rehman (25SP-029-CS), Abdullah (25SP-045-CS), Abdul Basir (25SP-050-CS). Instructor: Talha Ahmed.
Technical report: [report/Cache_Simulator_Report.docx](report/Cache_Simulator_Report.docx)

| File | Purpose |
|------|---------|
| `cache_sim.py` | Simulator: direct-mapped, 2/4/8-way, fully associative; LRU / FIFO / Random |
| `workloads.py` | Runs the workloads and records every memory access to `traces/` |
| `run_experiments.py` | Runs every trace on every config → `results/results.csv` + graphs |
| `gui.py` + `web/index.html` | Browser GUI (liquid-glass design) served locally |
| `gui_tk.py` | Simple Tkinter GUI (fallback, no browser needed) |
| `test_cache.py` | Hand-checked tests for tag/index math, conflicts, LRU vs FIFO |

## Requirements

Python 3.8+. `matplotlib` only for graphs: `pip install -r requirements.txt`

## Reproduce everything

```
python test_cache.py          # sanity checks
python workloads.py           # generate traces (~15 s)
python run_experiments.py     # all experiments + graphs (~1 min)
```

## Run one workload on one configuration

```
python cache_sim.py traces/matmul_ijk_N64.txt --size 16384 --block 32 --assoc 4 --policy LRU
```

- `--size` capacity in bytes, `--block` block size in bytes (powers of two)
- `--assoc` `1` = direct-mapped, `2`/`4`/`8` = set-associative, `full` = fully associative
- `--policy` `LRU` | `FIFO` | `RANDOM` (ignored for direct-mapped), `--seed` for Random

Output: total accesses, hits, misses, hit rate, miss rate.

### GUI

```
python gui.py
```

Opens the app in its own window (Microsoft Edge app mode, or your default browser if Edge
is missing). Standard library only; it runs a local server on http://127.0.0.1:8765 that
stops when the last window closes. Results come from the same `Cache` class as the CLI.
Plain Tkinter version: `python gui_tk.py`. Launch/close test: `python test_gui.py`.

## Windows app

`CacheSimulator.exe` runs directly, without installing. `CacheSimulator-Setup.exe` installs the
same app with Start menu and desktop shortcuts. Neither needs Python or admin rights. The first launch takes
about 15 s because the app runs the workloads to generate its traces, which are kept in
`%LOCALAPPDATA%\CacheSimulator` and removed on uninstall.

To build both (output: `CacheSimulator.exe` and `installer/Output/CacheSimulator-Setup.exe`):

```
pip install pyinstaller
winget install JRSoftware.InnoSetup
powershell -ExecutionPolicy Bypass -File build.ps1
```

## How the simulator works

Address split for a byte address: `offset = addr & (block-1)`,
`index = (addr >> log2(block)) & (sets-1)`, `tag = addr >> (log2(block)+log2(sets))`,
where `sets = size / (block × assoc)`. Each set holds tags in an ordered dict:
LRU moves a tag to the end on a hit and evicts the front; FIFO evicts the front but
does not reorder on hits; Random evicts a random line (seeded, so reproducible).
Reads and writes are both counted as accesses (write-allocate).

## Workloads and trace generation

Addresses are simulated (byte-addressed) and computed while the real program runs:
`addr = base + index × element_size`. Each data structure has its own address range.
Trace format: one access per line, `R 0x10000000` or `W 0x10000000`.
`traces/trace_info.csv` records each trace's input size, length, reads and writes.
`traces/samples/` holds the first 100 lines of every trace.

| Workload | Category | Variants (same input data) | Input sizes | Element size |
|----------|----------|----------------------------|-------------|--------------|
| Matrix multiplication | A | ijk vs ikj | N = 64, 96 | int 4 B, row-major |
| Array vs linked-list traversal | B | array vs shuffled linked list | n = 50,000, 100,000 | int 4 B; node 8 B (value + next) |
| Linear vs binary search | B | linear vs binary, 20 keys | n = 50,000, 100,000 | int 4 B |

Each pair of variants is checked to give the same answer (same product matrix, same sum,
same number of keys found). Input sizes are in `SIZES` at the top of `workloads.py`. Very large matrices (e.g. 2560×2560) give
billions of accesses, which pure Python cannot simulate in reasonable time.

## Experiments

Baseline: 16 KB, 32 B blocks, 4-way, LRU. One parameter changes at a time:

| Experiment | Values |
|------------|--------|
| capacity | 4 KB, 16 KB, 64 KB |
| block_size | 16, 32, 64, 128 B |
| associativity | 1 (direct-mapped), 2, 4, 8, full |
| policy_4way / policy_full | LRU, FIFO, Random |

Raw data: `results/results.csv`. Graphs: `results/<experiment>.png`.

### Cases where the expected improvement does not happen
- **Associativity:** `matmul_ijk_N64` miss rate rises from 2.7% (direct-mapped) to 8.6% (8-way).
  Column-wise access of B under LRU evicts each line just before it is reused.
- **Capacity:** `matmul_ikj_N96` has the same miss rate at 4 KB and 16 KB.
- **Policy:** for `matmul_ijk_N96` 4-way, FIFO beats LRU; for `matmul_ijk_N64` Random beats LRU.
- **Block size / capacity:** the linked list stays near 49% misses whatever the block size
  or capacity — scattered nodes give no spatial locality.
