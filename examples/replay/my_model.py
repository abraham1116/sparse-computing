"""A tiny all-integer scoring model, so that replay is exactly reproducible.

It is a stand-in: weights are made up, there is no trained model and no real data.
`replay(fingerprint, input) -> output digest` is the function `sparse replay verify` calls.
"""
from sparse_computing import replay as _r

WEIGHTS = [3, -2, 5, 1]
FINGERPRINT = _r.digest({"weights": WEIGHTS, "bias": -10})


def score(features):
    return sum(w * x for w, x in zip(WEIGHTS, features)) - 10


def replay(fingerprint, features):
    if fingerprint != FINGERPRINT:
        raise ValueError("this is not the model that made the record")
    return _r.digest(score(features))
