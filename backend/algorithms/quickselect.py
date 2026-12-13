"""Quickselect: find the k-th smallest value without sorting everything.

Problem it solves in this project
---------------------------------
SQL has no MEDIAN() and means hide skew (a handful of 3-hour "trips" drag the
average up). The dashboard shows the median and 90th percentile of duration
and speed per hour of day. Sorting each hour's list is O(m log m); quickselect
finds the one value we need in O(m) on average.

Pseudo-code (three-way partition, so many equal values are handled in O(m))
---------------------------------------------------------------------------
    select(A, k):                         # k is 0-based rank
        loop:
            pivot <- median of (first, middle, last)
            partition A into  LESS (< pivot), EQUAL (== pivot), MORE (> pivot)
            if k < |LESS|:               A <- LESS
            elif k < |LESS| + |EQUAL|:   return pivot
            else:                        k <- k - |LESS| - |EQUAL|;  A <- MORE

Complexity
----------
time  : O(m) expected (each round discards a constant fraction), O(m^2) worst
        case; median-of-three makes the worst case very unlikely on real data
space : O(m) for the partition lists (the input list is not modified)
"""


def _median_of_three(a, b, c):
    if (a <= b <= c) or (c <= b <= a):
        return b
    if (b <= a <= c) or (c <= a <= b):
        return a
    return c


def quickselect(values, k):
    """Return the k-th smallest element (0-based) of `values`."""
    n = len(values)
    if not 0 <= k < n:
        raise IndexError("k out of range")
    data = values
    while True:
        pivot = _median_of_three(data[0], data[len(data) // 2], data[-1])
        less, equal, more = [], [], []
        for v in data:
            if v < pivot:
                less.append(v)
            elif v > pivot:
                more.append(v)
            else:
                equal.append(v)
        if k < len(less):
            data = less
        elif k < len(less) + len(equal):
            return pivot
        else:
            k -= len(less) + len(equal)
            data = more


def percentile(values, p):
    """Percentile p (0-100) with linear interpolation between ranks
    (same definition as numpy's default), via two quickselects."""
    n = len(values)
    if n == 0:
        return None
    pos = (n - 1) * p / 100.0
    lo = int(pos)
    frac = pos - lo
    low_val = quickselect(values, lo)
    if frac == 0 or lo + 1 >= n:
        return low_val
    high_val = quickselect(values, lo + 1)
    return low_val + (high_val - low_val) * frac
