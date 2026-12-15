"""Lecture minimale des PDF que produit mangeoire.pdf, pour les tests : pages,
format, textes affichés. Ce n’est pas un lecteur PDF général."""

from __future__ import annotations

import re


def verifier_structure(octets: bytes) -> None:
    """En-tête, table xref dont chaque décalage pointe sur son objet, trailer."""
    assert octets.startswith(b"%PDF-1.4\n")
    assert octets.rstrip().endswith(b"%%EOF")
    debut_xref = int(re.search(rb"startxref\n(\d+)\n%%EOF", octets).group(1))
    assert octets[debut_xref:debut_xref + 4] == b"xref"
    entete = re.match(rb"xref\n0 (\d+)\n", octets[debut_xref:])
    nombre = int(entete.group(1))
    lignes = octets[debut_xref + entete.end():].split(b"\n")[:nombre]
    assert lignes[0].startswith(b"0000000000 65535 f")
    for numero, ligne in enumerate(lignes[1:], start=1):
        decalage = int(ligne[:10])
        assert octets[decalage:].startswith(f"{numero} 0 obj".encode())


def formats(octets: bytes) -> list[tuple[float, float]]:
    """La MediaBox de chaque page, en points."""
    return [
        (float(l), float(h))
        for l, h in re.findall(rb"/MediaBox \[0 0 ([\d.]+) ([\d.]+)\]", octets)
    ]


def _chaine(brute: bytes) -> str:
    sortie = bytearray()
    i = 0
    while i < len(brute):
        c = brute[i]
        if c == 0x5C:  # \
            i += 1
            sortie.append(brute[i])
        else:
            sortie.append(c)
        i += 1
    return sortie.decode("cp1252")


def textes(octets: bytes) -> list[str]:
    """Les chaînes affichées (opérateur Tj), dans l’ordre du fichier."""
    return [_chaine(m) for m in re.findall(rb"\(((?:[^()\\]|\\.)*)\) Tj", octets)]


def lire_planche(octets: bytes) -> tuple[list, list]:
    """L’encre de chaque texte (texte, boîte) et chaque segment tracé, en points."""
    from mangeoire.pdf import largeur_texte

    boites, segments = [], []
    n = rb"(-?[\d.]+)"
    for m in re.finditer(rb"BT /(F\d) " + n + rb" Tf " + (n + rb" ") * 6 + rb"Tm \(((?:[^()\\]|\\.)*)\) Tj", octets):
        taille, cos, sin, _, _, x, y = (float(v) for v in m.groups()[1:8])
        texte = _chaine(m.group(9))
        # La ligne de base au creux des chiffres ; les jambages descendent plus bas.
        bas = 0.2 * taille if re.search(r"[gjpqyç,;Q]", texte) else 0.0
        large, haut = largeur_texte(texte, taille, m.group(1) == b"F2"), 0.72 * taille
        coins = [(x + a * cos - b * sin, y + a * sin + b * cos) for a in (0, large) for b in (-bas, haut)]
        boites.append((texte, (min(c[0] for c in coins), min(c[1] for c in coins),
                               max(c[0] for c in coins), max(c[1] for c in coins))))
    for m in re.finditer(rb" d ((?:-?[\d.]+ -?[\d.]+ [ml] )+)([sS])\n", octets):
        points = [(float(a), float(b)) for a, b in re.findall(n + rb" " + n + rb" [ml]", m.group(1))]
        segments += zip(points, points[1:] + points[:1] * (m.group(2) == b"s"))
    return boites, segments
