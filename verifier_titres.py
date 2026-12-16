"""Corrige chaque note pour qu'elle commence par '# Nom du fichier' (après l'en-tête YAML).

Le nom du fichier fait foi.
"""
import re
from difflib import SequenceMatcher
from pathlib import Path

RACINE = Path(__file__).resolve().parent
IGNORES = {".git", ".obsidian", ".trash", "pdf"}


def notes():
    for f in sorted(RACINE.rglob("*.md")):
        rel = f.relative_to(RACINE)
        if not IGNORES.intersection(rel.parts[:-1]) and rel.name != "README.md":
            yield f


def corriger(texte, nom):
    """Renvoie le texte corrigé (inchangé si le titre est déjà bon)."""
    fin = "\r\n" if "\r\n" in texte else "\n"
    lignes = texte.split(fin)
    debut = 0
    if lignes and lignes[0].strip() == "---":
        for i in range(1, len(lignes)):
            if lignes[i].strip() == "---":
                debut = i + 1
                break
    entete, corps = lignes[:debut], lignes[debut:]
    titre = "# " + nom

    premiere = next((l.strip() for l in corps if l.strip()), "")
    if premiere == titre:
        return texte

    # Repérage des titres, hors blocs de code
    titres, code = [], False
    for i, ligne in enumerate(corps):
        if ligne.lstrip().startswith("```"):
            code = not code
        elif not code and re.match(r"#{1,6}\s", ligne):
            titres.append(i)

    # Le bon titre existe mais plus bas : on le retire pour le remonter
    place = next((i for i in titres if corps[i].strip() == titre), None)
    # Ancien titre proche du nom (note renommée, faute corrigée) : on le remplace
    if place is None:
        place = next((i for i in titres if corps[i].startswith("# ")
                      and corps[i].strip() == premiere
                      and SequenceMatcher(None, premiere[2:].lower(), nom.lower()).ratio() >= 0.7),
                     None)
    if place is not None:
        del corps[place]
        titres = [i - (i > place) for i in titres if i != place]

    # S'il reste des titres de niveau 1, on décale tous les titres d'un cran
    if any(corps[i].startswith("# ") for i in titres):
        for i in titres:
            if not corps[i].startswith("######"):
                corps[i] = "#" + corps[i]

    while corps and not corps[0].strip():
        corps.pop(0)
    return fin.join(entete + [titre, ""] + corps)


total, corrigees, illisibles = 0, 0, []
for f in notes():
    total += 1
    octets = f.read_bytes()
    bom = octets.startswith(b"\xef\xbb\xbf")
    try:
        texte = octets.decode("utf-8-sig")
    except UnicodeDecodeError:
        illisibles.append(f)
        continue
    nouveau = corriger(texte, f.stem)
    if nouveau != texte:
        f.write_bytes(nouveau.encode("utf-8-sig" if bom else "utf-8"))
        corrigees += 1
        print("Corrigé :", f.relative_to(RACINE))

for f in illisibles:
    print("Non lisible en UTF-8, à vérifier à la main :", f.relative_to(RACINE))
print(f"\n{total} notes vérifiées, {corrigees} corrigées.")
