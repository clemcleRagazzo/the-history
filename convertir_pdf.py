"""Convertit les notes en PDF, tous rangés à la racine du dossier 'pdf'.

python convertir_pdf.py            menu
python convertir_pdf.py --tout     toutes les notes
python convertir_pdf.py Charlemagne   la ou les notes dont le nom contient ce texte
"""
import html
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

try:
    from markdown_it import MarkdownIt
except ImportError:
    sys.exit("Module manquant. Lance : python -m pip install markdown-it-py")

RACINE = Path(__file__).resolve().parent
SORTIE = RACINE / "pdfs"
IGNORES = {".git", ".obsidian", ".trash", "pdf"}
IMAGES = {".png", ".jpg", ".jpeg", ".gif", ".webp", ".svg"}
STYLE = """
@page { size: A4; margin: 18mm; }
body { font-family: Georgia, serif; font-size: 11pt; line-height: 1.5; color: #222; }
h1, h2, h3, h4 { font-family: Segoe UI, Arial, sans-serif; break-after: avoid; }
h1 { border-bottom: 2px solid #444; padding-bottom: 4px; }
img { max-width: 100%; max-height: 220mm; break-inside: avoid; }
table { border-collapse: collapse; width: 100%; }
th, td { border: 1px solid #999; padding: 4px 8px; text-align: left; }
blockquote { border-left: 3px solid #999; margin-left: 0; padding-left: 12px; color: #444; }
"""


def lister_notes():
    return [f for f in sorted(RACINE.rglob("*.md"))
            if not IGNORES.intersection(f.relative_to(RACINE).parts[:-1])
            and f.name != "README.md"]


FICHIERS_IMAGES = {f.name.lower(): f for f in RACINE.rglob("*") if f.suffix.lower() in IMAGES}


def balise_image(source, legende, largeur):
    taille = f' width="{largeur}"' if largeur else ""
    return f'<img src="{html.escape(source)}" alt="{html.escape(legende)}"{taille}>'


def image_locale(m):
    nom, _, largeur = m[1].replace("\\|", "|").partition("|")
    fichier = FICHIERS_IMAGES.get(Path(nom).name.lower())
    if not fichier:
        return f"*(image introuvable : {nom})*"
    return balise_image(fichier.as_uri(), fichier.stem, largeur if largeur.isdigit() else "")


def lien_interne(m):
    cible, _, alias = m[1].replace("\\|", "|").partition("|")
    return alias or cible.lstrip("# ").replace("#", " > ")


def en_html(note):
    texte = note.read_text(encoding="utf-8-sig")
    texte = re.sub(r"\A---\s*\n.*?\n---\s*\n", "", texte, flags=re.S)
    texte = re.sub(r"!\[\[([^\]]+)\]\]", image_locale, texte)
    texte = re.sub(r"!\[([^\]]*?)\|(\d+)\]\(([^)\s]+)\)",
                   lambda m: balise_image(m[3], m[1], m[2]), texte)
    texte = re.sub(r"\[\[([^\]]+)\]\]", lien_interne, texte)
    md = MarkdownIt("commonmark", {"breaks": True, "html": True}).enable(["table", "strikethrough"])
    return (f'<!doctype html><html lang="fr"><head><meta charset="utf-8">'
            f"<title>{html.escape(note.stem)}</title><style>{STYLE}</style></head>"
            f"<body>{md.render(texte)}</body></html>")


def trouver_navigateur():
    for nom in ("msedge", "chrome", "chromium", "chromium-browser", "google-chrome"):
        if shutil.which(nom):
            return shutil.which(nom)
    for chemin in (r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
                   r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
                   r"C:\Program Files\Google\Chrome\Application\chrome.exe",
                   "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"):
        if Path(chemin).exists():
            return chemin
    sys.exit("Ni Edge ni Chrome trouvé.")


def convertir(selection):
    navigateur = trouver_navigateur()
    SORTIE.mkdir(exist_ok=True)
    # Les noms sont calculés sur toutes les notes, pour rester stables d'un lancement à l'autre
    noms, pris = {}, set()
    for note in lister_notes():
        nom, i = note.stem, 2
        while nom.lower() in pris:
            nom, i = f"{note.stem} ({i})", i + 1
        pris.add(nom.lower())
        noms[note] = nom

    echecs = []
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        page = Path(tmp) / "note.html"
        for n, note in enumerate(selection, 1):
            pdf = SORTIE / (noms[note] + ".pdf")
            print(f"[{n}/{len(selection)}] {note.stem}")
            try:
                page.write_text(en_html(note), encoding="utf-8")
                pdf.unlink(missing_ok=True)
                subprocess.run(
                    [navigateur, "--headless", "--disable-gpu", "--no-sandbox",
                     f"--user-data-dir={Path(tmp) / 'profil'}", "--no-pdf-header-footer",
                     "--virtual-time-budget=15000", f"--print-to-pdf={pdf}", page.as_uri()],
                    capture_output=True, timeout=90)
                if not pdf.exists():
                    raise RuntimeError("le navigateur n'a pas créé le PDF")
            except Exception as e:
                echecs.append(f"{note.stem} : {e}")
    print(f"\n{len(selection) - len(echecs)} PDF créés dans {SORTIE}")
    for e in echecs:
        print("Échec -", e)


def chercher(texte):
    return [f for f in lister_notes()
            if texte.lower().removesuffix(".md") in f.stem.lower()]


def choisir():
    while True:
        trouves = chercher(input("Nom (ou partie du nom) de la note : ").strip())
        if not trouves:
            print("Aucune note trouvée.")
            continue
        for i, f in enumerate(trouves, 1):
            print(f"{i:3}. {f.stem}")
        choix = input("Numéro (Entrée pour chercher à nouveau) : ").strip()
        if choix.isdigit() and 1 <= int(choix) <= len(trouves):
            return [trouves[int(choix) - 1]]


def main():
    args = sys.argv[1:]
    if args == ["--tout"]:
        selection = lister_notes()
    elif args:
        selection = chercher(" ".join(args))
    else:
        print("1. Convertir toutes les notes\n2. Choisir une note")
        choix = input("Ton choix : ").strip()
        if choix not in ("1", "2"):
            sys.exit("Choix non reconnu.")
        selection = lister_notes() if choix == "1" else choisir()
    if not selection:
        sys.exit("Aucune note trouvée.")
    convertir(selection)


if __name__ == "__main__":
    main()
