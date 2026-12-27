"""Configurable cache simulator.

Supports direct-mapped (assoc=1), N-way set-associative and fully associative
(assoc='full') caches with LRU, FIFO and Random replacement.
Byte-addressed; reads and writes are both treated as accesses (write-allocate).

Usage:
    python cache_sim.py traces/matmul_ijk_N64.txt --size 16384 --block 32 --assoc 4 --policy LRU
"""
import argparse
import random
from collections import OrderedDict


def log2(x):
    if x <= 0 or x & (x - 1):
        raise ValueError(f"{x} must be a power of two")
    return x.bit_length() - 1


class Cache:
    def __init__(self, size, block, assoc, policy="LRU", seed=42):
        self.size, self.block = size, block
        num_lines = size // block
        self.assoc = num_lines if assoc in ("full", 0) else int(assoc)
        if num_lines % self.assoc:
            raise ValueError("size/block must be a multiple of assoc")
        self.num_sets = num_lines // self.assoc
        self.offset_bits = log2(block)
        self.index_bits = log2(self.num_sets)
        # Direct-mapped has only one candidate line, so policy is irrelevant.
        self.policy = "N/A" if self.assoc == 1 else policy.upper()
        if self.policy not in ("LRU", "FIFO", "RANDOM", "N/A"):
            raise ValueError("policy must be LRU, FIFO or RANDOM")
        self.rng = random.Random(seed)
        # LRU/FIFO: OrderedDict of tags, oldest/least-recent first.
        # RANDOM: list of tags (+ set for O(1) lookup) so a random victim is O(1).
        if self.policy == "RANDOM":
            self.sets = [([], set()) for _ in range(self.num_sets)]
        else:
            self.sets = [OrderedDict() for _ in range(self.num_sets)]
        self.hits = self.misses = 0

    def decompose(self, addr):
        """Return (tag, index, offset) for a byte address."""
        offset = addr & (self.block - 1)
        index = (addr >> self.offset_bits) & (self.num_sets - 1)
        tag = addr >> (self.offset_bits + self.index_bits)
        return tag, index, offset

    def access(self, addr):
        """Access one byte address. Returns True on hit."""
        tag, index, _ = self.decompose(addr)
        s = self.sets[index]
        if self.policy == "RANDOM":
            lines, present = s
            if tag in present:
                self.hits += 1
                return True
            self.misses += 1
            if len(lines) >= self.assoc:
                i = self.rng.randrange(len(lines))
                present.discard(lines[i])
                lines[i] = tag
            else:
                lines.append(tag)
            present.add(tag)
            return False
        if tag in s:
            self.hits += 1
            if self.policy == "LRU":
                s.move_to_end(tag)  # FIFO keeps insertion order on hits
            return True
        self.misses += 1
        if len(s) >= self.assoc:
            s.popitem(last=False)  # evict oldest (FIFO) / least recent (LRU)
        s[tag] = None
        return False

    def run(self, addresses):
        for a in addresses:
            self.access(a)
        return self.stats()

    def stats(self):
        total = self.hits + self.misses
        return {
            "accesses": total,
            "hits": self.hits,
            "misses": self.misses,
            "hit_rate": self.hits / total if total else 0.0,
            "miss_rate": self.misses / total if total else 0.0,
        }


def read_trace(path):
    """Trace lines look like 'R 0x1000' or 'W 0x1000' (a bare '0x1000' also works)."""
    with open(path) as f:
        return [int(line.split()[-1], 16) for line in f if line.strip()]


def main():
    p = argparse.ArgumentParser(description="Cache simulator")
    p.add_argument("trace")
    p.add_argument("--size", type=int, default=16384, help="capacity in bytes")
    p.add_argument("--block", type=int, default=32, help="block size in bytes")
    p.add_argument("--assoc", default="4", help="1 = direct-mapped, N = N-way, 'full' = fully associative")
    p.add_argument("--policy", default="LRU", help="LRU | FIFO | RANDOM")
    p.add_argument("--seed", type=int, default=42, help="seed for RANDOM policy")
    a = p.parse_args()
    c = Cache(a.size, a.block, a.assoc, a.policy, a.seed)
    s = c.run(read_trace(a.trace))
    print(f"Cache: {a.size} B, block {a.block} B, {c.assoc}-way, {c.num_sets} sets, policy {c.policy}")
    print(f"Total accesses : {s['accesses']}")
    print(f"Hits           : {s['hits']}")
    print(f"Misses         : {s['misses']}")
    print(f"Hit rate       : {s['hit_rate']:.4f}")
    print(f"Miss rate      : {s['miss_rate']:.4f}")


if __name__ == "__main__":
    main()
