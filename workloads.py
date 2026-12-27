"""Workload programs that generate memory-access traces by actually running.

Every data structure gets its own non-overlapping simulated address range.
Element sizes: int = 4 bytes; linked-list node = 8 bytes (4-byte value + 4-byte next pointer).
Each access is recorded as 'R <addr>' or 'W <addr>' in traces/<name>.txt.

Workloads
  Category A: matrix multiplication, ijk vs ikj (same input matrices)
  Category B: array vs linked-list traversal (same values)
              linear vs binary search (same sorted array and same keys)

Usage:  python workloads.py            (generates every trace listed in SIZES)
"""
import csv
import os
import random

INT = 4
NODE = 8
SEED = 2026

# Two input sizes per workload. Change these to your group's parameters.
# shortcut: matrix N kept small because Python simulates ~1M accesses/sec; ijk at N=2560
# would be ~33 billion accesses. Raise N only if you have time to wait.
SIZES = {
    "matmul": [64, 96],
    "list": [50_000, 100_000],
    "search": [50_000, 100_000],
}
SEARCH_KEYS = 20  # same keys for linear and binary search

OUT = "traces"


class Tracer:
    def __init__(self):
        self.trace = []

    def r(self, addr):
        self.trace.append(("R", addr))

    def w(self, addr):
        self.trace.append(("W", addr))

    def save(self, name):
        os.makedirs(os.path.join(OUT, "samples"), exist_ok=True)
        lines = [f"{op} {a:#x}\n" for op, a in self.trace]
        with open(os.path.join(OUT, f"{name}.txt"), "w") as f:
            f.writelines(lines)
        with open(os.path.join(OUT, "samples", f"{name}_sample.txt"), "w") as f:
            f.writelines(lines[:100])
        return len(lines)


# ---------- Category A: matrix multiplication ----------
def matrices(n):
    rng = random.Random(SEED)
    A = [[rng.randint(0, 9) for _ in range(n)] for _ in range(n)]
    B = [[rng.randint(0, 9) for _ in range(n)] for _ in range(n)]
    return A, B


def matmul(n, order):
    A, B = matrices(n)
    C = [[0] * n for _ in range(n)]
    baseA = 0x10000000
    baseB = baseA + n * n * INT
    baseC = baseB + n * n * INT
    addr = lambda base, i, j: base + (i * n + j) * INT  # row-major
    t = Tracer()
    if order == "ijk":
        for i in range(n):
            for j in range(n):
                s = 0
                for k in range(n):
                    t.r(addr(baseA, i, k))
                    t.r(addr(baseB, k, j))
                    s += A[i][k] * B[k][j]
                C[i][j] = s
                t.w(addr(baseC, i, j))
    else:  # ikj
        for i in range(n):
            for k in range(n):
                a = A[i][k]
                t.r(addr(baseA, i, k))
                for j in range(n):
                    t.r(addr(baseB, k, j))
                    t.r(addr(baseC, i, j))
                    C[i][j] += a * B[k][j]
                    t.w(addr(baseC, i, j))
    return t, C


# ---------- Category B: array vs linked list ----------
def array_traversal(n):
    rng = random.Random(SEED)
    values = [rng.randint(0, 1000) for _ in range(n)]
    base = 0x20000000
    t = Tracer()
    total = 0
    for i in range(n):
        t.r(base + i * INT)
        total += values[i]
    t.w(0x2F000000)  # store result
    return t, total


def linked_list_traversal(n):
    rng = random.Random(SEED)
    values = [rng.randint(0, 1000) for _ in range(n)]  # same values as the array
    # Nodes are allocated in a pool, but in shuffled order: node k lives in slot slots[k].
    slots = list(range(n))
    random.Random(SEED + 1).shuffle(slots)
    base = 0x30000000
    node_addr = [base + s * NODE for s in slots]
    nxt = list(range(1, n)) + [None]
    t = Tracer()
    total, cur = 0, 0
    while cur is not None:
        t.r(node_addr[cur])          # read value
        total += values[cur]
        t.r(node_addr[cur] + INT)    # read next pointer
        cur = nxt[cur]
    t.w(0x3F000000)
    return t, total


# ---------- Category B: linear vs binary search ----------
def search_data(n):
    rng = random.Random(SEED)
    arr = sorted(rng.sample(range(n * 10), n))
    keys = [rng.choice(arr) if rng.random() < 0.8 else rng.randint(0, n * 10) for _ in range(SEARCH_KEYS)]
    return arr, keys


def linear_search(n):
    arr, keys = search_data(n)
    base = 0x40000000
    t = Tracer()
    found = 0
    for key in keys:
        for i in range(n):
            t.r(base + i * INT)
            if arr[i] == key:
                found += 1
                break
    return t, found


def binary_search(n):
    arr, keys = search_data(n)
    base = 0x40000000
    t = Tracer()
    found = 0
    for key in keys:
        lo, hi = 0, n - 1
        while lo <= hi:
            mid = (lo + hi) // 2
            t.r(base + mid * INT)
            if arr[mid] == key:
                found += 1
                break
            if arr[mid] < key:
                lo = mid + 1
            else:
                hi = mid - 1
    return t, found


def main():
    rows = []
    jobs = []
    for n in SIZES["matmul"]:
        jobs += [(f"matmul_ijk_N{n}", "matmul", "ijk", n, lambda n=n: matmul(n, "ijk")),
                 (f"matmul_ikj_N{n}", "matmul", "ikj", n, lambda n=n: matmul(n, "ikj"))]
    for n in SIZES["list"]:
        jobs += [(f"array_n{n}", "array_vs_list", "array", n, lambda n=n: array_traversal(n)),
                 (f"linkedlist_n{n}", "array_vs_list", "linkedlist", n, lambda n=n: linked_list_traversal(n))]
    for n in SIZES["search"]:
        jobs += [(f"linear_search_n{n}", "search", "linear", n, lambda n=n: linear_search(n)),
                 (f"binary_search_n{n}", "search", "binary", n, lambda n=n: binary_search(n))]

    results = {}
    for name, workload, variant, n, fn in jobs:
        t, result = fn()
        length = t.save(name)
        results[name] = result
        reads = sum(op == "R" for op, _ in t.trace)
        rows.append([name, workload, variant, n, length, reads, length - reads])
        print(f"{name:28s} accesses={length}")

    # Alternative implementations must compute the same answer on the same input.
    for n in SIZES["matmul"]:
        assert results[f"matmul_ijk_N{n}"] == results[f"matmul_ikj_N{n}"]
    for n in SIZES["list"]:
        assert results[f"array_n{n}"] == results[f"linkedlist_n{n}"]
    for n in SIZES["search"]:
        assert results[f"linear_search_n{n}"] == results[f"binary_search_n{n}"]

    with open(os.path.join(OUT, "trace_info.csv"), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["trace", "workload", "variant", "input_size", "accesses", "reads", "writes"])
        w.writerows(rows)


if __name__ == "__main__":
    main()
