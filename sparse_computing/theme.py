"""The look shared by `sparse home` and the public site: the same paper, ink and yellow mark, the same type.

The site keeps its own stylesheet (site/assets/style.css); `sparse home` embeds these tokens. A test checks the palette
in both is the same, so the two cannot drift apart. No third-party request: the font names below fall back to system
fonts, and the local page loads none.

Principles taken from the research behind the redesign: one question per screen, a status readable at a glance, a number
always with its context, never colour alone as the signal (every status also has words), detail only on click.
"""

PALETTE = {"paper": "#f6f4ec", "ink": "#12233f", "mute": "#4f5f7a", "mark": "#ffd84a", "ok": "#2f8f4e", "warn": "#b7791f", "bad": "#b3342b"}
PALETTE_DARK = {"paper": "#0e1a30", "ink": "#f6f4ec", "mute": "#9fb0cc", "mark": "#ffd84a", "ok": "#b8f171", "warn": "#ffd84a", "bad": "#ff8a7a"}

TOKENS = (
    ":root{--paper:%(paper)s;--ink:%(ink)s;--mute:%(mute)s;--mark:%(mark)s;--ok:%(ok)s;--warn:%(warn)s;--bad:%(bad)s;"
    "--grid:#12233f14;--code-bg:#12233f;--code-ink:#f6f4ec;--code-dim:#9fb0cc;"
    '--serif:"Instrument Serif",Georgia,serif;--mono:"DM Mono",ui-monospace,Menlo,monospace;--sans:Inter,system-ui,sans-serif;color-scheme:light dark}\n'
    "@media (prefers-color-scheme:dark){:root{--paper:%(dpaper)s;--ink:%(dink)s;--mute:%(dmute)s;--ok:%(dok)s;--warn:%(dwarn)s;--bad:%(dbad)s;"
    "--grid:#f6f4ec14;--code-bg:#060d1a}}\n"
) % {**PALETTE, **{"d" + k: v for k, v in PALETTE_DARK.items()}}

BASE = """*{box-sizing:border-box}
body{margin:0;background:var(--paper);color:var(--ink);font:15px/1.6 var(--sans);-webkit-font-smoothing:antialiased;
background-image:linear-gradient(var(--grid) 1px,transparent 1px),linear-gradient(90deg,var(--grid) 1px,transparent 1px);background-size:24px 24px}
a{color:inherit}
a:focus-visible,button:focus-visible,input:focus-visible,summary:focus-visible{outline:3px solid var(--mark);outline-offset:2px;box-shadow:0 0 0 5px var(--ink)}
h1,h2,h3{font-family:var(--serif);font-weight:400;letter-spacing:-.01em;margin:0;line-height:1.05}
code,pre{font-family:var(--mono)}
.btn{display:inline-block;font:500 14px var(--sans);text-transform:none;text-decoration:none;padding:9px 20px;border-radius:999px;border:1px solid var(--bd,var(--ink));background:var(--mark);color:#12233f;cursor:pointer}
.btn:hover{background:var(--ink);color:var(--paper)}.btn:disabled{opacity:.5;cursor:default}
.btn.ghost{background:transparent;color:var(--ink)}.btn.ghost:hover{background:var(--ink);color:var(--paper)}
.chip{display:inline-flex;align-items:center;gap:7px;font:500 12px var(--mono);padding:3px 10px;border:1.5px solid currentColor;border-radius:99px;white-space:nowrap}
.chip::before{content:"";width:8px;height:8px;border-radius:50%;background:currentColor}
.chip.ok{color:var(--ok)}.chip.warn{color:var(--warn)}.chip.bad{color:var(--bad)}
.mute{color:var(--mute)}
"""


def css() -> str:
    """Everything a standalone page needs."""
    return TOKENS + BASE
