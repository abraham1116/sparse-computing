"""Vectorised CPU back end: a kernel becomes C that computes 8 grid points per thread at once, on every core.

Same definition as the other back ends (float32, 32-bit wrapping ints, C division). Branches and loops whose condition
differs between the 8 points run under a mask. Compiled once with the system C compiler (clang or gcc) and cached.
The one definition added: an integer division by zero gives a number instead of stopping the process.
"""
from __future__ import annotations

import ast
import ctypes
import hashlib
import os
import platform
import shutil
import subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

LANES = 8
CACHE = Path.home() / ".cache" / "sparse" / "simd"

_PRELUDE = """#include <math.h>
#include <stddef.h>
#include <stdint.h>
#include <string.h>
typedef float vf __attribute__((vector_size(32)));
typedef int vi __attribute__((vector_size(32)));
typedef unsigned int vu __attribute__((vector_size(32)));
static inline vf sp_bf(float x) { return (vf){x, x, x, x, x, x, x, x}; }
static inline vi sp_bi(int x) { return (vi){x, x, x, x, x, x, x, x}; }
static inline vf sp_self(vi m, vf a, vf b) { return (vf)((m & (vi)a) | (~m & (vi)b)); }
static inline vi sp_seli(vi m, vi a, vi b) { return (m & a) | (~m & b); }
static inline int sp_any(vi m) { uint64_t w[4]; memcpy(w, &m, 32); return (w[0] | w[1] | w[2] | w[3]) != 0; }
static inline vi sp_div_ok(vi a, vi b) { b -= (b == sp_bi(0)); return sp_seli((a == sp_bi(INT32_MIN)) & (b == sp_bi(-1)), sp_bi(1), b); }
static inline vi sp_idiv(vi a, vi b) { return a / sp_div_ok(a, b); }
static inline vi sp_imod(vi a, vi b) { return a % sp_div_ok(a, b); }
/* libm, one lane at a time; a value shared by all 8 lanes (a loop weight, a constant) is computed once */
#define SP_MATH(name) static inline vf sp_##name(vf a) { vf r; if (!sp_any(a != sp_bf(a[0]))) return sp_bf(name(a[0])); \\
    for (int l = 0; l < 8; l++) r[l] = name(a[l]); return r; }
SP_MATH(sinf) SP_MATH(cosf) SP_MATH(expf) SP_MATH(logf) SP_MATH(sqrtf) SP_MATH(floorf)
"""
_CMP = {ast.Lt: "<", ast.LtE: "<=", ast.Gt: ">", ast.GtE: ">=", ast.Eq: "==", ast.NotEq: "!="}


class _Gen:
    def __init__(self, kernel):
        self.k = kernel
        self.env = {"i": "int", "j": "int", "n": "int", **dict(kernel.params), **kernel.types}
        self.tmp = 0

    def fresh(self, stem: str) -> str:
        self.tmp += 1
        return f"sp_{stem}{self.tmp}"

    def type_of(self, e) -> str:
        return self.k.type_of(e, self.env)

    def as_(self, e, want: str) -> str:
        code, have = self.expr(e), self.type_of(e)
        return code if have == want else f"__builtin_convertvector({code}, {'vf' if want == 'float' else 'vi'})"

    def zero(self, t: str) -> str:
        return "sp_bf(0.0f)" if t == "float" else "sp_bi(0)"

    def cond(self, e) -> str:
        """A lane mask (all ones where true)."""
        if isinstance(e, ast.Compare):
            a, b = e.left, e.comparators[0]
            t = "float" if "float" in (self.type_of(a), self.type_of(b)) else "int"
            return f"({self.as_(a, t)} {_CMP[type(e.ops[0])]} {self.as_(b, t)})"
        if isinstance(e, ast.BoolOp):
            return "(" + (" & " if isinstance(e.op, ast.And) else " | ").join(self.cond(v) for v in e.values) + ")"
        if isinstance(e, ast.UnaryOp) and isinstance(e.op, ast.Not):
            return f"(~{self.cond(e.operand)})"
        return f"({self.expr(e)} != {self.zero(self.type_of(e))})"

    def expr(self, e) -> str:
        if isinstance(e, ast.Constant):
            return f"sp_bf({float(e.value)!r}f)" if isinstance(e.value, float) else f"sp_bi({int(e.value)})"
        if isinstance(e, ast.Name):
            return f"v_{e.id}"
        if isinstance(e, (ast.Compare, ast.BoolOp)) or (isinstance(e, ast.UnaryOp) and isinstance(e.op, ast.Not)):
            return f"(-{self.cond(e)})"                            # true is 1, as in C
        if isinstance(e, ast.UnaryOp):
            return f"(-{self.expr(e.operand)})" if isinstance(e.op, ast.USub) else self.expr(e.operand)
        if isinstance(e, ast.BinOp):
            t = self.type_of(e)
            if isinstance(e.op, ast.Div):
                return f"({self.as_(e.left, 'float')} / {self.as_(e.right, 'float')})"
            if isinstance(e.op, (ast.FloorDiv, ast.Mod)):
                return f"sp_{'idiv' if isinstance(e.op, ast.FloorDiv) else 'imod'}({self.expr(e.left)}, {self.expr(e.right)})"
            op = {ast.Add: "+", ast.Sub: "-", ast.Mult: "*"}[type(e.op)]
            return f"({self.as_(e.left, t)} {op} {self.as_(e.right, t)})"
        name, args = e.func.id, e.args
        if name in ("int", "float"):
            return self.as_(args[0], name)
        if name == "abs":
            a = self.expr(args[0])
            return f"((vf)((vi){a} & sp_bi(0x7fffffff)))" if self.type_of(args[0]) == "float" else f"sp_seli({a} < sp_bi(0), -{a}, {a})"
        if name in ("min", "max"):
            t = self.type_of(e)
            a, b = self.as_(args[0], t), self.as_(args[1], t)
            sel = "sp_self" if t == "float" else "sp_seli"
            return f"{sel}({b} {'<' if name == 'min' else '>'} {a}, {b}, {a})"
        return f"sp_{name}f({self.as_(args[0], 'float')})"

    def assign(self, mask: str, name: str, value: str) -> str:
        return f"v_{name} = {'sp_self' if self.env[name] == 'float' else 'sp_seli'}({mask}, {value}, v_{name});"

    def stmts(self, body, mask: str) -> list[str]:
        out = []
        for s in body:
            if isinstance(s, ast.Assign):
                name = s.targets[0].id
                out.append(self.assign(mask, name, self.as_(s.value, self.env[name])))
            elif isinstance(s, ast.AugAssign):
                name = s.target.id
                op = {ast.Add: "+", ast.Sub: "-", ast.Mult: "*"}[type(s.op)]
                out.append(self.assign(mask, name, f"v_{name} {op} {self.as_(s.value, self.env[name])}"))
            elif isinstance(s, ast.While):
                live = self.fresh("m")
                out += [f"{{ vi {live} = {mask};", f"for (;;) {{ {live} &= {self.cond(s.test)}; if (!sp_any({live})) break;",
                        *self.stmts(s.body, live), "} }"]
            elif isinstance(s, ast.If):
                c, t = self.fresh("c"), self.fresh("m")
                out += [f"{{ vi {c} = {self.cond(s.test)}; vi {t} = {mask} & {c};", f"if (sp_any({t})) {{",
                        *self.stmts(s.body, t), "}"]
                if s.orelse:
                    f = self.fresh("m")
                    out += [f"vi {f} = {mask} & ~{c};", f"if (sp_any({f})) {{", *self.stmts(s.orelse, f), "}"]
                out.append("}")
            elif isinstance(s, ast.For):
                lim, cnt, live = self.fresh("lim"), self.fresh("cnt"), self.fresh("m")
                out += [f"{{ vi {lim} = {self.expr(s.iter.args[0])}, {cnt} = sp_bi(0), {live} = {mask};",
                        f"for (;;) {{ {live} &= ({cnt} < {lim}); if (!sp_any({live})) break;",
                        self.assign(live, s.target.id, cnt), *self.stmts(s.body, live), f"{cnt} += sp_bi(1); }} }}"]
        return out


def to_c(kernel) -> str:
    g = _Gen(kernel)
    sig = "".join(f", {'float' if t == 'float' else 'int'} a_{p}" for p, t in kernel.params)
    decl = [f"const vi v_i = sp_bi(row), v_j = sp_bi(col) + (vi){{0, 1, 2, 3, 4, 5, 6, 7}}, v_n = sp_bi(n);"]
    decl += [f"const {'vf' if t == 'float' else 'vi'} v_{p} = {'sp_bf' if t == 'float' else 'sp_bi'}(a_{p});" for p, t in kernel.params]
    decl += [f"{'vf' if t == 'float' else 'vi'} v_{v} = {g.zero(t)};" for v, t in kernel.types.items()]
    body = g.stmts(kernel.body, "sp_in")
    ret = g.expr(kernel.ret)
    ret = f"__builtin_convertvector({ret}, vu)" if g.type_of(kernel.ret) == "float" else f"(vu)({ret})"
    return "\n".join([
        _PRELUDE, f"void sp_kernel(uint32_t *out, int n, int row0, int row1{sig}) {{",
        "for (int row = row0; row < row1; row++) for (int col = 0; col < n; col += 8) {", *decl,
        "const vi sp_in = v_j < v_n;",                              # points beyond the grid never execute
        *body, f"const vu sp_r = {ret};",
        "memcpy(out + (size_t)row * n + col, &sp_r, 4u * (n - col < 8 ? n - col : 8));", "} }", ""])


def compiler() -> str | None:
    return shutil.which("clang") or shutil.which("gcc")


def build(kernel):
    """The compiled function for this kernel (ctypes; it releases the GIL while it runs)."""
    if getattr(kernel, "_simd", None) is not None:
        return kernel._simd
    from .dsl import KernelError
    cc = compiler()
    if not cc:
        raise KernelError("the vectorised back end needs a C compiler (clang or gcc)")
    src = to_c(kernel)
    flags = ["-O3", "-shared", "-fPIC", "-fwrapv", "-ffp-contract=off"]
    if platform.machine().lower() in ("x86_64", "amd64"):
        flags.append("-march=native")
    key = hashlib.sha256((src + " ".join([cc, *flags, platform.machine(), platform.processor()])).encode()).hexdigest()[:24]
    lib = CACHE / f"{kernel.name}-{key}.so"
    if not lib.exists():
        CACHE.mkdir(parents=True, exist_ok=True)
        c = CACHE / f"{kernel.name}-{key}.c"
        c.write_text(src)
        tmp = lib.with_suffix(f".{os.getpid()}.tmp")
        r = subprocess.run([cc, *flags, str(c), "-o", str(tmp), "-lm"], capture_output=True, text=True, timeout=600)
        if r.returncode != 0:
            raise KernelError(f"{Path(cc).name} failed: {r.stderr[-400:]}")
        os.replace(tmp, lib)
    fn = ctypes.CDLL(str(lib)).sp_kernel
    fn.restype = None
    fn.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_int, ctypes.c_int] + [
        ctypes.c_float if t == "float" else ctypes.c_int for _, t in kernel.params]
    kernel._simd = fn
    return fn


def args_of(kernel, params: dict) -> list:
    return [float(params[p]) if t == "float" else int(params[p]) for p, t in kernel.params]


def run(kernel, n: int, params: dict, threads: int | None = None):
    """(n, n) uint32 output, all cores."""
    import numpy as np
    fn, args = build(kernel), args_of(kernel, params)
    out = np.zeros((n, n), dtype=np.uint32)
    if n <= 64:                                              # too small to be worth a thread pool
        if n > 0:
            fn(out.ctypes.data, n, 0, n, *args)
        return out
    chunk = max(1, n // 256)
    with ThreadPoolExecutor(threads or os.cpu_count() or 1) as pool:
        list(pool.map(lambda r: fn(out.ctypes.data, n, r, min(n, r + chunk), *args), range(0, n, chunk)))
    return out
