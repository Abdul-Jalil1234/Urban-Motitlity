"""Stable top-down merge sort.

Used to order the small result sets the API builds in Python (e.g. zones with
equal trip counts keep a deterministic order). Written by hand so the project
does not depend on `sorted()` for its own ranking logic.

Pseudo-code
-----------
    merge_sort(A):
        if |A| <= 1: return A
        L <- merge_sort(first half);  R <- merge_sort(second half)
        return merge(L, R)

    merge(L, R):  # two pointers, always take the smaller head; on a tie take
                  # from L so equal elements keep their original order (stable)

Complexity: time O(n log n) in every case, space O(n).
"""


def merge_sort(items, key=None, reverse=False):
    """Return a new sorted list. `key` extracts the comparison value."""
    if key is None:
        def key(x):
            return x
    if reverse:
        return _sort_desc(list(items), key)   # ties still keep original order
    return _sort(list(items), key)


def _sort(a, key):
    if len(a) <= 1:
        return a
    mid = len(a) // 2
    return _merge(_sort(a[:mid], key), _sort(a[mid:], key), key, False)


def _sort_desc(a, key):
    if len(a) <= 1:
        return a
    mid = len(a) // 2
    return _merge(_sort_desc(a[:mid], key), _sort_desc(a[mid:], key), key, True)


def _merge(left, right, key, descending):
    out, i, j = [], 0, 0
    while i < len(left) and j < len(right):
        lk, rk = key(left[i]), key(right[j])
        take_left = (lk >= rk) if descending else (lk <= rk)   # ties -> left (stable)
        if take_left:
            out.append(left[i])
            i += 1
        else:
            out.append(right[j])
            j += 1
    out.extend(left[i:])
    out.extend(right[j:])
    return out
