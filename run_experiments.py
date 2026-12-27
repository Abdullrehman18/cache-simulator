"""Run every trace in traces/trace_info.csv through the experiment configurations.

Baseline: 16 KB, 32 B blocks, 4-way, LRU. Each experiment varies one parameter.
Writes results/results.csv (raw data) and results/<experiment>.png (graphs).

Usage:  python run_experiments.py
"""
import csv
import os
from multiprocessing import Pool

from cache_sim import Cache, read_trace

KB = 1024
BASE = dict(size=16 * KB, block=32, assoc="4", policy="LRU")

EXPERIMENTS = {
    "capacity": ("size", [4 * KB, 16 * KB, 64 * KB]),
    "block_size": ("block", [16, 32, 64, 128]),
    "associativity": ("assoc", ["1", "2", "4", "8", "full"]),
    "policy_4way": ("policy", ["LRU", "FIFO", "RANDOM"]),
    "policy_full": ("policy", ["LRU", "FIFO", "RANDOM"]),
}


def configs():
    for exp, (param, values) in EXPERIMENTS.items():
        for v in values:
            cfg = dict(BASE, **{param: v})
            if exp == "policy_full":
                cfg["assoc"] = "full"
            yield exp, param, v, cfg


def run_trace(info):
    addrs = read_trace(os.path.join("traces", info["trace"] + ".txt"))
    rows = []
    for exp, param, value, cfg in configs():
        c = Cache(cfg["size"], cfg["block"], cfg["assoc"], cfg["policy"])
        s = c.run(addrs)
        rows.append({**info, "experiment": exp, "varied": param, "value": value,
                     "size": cfg["size"], "block": cfg["block"], "assoc": cfg["assoc"],
                     "policy": c.policy, **s})
    print("done", info["trace"], flush=True)
    return rows


def plot(rows):
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except ImportError:
        print("matplotlib not installed: skipping graphs (pip install matplotlib)")
        return
    titles = {"matmul": "Matrix multiplication", "array_vs_list": "Array vs linked list",
              "search": "Linear vs binary search"}
    labels = {"size": "Cache capacity (KB)", "block": "Block size (bytes)",
              "assoc": "Associativity (ways)", "policy": "Replacement policy"}
    for exp, (param, values) in EXPERIMENTS.items():
        fig, axes = plt.subplots(1, len(titles), figsize=(9, 3.9))
        xs = [str(v // KB) if param == "size" else str(v) for v in values]
        for ax, (g, title) in zip(axes, titles.items()):
            pts = {(r["variant"], int(r["input_size"]), str(r["value"])): 100 * float(r["miss_rate"])
                   for r in rows if r["workload"] == g and r["experiment"] == exp}
            # colour = program, line style = input size, so overlapping lines stay visible
            for color, variant in zip(("tab:blue", "tab:orange"), sorted({k[0] for k in pts})):
                for (style, width), n in zip((("-", 3.0), ("--", 1.3)), sorted({k[1] for k in pts})):
                    ax.plot(xs, [pts[variant, n, str(v)] for v in values], style, lw=width,
                            color=color, alpha=0.5 if style == "-" else 1, marker="o", ms=4,
                            label=f"{variant}, {n:,}")
            ax.set_title(title, fontsize=11)
            ax.set_xlabel(labels[param])
            ax.set_ylim(bottom=0)
            ax.grid(alpha=0.3)
            ax.legend(fontsize=8, loc="upper center", bbox_to_anchor=(0.5, -0.2), ncol=1, frameon=False)
        axes[0].set_ylabel("Miss rate (%)")
        fig.tight_layout()
        fig.savefig(os.path.join("results", f"{exp}.png"), dpi=200)
        plt.close(fig)


def main():
    with open(os.path.join("traces", "trace_info.csv")) as f:
        infos = list(csv.DictReader(f))
    with Pool() as pool:
        rows = [r for part in pool.map(run_trace, infos) for r in part]
    os.makedirs("results", exist_ok=True)
    with open(os.path.join("results", "results.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    plot(rows)
    print("wrote results/results.csv")


if __name__ == "__main__":
    main()
