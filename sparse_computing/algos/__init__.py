"""Algorithms with a reference, faster variants, and an identity test (see core.py)."""
from . import catalog  # noqa: F401  (registers the built-in algorithms)
from .core import REGISTRY, Algorithm, Variant, bench, choose, differences, pick, register, run, verified

__all__ = ["REGISTRY", "Algorithm", "Variant", "bench", "choose", "differences", "pick", "register", "run", "verified"]
