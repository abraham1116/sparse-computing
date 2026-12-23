"""The download page, English and French. It follows the pattern of good developer-tool download pages (one surface per card,
the visitor's system picked out, a copyable command, a table per system) but states plainly what exists today: the Python package
works now; the desktop app and the Claude Desktop extension are built but not published, so they have no download button."""
from scaffold import CFG, E, REPO, head, nav

PYPI = "https://pypi.org/project/sparse-computing/"

T = {
 "en": dict(
  title="Download — Sparse Computing", desc="Install Sparse Computing from the command line today. The desktop app and the Claude Desktop extension are built but not published yet.",
  eyebrow="Download · v{v}", h1="Install it in one line.", sub="It runs on your machine and nothing is sent anywhere unless you click. The command line works today. The desktop app and the Claude Desktop extension are built and tested by hand, and not published yet.",
  cards=[("Command line", "available", "Available now", "Python 3.10 or newer. One line, then your own PC page opens in the browser.", "install", "pip install sparse-computing\nsparse home --open"),
         ("Desktop app", "soon", "Not published yet", "A folder you unzip and double-click: no Python needed. Built once by hand on one Intel Mac (233 MB), unsigned, so macOS and Windows will warn you. The automatic build has never run.", "none", ""),
         ("Claude Desktop extension", "soon", "Not published yet", "A 2 kB bundle that adds Sparse's eight read-only tools to Claude Desktop. Validated and unpacked by hand; never tried inside Claude Desktop.", "none", "")],
  other_h="Other ways in", other=[("uvx --from sparse-computing sparse home --open", "Without installing anything (needs uv)"), ("pipx install sparse-computing", "In its own isolated environment")],
  build="Build it yourself from the recipe →", copy="Copy", pick="Your system", detected="Detected: {os}",
  table_h="What exists for each system", cols=("System", "Python package", "Desktop app"),
  rows=[("mac", "macOS · Apple silicon", "Tested on every change (macOS runner, Python 3.12)", "Not published. The recipe was never run on this chip"),
        ("macmi", "macOS · Intel", "Used every day by the authors (one 2017 MacBook Pro)", "Built once by hand. Not published"),
        ("win", "Windows · x64", "Never tested", "Not published. The recipe was never run on Windows"),
        ("lin", "Linux · x64", "Tested on every change (Ubuntu, Python 3.10 to 3.13)", "Not planned: use the Python package")],
  notes_h="Before you install", notes=["Nothing is signed or sent without your click. <code>sparse home</code> listens on this computer only, behind a random key.", "Apache-2.0. The source is on <a href=\"%s\" rel=\"noopener\">GitHub</a> and the package on <a href=\"%s\" rel=\"noopener\">PyPI</a>." % (REPO, PYPI), "What changed in each version: <a href=\"docs/changelog.html\">release notes</a>. What is not shown yet: <a href=\"docs/limits.html\">limitations</a>."],
 ),
 "fr": dict(
  title="Télécharger — Sparse Computing", desc="Installez Sparse Computing en ligne de commande dès aujourd'hui. L'application de bureau et l'extension Claude Desktop sont construites mais pas encore publiées.",
  eyebrow="Télécharger · v{v}", h1="Installez-le en une ligne.", sub="Il tourne sur votre machine et rien n'est envoyé nulle part sans votre clic. La ligne de commande fonctionne aujourd'hui. L'application de bureau et l'extension Claude Desktop sont construites et testées à la main, pas encore publiées.",
  cards=[("Ligne de commande", "available", "Disponible", "Python 3.10 ou plus récent. Une ligne, puis la page de votre PC s'ouvre dans le navigateur.", "install", "pip install sparse-computing\nsparse home --open"),
         ("Application de bureau", "soon", "Pas encore publiée", "Un dossier à décompresser puis à ouvrir d'un double-clic : sans Python. Construit une fois à la main sur un seul Mac Intel (233 Mo), non signé : macOS et Windows vous avertiront. La construction automatique n'a jamais tourné.", "none", ""),
         ("Extension Claude Desktop", "soon", "Pas encore publiée", "Un paquet de 2 ko qui ajoute les huit outils en lecture seule de Sparse à Claude Desktop. Validé et déballé à la main ; jamais essayé dans Claude Desktop.", "none", "")],
  other_h="Autres façons", other=[("uvx --from sparse-computing sparse home --open", "Sans rien installer (demande uv)"), ("pipx install sparse-computing", "Dans son propre environnement isolé")],
  build="Le construire vous-même avec la recette →", copy="Copier", pick="Votre système", detected="Détecté : {os}",
  table_h="Ce qui existe pour chaque système", cols=("Système", "Paquet Python", "Application de bureau"),
  rows=[("mac", "macOS · Apple silicon", "Testé à chaque changement (machine macOS, Python 3.12)", "Pas publiée. La recette n'a jamais tourné sur cette puce"),
        ("macmi", "macOS · Intel", "Utilisé chaque jour par les auteurs (un MacBook Pro 2017)", "Construite une fois à la main. Pas publiée"),
        ("win", "Windows · x64", "Jamais testé", "Pas publiée. La recette n'a jamais tourné sous Windows"),
        ("lin", "Linux · x64", "Testé à chaque changement (Ubuntu, Python 3.10 à 3.13)", "Pas prévue : utilisez le paquet Python")],
  notes_h="Avant d'installer", notes=["Rien n'est signé ni envoyé sans votre clic. <code>sparse home</code> écoute sur cet ordinateur seulement, derrière une clé aléatoire.", "Apache-2.0. Le code est sur <a href=\"%s\" rel=\"noopener\">GitHub</a> et le paquet sur <a href=\"%s\" rel=\"noopener\">PyPI</a>." % (REPO, PYPI), "Ce qui change à chaque version : <a href=\"docs/changelog.html\">notes de version</a>. Ce qui n'est pas encore montré : <a href=\"docs/limits.html\">limitations</a>."],
 ),
}


def render(lang: str, version: str) -> None:
    t = T[lang]
    pre = CFG["prefix"]
    alt = "fr/download.html" if lang == "en" else "../download.html"
    cards = ""
    for n, (h, state, badge, body, kind, cmd) in enumerate(t["cards"]):
        action = (f'<pre class="cmd" id="c{n}" tabindex="0"><button class="copy" data-copy="c{n}" type="button">{t["copy"]}</button>{E(cmd)}</pre>'
                  if kind == "install" else f'<a class="dl-build" href="{REPO}/tree/main/packaging/{"app" if n == 1 else "mcpb"}" rel="noopener">{t["build"]}</a>')
        cards += f'<div class="dl-card {state}"><span class="dl-badge {state}">{E(badge)}</span><h3>{E(h)}</h3><p>{E(body)}</p>{action}</div>'
    other = "".join(f'<div><pre class="cmd" id="o{n}" tabindex="0"><button class="copy" data-copy="o{n}" type="button">{t["copy"]}</button>{E(c)}</pre><span>{E(d)}</span></div>' for n, (c, d) in enumerate(t["other"]))
    rows = "".join(f'<tr data-os="{k}"><th scope="row">{E(a)}</th><td>{E(b)}</td><td>{E(c)}</td></tr>' for k, a, b, c in t["rows"])
    notes = "".join(f"<li>{x}</li>" for x in t["notes"])
    body = f'''{head(t["title"], t["desc"], "", alt)}<body>{nav("", "dl", alt)}<main>
<div class="dl-hero"><div class="wrap"><p class="eyebrow">{t["eyebrow"].format(v=version)}</p><h1>{t["h1"]}</h1><p class="sub">{t["sub"]}</p>
<p class="dl-os" id="dl-os" hidden></p></div></div>
<section class="dl-main"><div class="wrap"><div class="dl-cards">{cards}</div>
<h2>{t["other_h"]}</h2><div class="dl-other">{other}</div>
<h2>{t["table_h"]}</h2><table class="dl-table"><thead><tr><th>{t["cols"][0]}</th><th>{t["cols"][1]}</th><th>{t["cols"][2]}</th></tr></thead><tbody>{rows}</tbody></table>
<h2>{t["notes_h"]}</h2><ul class="dl-notes">{notes}</ul></div></section></main>
<footer><div class="wrap"><span>Sparse Computing · v{version} · Apache-2.0 · <a href="docs/limits.html">Limitations</a></span></div></footer>
<script id="dl-i18n" type="application/json">{{"detected": {__import__("json").dumps(t["detected"])}, "names": {{"mac": "macOS", "macmi": "macOS", "win": "Windows", "lin": "Linux"}}}}</script>
<script src="{pre}assets/app.js"></script></body></html>'''
    CFG["out"].mkdir(parents=True, exist_ok=True)
    (CFG["out"] / "download.html").write_text(body)
