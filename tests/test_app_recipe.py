"""The downloadable app's recipe: the pieces that broke or could embarrass us if they drifted."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_spec_ships_source_files_because_numba_needs_them():
    spec = (ROOT / "packaging" / "app" / "sparse.spec").read_text()
    assert "include_py_files=True" in spec and "numba" in spec and "launcher.py" in spec


def test_launcher_opens_home_with_no_argument_and_is_the_sparse_command_otherwise():
    src = (ROOT / "packaging" / "app" / "launcher.py").read_text()
    assert '["home", "--open"]' in src and "freeze_support" in src


def test_workflow_only_makes_a_draft_after_smoke_tests_and_never_signs_or_uploads_elsewhere():
    wf = (ROOT / ".github" / "workflows" / "app.yml").read_text()
    assert "--draft" in wf and "needs: build" in wf and "Smoke test" in wf and "sparse_speed_test" in wf
    assert "contents: write" in wf                                   # only the release job
    for word in ("codesign", "notarytool", "signtool", "PYPI", "secrets."):
        assert word not in wf, word                                  # no signing identity, no token: the builds are unsigned and say so
    assert "unsigned" in wf.lower()
