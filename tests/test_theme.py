"""`sparse home` and the public site share one look; these checks keep them from drifting apart."""
import re
from pathlib import Path

from sparse_computing import home, theme

CSS = (Path(__file__).resolve().parents[1] / "site" / "assets" / "style.css").read_text()


def _site_var(name):
    return re.search(rf"--{name}:(#[0-9a-fA-F]{{6}})", CSS).group(1).lower()


def test_home_uses_the_same_palette_as_the_site():
    for name in ("paper", "ink", "mute", "mark"):
        assert theme.PALETTE[name].lower() == _site_var(name), name
    assert "--paper:" + theme.PALETTE["paper"] in home.PAGE


def test_the_local_page_makes_no_request_to_another_site():
    page = home.PAGE
    assert "fonts.googleapis" not in page and "<link" not in page
    assert not re.search(r'(src|href)="https?://', page)             # no script, style or image from elsewhere


def test_status_is_never_colour_alone():
    page = home.PAGE
    assert "Looks fine" in page and "Getting warm" in page and "Too hot or overloaded" in page   # each state has words
