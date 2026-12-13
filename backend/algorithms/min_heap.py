"""Binary min-heap and a streaming top-K selector built on it.

Problem it solves in this project
---------------------------------
The dashboard must rank 700+ zones (or 1.4 M trips) and show only the K best.
Sorting everything costs O(n log n). A size-K min-heap keeps only the current
K best candidates; its root is the *weakest* of them, so a new item either
beats the root (replace it) or is discarded immediately.

Pseudo-code
-----------
    top_k(stream, K):
        heap <- empty min-heap ordered by score
        for item in stream:
            if size(heap) < K:        push(heap, item)            # O(log K)
            else if score(item) > score(root(heap)):
                                      replace_root(heap, item)    # O(log K)
        result <- repeatedly pop() the heap            # ascending order
        return reverse(result)                         # best first

Complexity
----------
time  : O(n log K)  (each of n items costs at most one O(log K) heap operation)
space : O(K)        (the heap never holds more than K items)
For K = 10 and n = 1.4 M this is ~1.4 M cheap comparisons, versus a full
sort's ~29 M.
"""


class MinHeap:
    """Array-backed binary heap. Entries are (score, tiebreak, payload) tuples
    compared on score first, then tiebreak (insertion order), so payloads are
    never compared with each other."""

    def __init__(self):
        self._a = []

    def __len__(self):
        return len(self._a)

    def peek(self):
        return self._a[0]

    @staticmethod
    def _less(x, y):
        if x[0] != y[0]:
            return x[0] < y[0]
        return x[1] < y[1]

    def push(self, entry):
        a = self._a
        a.append(entry)
        i = len(a) - 1
        while i > 0:                                  # sift up
            parent = (i - 1) // 2
            if self._less(a[i], a[parent]):
                a[i], a[parent] = a[parent], a[i]
                i = parent
            else:
                break

    def _sift_down(self, i):
        a, n = self._a, len(self._a)
        while True:
            left, right, smallest = 2 * i + 1, 2 * i + 2, i
            if left < n and self._less(a[left], a[smallest]):
                smallest = left
            if right < n and self._less(a[right], a[smallest]):
                smallest = right
            if smallest == i:
                return
            a[i], a[smallest] = a[smallest], a[i]
            i = smallest

    def pop(self):
        a = self._a
        top = a[0]
        last = a.pop()
        if a:
            a[0] = last
            self._sift_down(0)
        return top

    def replace_root(self, entry):
        """Pop the root and push `entry` in one O(log n) step."""
        self._a[0] = entry
        self._sift_down(0)


def top_k(items, k, score):
    """Return the k items with the highest score(item), best first.

    `items` can be any iterable (a database cursor works - it is read once).
    Ties are broken by arrival order (earlier wins).
    """
    if k <= 0:
        return []
    heap = MinHeap()
    for order, item in enumerate(items):
        s = score(item)
        # negative order => earlier items rank *higher* among equal scores
        entry = (s, -order, item)
        if len(heap) < k:
            heap.push(entry)
        elif MinHeap._less(heap.peek(), entry):
            heap.replace_root(entry)
    out = []
    while len(heap):
        out.append(heap.pop())
    out.reverse()
    return [(e[0], e[2]) for e in out]
