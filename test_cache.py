"""Hand-checked cases for the simulator. Run: python test_cache.py"""
from cache_sim import Cache


def test_decompose():
    c = Cache(1024, 16, 1)  # 64 sets: 4 offset bits, 6 index bits
    assert c.decompose(0x1234) == (0x1234 >> 10, (0x1234 >> 4) & 63, 0x4)


def test_spatial_locality():
    c = Cache(1024, 16, 1)
    c.run([0x0, 0x4, 0x8, 0xC, 0x10])  # one block of 16 B, then a new block
    assert (c.hits, c.misses) == (3, 2)


def test_direct_mapped_conflict():
    c = Cache(1024, 16, 1)
    c.run([0x0, 0x400, 0x0, 0x400])  # same index, different tag -> ping-pong
    assert c.misses == 4
    c = Cache(1024, 16, 2)
    c.run([0x0, 0x400, 0x0, 0x400])  # 2-way removes the conflict
    assert (c.hits, c.misses) == (2, 2)


def test_lru_vs_fifo():
    trace = [0x0, 0x10, 0x0, 0x20, 0x0]  # fully associative, 2 lines of 16 B
    lru = Cache(32, 16, "full", "LRU"); lru.run(trace)
    fifo = Cache(32, 16, "full", "FIFO"); fifo.run(trace)
    assert (lru.hits, lru.misses) == (2, 3)   # LRU keeps 0x0 (recently used)
    assert (fifo.hits, fifo.misses) == (1, 4)  # FIFO evicts 0x0 (oldest)


def test_random_reproducible():
    trace = [i * 16 for i in range(50)] * 3
    a = Cache(128, 16, "full", "RANDOM", seed=1); a.run(trace)
    b = Cache(128, 16, "full", "RANDOM", seed=1); b.run(trace)
    assert a.stats() == b.stats()


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("ok", name)
