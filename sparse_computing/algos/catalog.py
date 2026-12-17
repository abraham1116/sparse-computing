"""The first algorithms. Every one is integer or byte based, so a variant must match the reference bit for bit.

Each reference is plain Python written for clarity. Each variant is checked against it by `bench` and by the tests.
Limits worth knowing: collatz uses int64 (starts below about 10^9); primes/sieve and sort allocate arrays of size n.
"""
from __future__ import annotations

import hashlib
import math
import zlib

import numpy as np
from numba import njit, prange

from .core import Algorithm, Variant, register

U64 = np.uint64


def _iroot(x: int, k: int) -> int:
    """floor(x ** (1/k)) in integers."""
    lo, hi = 0, 1 << (x.bit_length() // k + 1)
    while lo < hi:
        mid = (lo + hi + 1) // 2
        lo, hi = (mid, hi) if mid ** k <= x else (lo, mid - 1)
    return lo


# ---- prefix sum ---------------------------------------------------------------------------------------------------
def _prefix_ref(x):
    out, s = [], 0
    for v in x.tolist():
        s += v
        out.append(s)
    return np.array(out, np.int64)


@njit(cache=True)
def _prefix_nb(x):
    out = np.empty_like(x)
    s = 0
    for i in range(x.shape[0]):
        s += x[i]
        out[i] = s
    return out


register(Algorithm("prefix_sum", "running total of int64 values", lambda n, r: (r.integers(-1000, 1000, n),), _prefix_ref,
                   [Variant("numpy", lambda x: np.cumsum(x, dtype=np.int64), "library"), Variant("numba", _prefix_nb)],
                   default_n=200_000, baseline="numpy"))


# ---- popcount -----------------------------------------------------------------------------------------------------
_POP8 = np.array([bin(i).count("1") for i in range(256)], np.uint8)


def _popcount_ref(x):
    return np.array([bin(v).count("1") for v in x.tolist()], np.int64)


def _popcount_np(x):
    return _POP8[x.view(np.uint8)].reshape(x.size, 8).sum(1, dtype=np.int64)


@njit(cache=True)
def _popcount_nb(x):
    out = np.empty(x.shape[0], np.int64)
    for i in range(x.shape[0]):
        v = x[i]
        v = v - ((v >> U64(1)) & U64(0x5555555555555555))
        v = (v & U64(0x3333333333333333)) + ((v >> U64(2)) & U64(0x3333333333333333))
        v = (v + (v >> U64(4))) & U64(0x0F0F0F0F0F0F0F0F)
        out[i] = np.int64((v * U64(0x0101010101010101)) >> U64(56))
    return out


register(Algorithm("popcount", "number of 1 bits in each uint64", lambda n, r: (r.integers(0, 2 ** 63, n, dtype=np.uint64) * U64(2) + r.integers(0, 2, n, dtype=np.uint64),),
                   _popcount_ref, [Variant("numpy", _popcount_np, "library"), Variant("numba", _popcount_nb)], default_n=200_000, baseline="numpy"))


# ---- crc32 --------------------------------------------------------------------------------------------------------
def _crc_ref(data: bytes) -> int:
    c = 0xFFFFFFFF
    for b in data:
        c ^= b
        for _ in range(8):
            c = (c >> 1) ^ (0xEDB88320 & -(c & 1))
    return c ^ 0xFFFFFFFF


def _crc_table():
    t = []
    for i in range(256):
        c = i
        for _ in range(8):
            c = (c >> 1) ^ (0xEDB88320 & -(c & 1))
        t.append(c)
    return np.array(t, np.uint64)


_CRC_T = _crc_table()


@njit(cache=True)
def _crc_nb(buf, table):
    c = U64(0xFFFFFFFF)
    for i in range(buf.shape[0]):
        c = table[(c ^ U64(buf[i])) & U64(0xFF)] ^ (c >> U64(8))
    return c ^ U64(0xFFFFFFFF)


register(Algorithm("crc32", "CRC-32 of a byte string", lambda n, r: (r.integers(0, 256, n, dtype=np.uint8).tobytes(),), _crc_ref,
                   [Variant("zlib", lambda d: zlib.crc32(d) & 0xFFFFFFFF, "library"),
                    Variant("numba", lambda d: int(_crc_nb(np.frombuffer(d, np.uint8), _CRC_T)))], default_n=100_000, baseline="zlib"))


# ---- sha256 -------------------------------------------------------------------------------------------------------
_PRIMES = [p for p in range(2, 312) if all(p % q for q in range(2, int(p ** 0.5) + 1))][:64]
_K = [_iroot(p << 96, 3) & 0xFFFFFFFF for p in _PRIMES]
_H0 = [math.isqrt(p << 64) & 0xFFFFFFFF for p in _PRIMES[:8]]


def _sha_ref(data: bytes) -> str:
    def rotr(x, n):
        return ((x >> n) | (x << (32 - n))) & 0xFFFFFFFF
    msg = data + b"\x80" + b"\x00" * ((55 - len(data)) % 64) + (8 * len(data)).to_bytes(8, "big")
    h = list(_H0)
    for off in range(0, len(msg), 64):
        w = [int.from_bytes(msg[off + 4 * i: off + 4 * i + 4], "big") for i in range(16)]
        for i in range(16, 64):
            s0 = rotr(w[i - 15], 7) ^ rotr(w[i - 15], 18) ^ (w[i - 15] >> 3)
            s1 = rotr(w[i - 2], 17) ^ rotr(w[i - 2], 19) ^ (w[i - 2] >> 10)
            w.append((w[i - 16] + s0 + w[i - 7] + s1) & 0xFFFFFFFF)
        a, b, c, d, e, f, g, hh = h
        for i in range(64):
            t1 = (hh + (rotr(e, 6) ^ rotr(e, 11) ^ rotr(e, 25)) + ((e & f) ^ (~e & g)) + _K[i] + w[i]) & 0xFFFFFFFF
            t2 = ((rotr(a, 2) ^ rotr(a, 13) ^ rotr(a, 22)) + ((a & b) ^ (a & c) ^ (b & c))) & 0xFFFFFFFF
            hh, g, f, e, d, c, b, a = g, f, e, (d + t1) & 0xFFFFFFFF, c, b, a, (t1 + t2) & 0xFFFFFFFF
        h = [(x + y) & 0xFFFFFFFF for x, y in zip(h, (a, b, c, d, e, f, g, hh))]
    return "".join(f"{x:08x}" for x in h)


register(Algorithm("sha256", "SHA-256 hex digest of a byte string", lambda n, r: (r.integers(0, 256, n, dtype=np.uint8).tobytes(),), _sha_ref,
                   [Variant("hashlib", lambda d: hashlib.sha256(d).hexdigest(), "library")], default_n=60_000, baseline="hashlib"))


# ---- levenshtein distance, many pairs -----------------------------------------------------------------------------
def _lev_make(n, r):
    return r.integers(0, 4, (n, 40), dtype=np.uint8), r.integers(0, 4, (n, 40), dtype=np.uint8)


def _lev_ref(a, b):
    out = []
    for x, y in zip(a.tolist(), b.tolist()):
        prev = list(range(len(y) + 1))
        for i, cx in enumerate(x, 1):
            cur = [i]
            for j, cy in enumerate(y, 1):
                cur.append(min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (cx != cy)))
            prev = cur
        out.append(prev[-1])
    return np.array(out, np.int64)


@njit(cache=True, parallel=True)
def _lev_nb(a, b):
    n, m = a.shape[0], a.shape[1]
    out = np.empty(n, np.int64)
    for p in prange(n):
        prev = np.arange(m + 1)
        cur = np.empty(m + 1, np.int64)
        for i in range(1, m + 1):
            cur[0] = i
            for j in range(1, m + 1):
                cost = 0 if a[p, i - 1] == b[p, j - 1] else 1
                cur[j] = min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + cost)
            prev, cur = cur, prev
        out[p] = prev[m]
    return out


register(Algorithm("levenshtein", "edit distance of n pairs of 40-letter strings", _lev_make, _lev_ref, [Variant("numba", _lev_nb, parallel=True)], default_n=300))


# ---- prime sieve --------------------------------------------------------------------------------------------------
def _primes_ref(n):
    sieve = [True] * (n + 1)
    out = []
    for i in range(2, n + 1):
        if sieve[i]:
            out.append(i)
            for j in range(i * i, n + 1, i):
                sieve[j] = False
    return np.array(out, np.int64)


def _primes_np(n):
    s = np.ones(n + 1, bool)
    s[:2] = False
    for i in range(2, math.isqrt(n) + 1):
        if s[i]:
            s[i * i::i] = False
    return np.flatnonzero(s).astype(np.int64)


@njit(cache=True)
def _primes_nb(n):
    s = np.ones(n + 1, np.bool_)
    s[0] = False
    if n >= 1:
        s[1] = False
    i = 2
    while i * i <= n:
        if s[i]:
            for j in range(i * i, n + 1, i):
                s[j] = False
        i += 1
    return np.flatnonzero(s).astype(np.int64)


register(Algorithm("primes", "all primes up to n", lambda n, r: (n,), _primes_ref,
                   [Variant("numpy", _primes_np, "library"), Variant("numba", _primes_nb)], default_n=300_000, baseline="numpy"))


# ---- integer matrix product ---------------------------------------------------------------------------------------
def _mm_ref(a, b):
    al, bl = a.tolist(), b.tolist()
    n = len(al)
    out = [[sum(al[i][k] * bl[k][j] for k in range(n)) for j in range(n)] for i in range(n)]
    return np.array(out, np.int64).reshape(n, n)


@njit(cache=True, parallel=True)
def _mm_nb(a, b):
    n = a.shape[0]
    out = np.zeros((n, n), np.int64)
    for i in prange(n):
        for k in range(n):
            x = a[i, k]
            for j in range(n):
                out[i, j] += x * b[k, j]
    return out


register(Algorithm("matmul_int", "n x n int64 matrix product", lambda n, r: (r.integers(-100, 101, (n, n)), r.integers(-100, 101, (n, n))), _mm_ref,
                   [Variant("numpy", lambda a, b: a @ b, "library"), Variant("numba", _mm_nb, parallel=True)], default_n=60, min_n=1, baseline="numpy"))


# ---- byte histogram -----------------------------------------------------------------------------------------------
def _hist_ref(x):
    c = [0] * 256
    for v in x.tolist():
        c[v] += 1
    return np.array(c, np.int64)


@njit(cache=True)
def _hist_nb(x):
    c = np.zeros(256, np.int64)
    for i in range(x.shape[0]):
        c[x[i]] += 1
    return c


register(Algorithm("histogram", "count of each byte value", lambda n, r: (r.integers(0, 256, n, dtype=np.uint8),), _hist_ref,
                   [Variant("numpy", lambda x: np.bincount(x, minlength=256).astype(np.int64), "library"), Variant("numba", _hist_nb)],
                   default_n=300_000, baseline="numpy"))


# ---- run-length encoding ------------------------------------------------------------------------------------------
def _rle_make(n, r):
    return (np.repeat(r.integers(0, 4, n, dtype=np.uint8), r.integers(1, 6, n)),)


def _rle_ref(x):
    out, prev, run = [], None, 0
    for v in x.tolist():
        if v == prev:
            run += 1
        else:
            if prev is not None:
                out.append((prev, run))
            prev, run = v, 1
    if prev is not None:
        out.append((prev, run))
    return np.array(out, np.int64).reshape(len(out), 2)


def _rle_np(x):
    if x.size == 0:
        return np.zeros((0, 2), np.int64)
    starts = np.concatenate(([0], np.flatnonzero(x[1:] != x[:-1]) + 1))
    return np.stack([x[starts].astype(np.int64), np.diff(np.concatenate((starts, [x.size]))).astype(np.int64)], axis=1)


@njit(cache=True)
def _rle_nb(x):
    k = 0
    for i in range(x.shape[0]):
        if i == 0 or x[i] != x[i - 1]:
            k += 1
    out = np.empty((k, 2), np.int64)
    j = -1
    for i in range(x.shape[0]):
        if i == 0 or x[i] != x[i - 1]:
            j += 1
            out[j, 0] = x[i]
            out[j, 1] = 0
        out[j, 1] += 1
    return out


register(Algorithm("rle", "run-length encoding: (value, run length) pairs; n counts runs", _rle_make, _rle_ref,
                   [Variant("numpy", _rle_np, "library"), Variant("numba", _rle_nb)], default_n=50_000, baseline="numpy"))


# ---- collatz ------------------------------------------------------------------------------------------------------
def _collatz_ref(n):
    out = []
    for s in range(1, n + 1):
        steps = 0
        while s != 1:
            s = s // 2 if s % 2 == 0 else 3 * s + 1
            steps += 1
        out.append(steps)
    return np.array(out, np.int64)


@njit(cache=True, parallel=True)
def _collatz_nb(n):
    out = np.empty(n, np.int64)
    for i in prange(n):
        s, steps = i + 1, 0
        while s != 1:
            s = s // 2 if s % 2 == 0 else 3 * s + 1
            steps += 1
        out[i] = steps
    return out


register(Algorithm("collatz", "steps to reach 1 for every start from 1 to n (int64: n below about 10^9)", lambda n, r: (n,), _collatz_ref,
                   [Variant("numba", _collatz_nb, parallel=True)], default_n=20_000))


# ---- gcd ----------------------------------------------------------------------------------------------------------
def _gcd_ref(a, b):
    out = []
    for x, y in zip(a.tolist(), b.tolist()):
        while y:
            x, y = y, x % y
        out.append(x)
    return np.array(out, np.int64)


@njit(cache=True, parallel=True)
def _gcd_nb(a, b):
    out = np.empty(a.shape[0], np.int64)
    for i in prange(a.shape[0]):
        x, y = a[i], b[i]
        while y != 0:
            x, y = y, x % y
        out[i] = x
    return out


register(Algorithm("gcd", "greatest common divisor of pairs of positive int64", lambda n, r: (r.integers(1, 10 ** 12, n), r.integers(1, 10 ** 12, n)), _gcd_ref,
                   [Variant("numpy", lambda a, b: np.gcd(a, b).astype(np.int64), "library"), Variant("numba", _gcd_nb, parallel=True)], default_n=100_000, baseline="numpy"))


# ---- 0/1 knapsack -------------------------------------------------------------------------------------------------
def _knap_make(n, r):
    return r.integers(1, 61, n), r.integers(1, 101, n), 3000


def _knap_ref(w, v, cap):
    dp = [0] * (cap + 1)
    for wi, vi in zip(w.tolist(), v.tolist()):
        for c in range(cap, wi - 1, -1):
            if dp[c - wi] + vi > dp[c]:
                dp[c] = dp[c - wi] + vi
    return np.array(dp, np.int64)


def _knap_np(w, v, cap):
    dp = np.zeros(cap + 1, np.int64)
    for wi, vi in zip(w.tolist(), v.tolist()):
        if wi <= cap:
            dp[wi:] = np.maximum(dp[wi:], dp[:cap + 1 - wi] + vi)
    return dp


@njit(cache=True)
def _knap_nb(w, v, cap):
    dp = np.zeros(cap + 1, np.int64)
    for i in range(w.shape[0]):
        for c in range(cap, w[i] - 1, -1):
            if dp[c - w[i]] + v[i] > dp[c]:
                dp[c] = dp[c - w[i]] + v[i]
    return dp


register(Algorithm("knapsack", "0/1 knapsack table, capacity 3000, n items", _knap_make, _knap_ref,
                   [Variant("numpy", _knap_np, "library"), Variant("numba", _knap_nb)], default_n=120, baseline="numpy"))


# ---- Floyd-Warshall -----------------------------------------------------------------------------------------------
_INF = 10 ** 9


def _fw_make(n, r):
    d = np.where(r.random((n, n)) < 0.2, r.integers(1, 101, (n, n)), _INF).astype(np.int64)
    np.fill_diagonal(d, 0)
    return (d,)


def _fw_ref(d):
    g = d.tolist()
    n = len(g)
    for k in range(n):
        gk = g[k]
        for i in range(n):
            gi = g[i]
            dik = gi[k]
            for j in range(n):
                if dik + gk[j] < gi[j]:
                    gi[j] = dik + gk[j]
    return np.array(g, np.int64).reshape(n, n)


def _fw_np(d):
    d = d.copy()
    for k in range(d.shape[0]):
        np.minimum(d, d[:, k, None] + d[None, k, :], out=d)
    return d


@njit(cache=True, parallel=True)
def _fw_nb(d0):
    d = d0.copy()
    n = d.shape[0]
    for k in range(n):
        for i in prange(n):
            dik = d[i, k]
            for j in range(n):
                if dik + d[k, j] < d[i, j]:
                    d[i, j] = dik + d[k, j]
    return d


register(Algorithm("floyd_warshall", "all-pairs shortest paths on an n-node graph (integer weights)", _fw_make, _fw_ref,
                   [Variant("numpy", _fw_np, "library"), Variant("numba", _fw_nb, parallel=True)], default_n=50, min_n=1, baseline="numpy"))


# ---- game of life -------------------------------------------------------------------------------------------------
def _life_make(n, r):
    return r.integers(0, 2, (n, n), dtype=np.uint8), 20


def _life_ref(g, steps):
    n = len(g)
    cur = g.tolist()
    for _ in range(steps):
        nxt = [[0] * n for _ in range(n)]
        for i in range(n):
            for j in range(n):
                s = sum(cur[(i + di) % n][(j + dj) % n] for di in (-1, 0, 1) for dj in (-1, 0, 1)) - cur[i][j]
                nxt[i][j] = 1 if s == 3 or (s == 2 and cur[i][j]) else 0
        cur = nxt
    return np.array(cur, np.uint8).reshape(n, n)


def _life_np(g, steps):
    g = g.astype(np.uint8)
    for _ in range(steps):
        s = sum(np.roll(np.roll(g, di, 0), dj, 1) for di in (-1, 0, 1) for dj in (-1, 0, 1)) - g
        g = ((s == 3) | ((s == 2) & (g == 1))).astype(np.uint8)
    return g


@njit(cache=True, parallel=True)
def _life_nb(g0, steps):
    n = g0.shape[0]
    cur, nxt = g0.copy(), np.zeros_like(g0)
    for _ in range(steps):
        for i in prange(n):
            for j in range(n):
                s = 0
                for di in range(-1, 2):
                    for dj in range(-1, 2):
                        s += cur[(i + di) % n, (j + dj) % n]
                s -= cur[i, j]
                nxt[i, j] = 1 if (s == 3 or (s == 2 and cur[i, j] == 1)) else 0
        cur, nxt = nxt, cur
    return cur


register(Algorithm("life", "Conway's game of life, 20 steps on an n x n torus", _life_make, _life_ref,
                   [Variant("numpy", _life_np, "library"), Variant("numba", _life_nb, parallel=True)], default_n=48, min_n=1, baseline="numpy"))


# ---- sort ---------------------------------------------------------------------------------------------------------
def _msort(a):
    if len(a) <= 1:
        return a
    m = len(a) // 2
    left, right = _msort(a[:m]), _msort(a[m:])
    out, i, j = [], 0, 0
    while i < len(left) and j < len(right):
        if left[i] <= right[j]:
            out.append(left[i]); i += 1
        else:
            out.append(right[j]); j += 1
    return out + left[i:] + right[j:]


register(Algorithm("sort", "sort int64 values", lambda n, r: (r.integers(-10 ** 9, 10 ** 9, n),), lambda x: np.array(_msort(x.tolist()), np.int64),
                   [Variant("numpy", lambda x: np.sort(x, kind="stable"), "library")], default_n=20_000, baseline="numpy"))
