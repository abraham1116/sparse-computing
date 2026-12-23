"""The download page, English and French. It follows the pattern of good developer-tool download pages (one surface per card,
the visitor's system picked out, a copyable command, a table per system) but states plainly what exists today: the Python package
works now; the desktop app and the Claude Desktop extension are built but not published, so they have no download button."""
import json
from pathlib import Path

from scaffold import CFG, E, REPO, head, nav

ASSETS = json.loads((Path(__file__).parent / "releases.json").read_text())["assets"]   # installers that really are published; empty until a release exists

PYPI = "https://pypi.org/project/sparse-computing/"

T = {
 "en": dict(
  title="Download — Sparse Computing", desc="Install Sparse Computing from the command line today. The desktop app and the Claude Desktop extension are built but not published yet.",
  eyebrow="Download · v{v}", h1="Install it in one line.", sub="It runs on your machine and nothing is sent anywhere unless you click. The command line works today. The desktop app and the Claude Desktop extension are built and tested by hand, and not published yet.",
  cards=[("Command line", "available", "Available now", "Python 3.10 or newer. One line, then your own PC page opens in the browser.", "install", "pip install sparse-computing\nsparse home --open"),
         ("Desktop app", "soon", "Not published yet", "An installer you download and open: no Python needed. The Intel Mac one was built and run by hand on one Intel Mac. The Apple silicon and Windows ones were built by GitHub and their programs passed an automatic smoke test there, but nobody has run those installers by hand. Unsigned, so both systems will warn you.", "none", ""),
         ("Claude Desktop extension", "soon", "Not published yet", "A 2 kB bundle that adds Sparse's eight read-only tools to Claude Desktop. Validated and unpacked by hand; never tried inside Claude Desktop.", "none", "")],
  other_h="Other ways in", other=[("curl -fsSL https://sparse-computing.vercel.app/install-macos.sh | sh", "macOS without the warning: downloads the installer, checks its SHA-256, copies the app to Applications. No password. Read the script first at /install-macos.sh"), ("uvx --from sparse-computing sparse home --open", "Without installing anything (needs uv)"), ("pipx install sparse-computing", "In its own isolated environment")],
  build="Build it yourself from the recipe →", soon="not published yet", dl_for="Download for {os}", dl_names={"mac-arm64": "macOS (Apple silicon)", "mac-x64": "macOS (Intel)", "win-x64": "Windows"}, size="{mb} MB", sha="SHA-256",
  flow_h="What happens when you click", flow=[("Click", "The file starts downloading."), ("Open the file", "Double-click it in your Downloads."), ("The installer starts", "Follow the steps, then open the app.")],
  flow_note="An illustration of the three steps. Until an installer is published, no file is offered.", warn_h="If your system warns you",
  warn=["<b>macOS</b>: the app is not signed with an Apple Developer ID, so a file downloaded in the browser is blocked with \"cannot verify the developer\". Easiest way round: the one-line macOS installer above (a file fetched by curl is not marked as downloaded, and its SHA-256 is checked). Or, after the block, open System Settings, Privacy &amp; Security, and choose Open Anyway. The real fix is Apple signing, which the project has not bought yet.", "<b>Windows</b>: SmartScreen warns about unsigned programs. Choose More info, then Run anyway.", "Check the file you downloaded against its SHA-256 on this page before you open it."], copy="Copy", pick="Your system", detected="Detected: {os}",
  table_h="What exists for each system", cols=("System", "Python package", "Desktop app"),
  rows=[("mac", "macOS · Apple silicon", "Tested on every change (macOS runner, Python 3.12)", "Published, not signed. Built and smoke-tested by GitHub, never run by hand"),
        ("macmi", "macOS · Intel", "Used every day by the authors (one 2017 MacBook Pro)", "Published, not signed. Built and run by hand on one Intel Mac"),
        ("win", "Windows · x64", "Never run by hand. The app built in CI starts and passes a smoke test", "Published, not signed. The installer has not been run by hand"),
        ("lin", "Linux · x64", "Tested on every change (Ubuntu, Python 3.10 to 3.13)", "Not planned: use the Python package")],
  notes_h="Before you install", notes=["Nothing is signed or sent without your click. <code>sparse home</code> listens on this computer only, behind a random key.", "Apache-2.0. The source is on <a href=\"%s\" rel=\"noopener\">GitHub</a> and the package on <a href=\"%s\" rel=\"noopener\">PyPI</a>." % (REPO, PYPI), "What changed in each version: <a href=\"docs/changelog.html\">release notes</a>. What is not shown yet: <a href=\"docs/limits.html\">limitations</a>."],
 ),
 "fr": dict(
  title="Télécharger — Sparse Computing", desc="Installez Sparse Computing en ligne de commande dès aujourd'hui. L'application de bureau et l'extension Claude Desktop sont construites mais pas encore publiées.",
  eyebrow="Télécharger · v{v}", h1="Installez-le en une ligne.", sub="Il tourne sur votre machine et rien n'est envoyé nulle part sans votre clic. La ligne de commande fonctionne aujourd'hui. L'application de bureau et l'extension Claude Desktop sont construites et testées à la main, pas encore publiées.",
  cards=[("Ligne de commande", "available", "Disponible", "Python 3.10 ou plus récent. Une ligne, puis la page de votre PC s'ouvre dans le navigateur.", "install", "pip install sparse-computing\nsparse home --open"),
         ("Application de bureau", "soon", "Pas encore publiée", "Un installeur à télécharger puis à ouvrir : sans Python. Celui du Mac Intel a été construit et lancé à la main sur un seul Mac Intel. Ceux d'Apple silicon et de Windows ont été construits par GitHub et leurs programmes ont passé un test de fumée automatique, mais personne n'a lancé ces installeurs à la main. Non signés : les deux systèmes vous avertiront.", "none", ""),
         ("Extension Claude Desktop", "soon", "Pas encore publiée", "Un paquet de 2 ko qui ajoute les huit outils en lecture seule de Sparse à Claude Desktop. Validé et déballé à la main ; jamais essayé dans Claude Desktop.", "none", "")],
  other_h="Autres façons", other=[("curl -fsSL https://sparse-computing.vercel.app/install-macos.sh | sh", "macOS sans l'avertissement : télécharge l'installeur, vérifie son SHA-256, copie l'app dans Applications. Aucun mot de passe. Lisez d'abord le script sur /install-macos.sh"), ("uvx --from sparse-computing sparse home --open", "Sans rien installer (demande uv)"), ("pipx install sparse-computing", "Dans son propre environnement isolé")],
  build="Le construire vous-même avec la recette →", soon="pas encore publié", dl_for="Télécharger pour {os}", dl_names={"mac-arm64": "macOS (Apple silicon)", "mac-x64": "macOS (Intel)", "win-x64": "Windows"}, size="{mb} Mo", sha="SHA-256",
  flow_h="Ce qui se passe quand vous cliquez", flow=[("Cliquer", "Le fichier se télécharge."), ("Ouvrir le fichier", "Double-clic dans vos Téléchargements."), ("L'installeur démarre", "Suivez les étapes, puis ouvrez l'application.")],
  flow_note="Une illustration des trois étapes. Tant qu'aucun installeur n'est publié, aucun fichier n'est proposé.", warn_h="Si votre système vous avertit",
  warn=["<b>macOS</b> : l'app n'est pas signée avec un identifiant développeur Apple : un fichier téléchargé dans le navigateur est bloqué (« développeur non vérifié »). Le plus simple : l'installeur macOS en une ligne ci-dessus (un fichier récupéré par curl n'est pas marqué comme téléchargé, et son SHA-256 est vérifié). Ou, après le blocage, ouvrez Réglages Système, Confidentialité et sécurité, puis « Ouvrir quand même ». La vraie solution est la signature Apple, que le projet n'a pas encore achetée.", "<b>Windows</b> : SmartScreen avertit pour les programmes non signés. Choisissez Informations complémentaires, puis Exécuter quand même.", "Comparez le fichier téléchargé avec son SHA-256 indiqué sur cette page avant de l'ouvrir."], copy="Copier", pick="Votre système", detected="Détecté : {os}",
  table_h="Ce qui existe pour chaque système", cols=("Système", "Paquet Python", "Application de bureau"),
  rows=[("mac", "macOS · Apple silicon", "Testé à chaque changement (machine macOS, Python 3.12)", "Publiée, non signée. Construite et testée par GitHub, jamais lancée à la main"),
        ("macmi", "macOS · Intel", "Utilisé chaque jour par les auteurs (un MacBook Pro 2017)", "Publiée, non signée. Construite et lancée à la main sur un Mac Intel"),
        ("win", "Windows · x64", "Jamais lancé à la main. L'app construite en CI démarre et passe un test de fumée", "Publiée, non signée. L'installeur n'a pas été lancé à la main"),
        ("lin", "Linux · x64", "Testé à chaque changement (Ubuntu, Python 3.10 à 3.13)", "Pas prévue : utilisez le paquet Python")],
  notes_h="Avant d'installer", notes=["Rien n'est signé ni envoyé sans votre clic. <code>sparse home</code> écoute sur cet ordinateur seulement, derrière une clé aléatoire.", "Apache-2.0. Le code est sur <a href=\"%s\" rel=\"noopener\">GitHub</a> et le paquet sur <a href=\"%s\" rel=\"noopener\">PyPI</a>." % (REPO, PYPI), "Ce qui change à chaque version : <a href=\"docs/changelog.html\">notes de version</a>. Ce qui n'est pas encore montré : <a href=\"docs/limits.html\">limitations</a>."],
 ),
}


FLOW_VIS = [
    '<div class="v1"><span class="vbtn">Download ↓</span><i class="cursor"></i></div>',
    '<div class="v2"><div class="vrow"><span>SparseComputing.dmg</span><em><u></u></em></div><div class="vrow dim"><span>notes.txt</span></div><i class="cursor"></i></div>',
    '<div class="v3"><div class="vwin"><b>Install Sparse Computing</b><em><u></u></em><span class="vok">Installed ✓</span></div></div>',
]


def render(lang: str, version: str) -> None:
    t = T[lang]
    pre = CFG["prefix"]
    alt = "fr/download.html" if lang == "en" else "../download.html"
    cards = ""
    for n, (h, state, badge, body, kind, cmd) in enumerate(t["cards"]):
        if n == 1:                                       # the desktop app: one button per system, real when published, plainly "soon" when not
            by_key = {a["os"] + "-" + a["arch"]: a for a in ASSETS}
            btns, any_live = "", False
            for key in ("mac-arm64", "mac-x64", "win-x64"):
                label = t["dl_for"].format(os=t["dl_names"][key])
                a = by_key.get(key)
                if a:
                    any_live = True
                    btns += (f'<a class="btn dlbtn" data-key="{key}" href="{E(a["url"])}" download>{E(label)} ↓</a>'
                             f'<span class="dlmeta">{E(a["file"])} · {E(t["size"].format(mb=a["size_mb"]))} · {t["sha"]} {E(a["sha256"][:16])}…</span>')
                else:
                    btns += f'<span class="btn dlbtn off" data-key="{key}" aria-disabled="true">{E(label)}<small>{E(t["soon"])}</small></span>'
            state, badge = ("available", "Available now" if lang == "en" else "Disponible") if any_live else ("soon", t["cards"][1][2])
            cards += (f'<div class="dl-card {state}"><span class="dl-badge {state}">{E(badge)}</span><h3>{E(h)}</h3><p>{E(body)}</p><div class="dl-btns">{btns}</div>'
                      f'<a class="dl-build" href="{REPO}/tree/main/packaging/app" rel="noopener">{t["build"]}</a></div>')
            continue
        action = (f'<pre class="cmd" id="c{n}" tabindex="0"><button class="copy" data-copy="c{n}" type="button">{t["copy"]}</button>{E(cmd)}</pre>'
                  if kind == "install" else f'<a class="dl-build" href="{REPO}/tree/main/packaging/{"app" if n == 1 else "mcpb"}" rel="noopener">{t["build"]}</a>')
        cards += f'<div class="dl-card {state}"><span class="dl-badge {state}">{E(badge)}</span><h3>{E(h)}</h3><p>{E(body)}</p>{action}</div>'
    other = "".join(f'<div><pre class="cmd" id="o{n}" tabindex="0"><button class="copy" data-copy="o{n}" type="button">{t["copy"]}</button>{E(c)}</pre><span>{E(d)}</span></div>' for n, (c, d) in enumerate(t["other"]))
    rows = "".join(f'<tr data-os="{k}"><th scope="row">{E(a)}</th><td>{E(b)}</td><td>{E(c)}</td></tr>' for k, a, b, c in t["rows"])
    flow = '<div class="flow" id="flow">' + "".join(f'<div class="step s{n}"><div class="vis">{vis}</div><b>{n}. {E(h)}</b><span>{E(b)}</span></div>' for n, ((h, b), vis) in enumerate(zip(t["flow"], FLOW_VIS), 1)) + "</div>"
    warn = "".join(f"<li>{x}</li>" for x in t["warn"])
    notes = "".join(f"<li>{x}</li>" for x in t["notes"])
    body = f'''{head(t["title"], t["desc"], "", alt)}<body>{nav("", "dl", alt)}<main>
<div class="dl-hero"><div class="wrap"><p class="eyebrow">{t["eyebrow"].format(v=version)}</p><h1>{t["h1"]}</h1><p class="sub">{t["sub"]}</p>
<p class="dl-os" id="dl-os" hidden></p></div></div>
<section class="dl-main"><div class="wrap"><div class="dl-cards">{cards}</div>
<h2>{t["flow_h"]}</h2>{flow}<p class="lab-note">{t["flow_note"]}</p>
<h2>{t["other_h"]}</h2><div class="dl-other">{other}</div>
<h2>{t["table_h"]}</h2><table class="dl-table"><thead><tr><th>{t["cols"][0]}</th><th>{t["cols"][1]}</th><th>{t["cols"][2]}</th></tr></thead><tbody>{rows}</tbody></table>
<h2>{t["warn_h"]}</h2><ul class="dl-notes">{warn}</ul>
<h2>{t["notes_h"]}</h2><ul class="dl-notes">{notes}</ul></div></section></main>
<footer><div class="wrap"><span>Sparse Computing · v{version} · Apache-2.0 · <a href="docs/limits.html">Limitations</a></span></div></footer>
<script id="dl-i18n" type="application/json">{{"detected": {__import__("json").dumps(t["detected"])}, "names": {{"mac": "macOS", "macmi": "macOS", "win": "Windows", "lin": "Linux"}}}}</script>
<script src="{pre}assets/app.js"></script></body></html>'''
    CFG["out"].mkdir(parents=True, exist_ok=True)
    (CFG["out"] / "download.html").write_text(body)
