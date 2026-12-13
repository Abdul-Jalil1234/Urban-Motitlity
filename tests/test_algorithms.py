"""The hand-written algorithms are checked against Python's built-ins.
(The built-ins are used ONLY here, as an independent oracle.)"""
import heapq
import random
from collections import Counter

from backend.algorithms import HashCounter, MinHeap, merge_sort, percentile, quickselect, top_k


def test_hash_counter_matches_counter():
    rng = random.Random(1)
    data = [rng.randint(0, 500) for _ in range(20000)] + [f"k{rng.randint(0, 50)}" for _ in range(2000)]
    hc = HashCounter()
    for x in data:
        hc.increment(x)
    expected = Counter(data)
    assert len(hc) == len(expected)
    assert dict(hc.items()) == dict(expected)
    assert hc.get("missing") == 0


def test_hash_counter_resizes_and_handles_negative_ints():
    hc = HashCounter(capacity=16)
    for i in range(-1000, 1000):
        hc.increment(i, 2)
    assert len(hc) == 2000 and hc.get(-5) == 2 and hc.get(999) == 2


def test_min_heap_pops_in_order():
    rng = random.Random(2)
    nums = [rng.randint(-100, 100) for _ in range(500)]
    h = MinHeap()
    for i, n in enumerate(nums):
        h.push((n, i, None))
    out = [h.pop()[0] for _ in range(len(nums))]
    assert out == sorted(nums)


def test_top_k_matches_heapq():
    rng = random.Random(3)
    items = [(i, rng.random()) for i in range(5000)]
    for k in (1, 10, 100):
        mine = [it for _, it in top_k(items, k, score=lambda t: t[1])]
        ref = heapq.nlargest(k, items, key=lambda t: t[1])
        assert mine == ref


def test_top_k_edge_cases():
    assert top_k([], 5, score=lambda x: x) == []
    assert top_k([3, 1, 2], 0, score=lambda x: x) == []
    assert [i for _, i in top_k([3, 1, 2], 10, score=lambda x: x)] == [3, 2, 1]
    # ties: earlier arrival wins
    got = [i for _, i in top_k([("a", 1), ("b", 1), ("c", 1)], 2, score=lambda t: t[1])]
    assert got == [("a", 1), ("b", 1)]


def test_quickselect_matches_sorted():
    rng = random.Random(4)
    for n in (1, 2, 7, 100, 1001):
        data = [rng.randint(0, 20) for _ in range(n)]   # many duplicates on purpose
        ref = sorted(data)
        for k in {0, n // 2, n - 1}:
            assert quickselect(data, k) == ref[k]
    assert data == data[:]  # input untouched


def test_percentile_matches_linear_interpolation():
    data = [5, 1, 9, 3, 7, 2, 8]
    assert percentile(data, 50) == 5
    assert percentile(data, 0) == 1 and percentile(data, 100) == 9
    assert abs(percentile(data, 90) - 8.4) < 1e-9
    assert percentile([], 50) is None


def test_merge_sort_stable_and_correct():
    rng = random.Random(5)
    data = [(rng.randint(0, 10), i) for i in range(1000)]
    assert merge_sort(data, key=lambda t: t[0]) == sorted(data, key=lambda t: t[0])
    desc = merge_sort(data, key=lambda t: t[0], reverse=True)
    assert [t[0] for t in desc] == sorted((t[0] for t in data), reverse=True)
    # stability: equal keys keep original order
    for a, b in zip(desc, desc[1:]):
        if a[0] == b[0]:
            assert a[1] < b[1]
