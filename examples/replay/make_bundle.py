"""Make a signed replay bundle from four made-up decisions, then check it. Run from this folder:

    python make_bundle.py            # writes bundle.json and prints the public key
    sparse replay verify bundle.json --replay my_model.py:replay --pubkey <that key>
"""
import json
import sys
import tempfile
from pathlib import Path

from sparse_computing import attest, replay
from my_model import FINGERPRINT, replay as run

inputs = [[1, 2, 3, 4], [0, 0, 0, 0], [9, 1, 0, 2], [4, 4, 4, 4]]
report = replay.make_report(model_id="toy-integer-score", model_fingerprint=FINGERPRINT, inputs=inputs,
                            output_digests=[run(FINGERPRINT, x) for x in inputs])
keyfile = Path(tempfile.mkdtemp()) / "demo.key"          # a throw-away key, not your real one
pub = attest.init_key(keyfile)
signed = attest.sign(report, attest.load_key(keyfile))
out = Path(sys.argv[1] if len(sys.argv) > 1 else "bundle.json")
out.write_text(json.dumps(signed, indent=1))
print(out, "public key:", pub)
