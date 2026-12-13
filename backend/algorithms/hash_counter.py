"""Open-addressing hash table that counts occurrences of keys.

Written from scratch (no dict, set or collections.Counter is used for the
storage). Keys may be ints or strings.

Design
------
* Two parallel arrays `_keys` / `_counts` of power-of-two capacity.
* Collisions are resolved by linear probing: on a clash, try the next slot.
* Load factor is kept <= 0.6; when exceeded the table doubles and every key is
  re-inserted (rehash). Doubling makes insertion amortised O(1).
* Integer keys use Fibonacci (multiplicative) hashing; strings use FNV-1a.

Complexity
----------
increment / get : O(1) expected, O(n) worst case (all keys collide)
resize          : O(n), amortised away over n inserts
space           : O(n)
"""

_EMPTY = object()          # sentinel: slot never used
_MASK_32 = 0xFFFFFFFF
_FIB = 2654435761          # 2^32 / golden ratio


class HashCounter:
    def __init__(self, capacity=16):
        cap = 16
        while cap < capacity:
            cap *= 2
        self._keys = [_EMPTY] * cap
        self._counts = [0] * cap
        self._size = 0

    # ---- hashing ---------------------------------------------------------
    @staticmethod
    def _hash(key):
        if isinstance(key, int):
            return ((key & _MASK_32) * _FIB) & _MASK_32
        h = 2166136261                           # FNV offset basis
        for ch in str(key):
            h ^= ord(ch)
            h = (h * 16777619) & _MASK_32        # FNV prime
        return h

    def _slot(self, key, keys):
        """Index where `key` lives, or the empty slot where it should go."""
        mask = len(keys) - 1
        i = self._hash(key) & mask
        while keys[i] is not _EMPTY and keys[i] != key:
            i = (i + 1) & mask                   # linear probe
        return i

    def _grow(self):
        old_keys, old_counts = self._keys, self._counts
        new_cap = len(old_keys) * 2
        self._keys = [_EMPTY] * new_cap
        self._counts = [0] * new_cap
        for i in range(len(old_keys)):
            if old_keys[i] is not _EMPTY:
                j = self._slot(old_keys[i], self._keys)
                self._keys[j] = old_keys[i]
                self._counts[j] = old_counts[i]

    # ---- public API ------------------------------------------------------
    def increment(self, key, amount=1):
        i = self._slot(key, self._keys)
        if self._keys[i] is _EMPTY:
            if (self._size + 1) * 10 > len(self._keys) * 6:   # load factor 0.6
                self._grow()
                i = self._slot(key, self._keys)
            self._keys[i] = key
            self._size += 1
        self._counts[i] += amount

    def get(self, key, default=0):
        i = self._slot(key, self._keys)
        return default if self._keys[i] is _EMPTY else self._counts[i]

    def __len__(self):
        return self._size

    def items(self):
        """Yield (key, count) pairs in table order (not sorted)."""
        for i in range(len(self._keys)):
            if self._keys[i] is not _EMPTY:
                yield self._keys[i], self._counts[i]
