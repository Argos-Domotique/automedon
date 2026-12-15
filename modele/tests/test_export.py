"""La vue 3D publiée sur le site."""

import struct
from dataclasses import replace

import pytest

from lecture_glb import lire
from mangeoire.cotes import cotes
from mangeoire.export import glb
from mangeoire.modele import construire
from parametres import MANGEOIRE, Lesque


@pytest.fixture(scope="module")
def modele():
    return construire(MANGEOIRE)


@pytest.fixture(scope="module")
def document(modele):
    return lire(glb(modele))[0]


def test_un_noeud_par_groupe_et_par_piece(modele, document):
    scene = document["scenes"][document["scene"]]
    racines = [document["nodes"][i] for i in scene["nodes"]]
    assert [n["name"] for n in racines] == [
        "Châssis", "Parois", "Bacs", "Centre fixe", "Cases", "Toit", "Roues", "Timon", "Places des trappes",
        "Places de l’énergie", "Lesques"]
    for racine in racines:
        enfants = [document["nodes"][i]["name"] for i in racine["children"]]
        assert enfants == [p.nom for p in modele.groupe(racine["name"])]


def test_chaque_piece_porte_ses_donnees(document):
    cloison = next(n for n in document["nodes"] if n["name"] == "Cloison face 1 1")
    assert cloison["extras"] == {"designation": "Cloison", "section": "Contreplaqué 12 mm, 500 × 370",
                                 "materiau": "Contreplaqué extérieur", "longueur_mm": 500}


def test_en_metres_y_vers_le_haut(document):
    hauts = [document["accessors"][document["meshes"][n["mesh"]]["primitives"][0]["attributes"]["POSITION"]]
             ["max"][1] + n["translation"][1] for n in document["nodes"] if "mesh" in n]
    assert max(hauts) == pytest.approx(1.80, abs=1e-4)


def test_la_scene_publie_les_cotes(document):
    assert document["scenes"][0]["extras"] == cotes(MANGEOIRE)


def _valeurs(document, binaire, accesseur):
    acces = document["accessors"][accesseur]
    n = {"SCALAR": 1, "VEC3": 3, "VEC4": 4}[acces["type"]]
    return list(struct.iter_unpack(f"<{n}f", binaire[document["bufferViews"][acces["bufferView"]]["byteOffset"]:]
                                   [:4 * n * acces["count"]]))


def test_chaque_volet_a_son_animation_de_ferme_a_ouvert(modele):
    document, binaire = lire(glb(modele))
    assert [a["name"] for a in document["animations"]] == [f"Ouvrir le volet face {f}" for f in (1, 2, 3, 4)]
    pieces = {p.nom: p for p in modele.pieces}
    for face, animation in enumerate(document["animations"], 1):
        bougent = {document["nodes"][c["target"]["node"]]["name"] for c in animation["channels"]}
        assert bougent == {p.nom for p in modele.pieces if p.face == face} and len(bougent) == 6
        pistes = {}
        for canal in animation["channels"]:
            piste = animation["samplers"][canal["sampler"]]
            temps = [t for t, in _valeurs(document, binaire, piste["input"])]
            assert (temps[0], temps[-1]) == (0, 1) and temps == sorted(temps)
            noeud = document["nodes"][canal["target"]["node"]]
            pistes[noeud["name"], canal["target"]["path"]] = _valeurs(document, binaire, piste["output"])
            if canal["target"]["path"] == "translation":  # l’animation part d’où la pièce est posée
                assert pistes[noeud["name"], "translation"][0] == pytest.approx(noeud["translation"], abs=1e-6)
        for nom in bougent:
            (tx, ty, tz), (x, y, z, w) = pistes[nom, "translation"][-1], pistes[nom, "rotation"][-1]
            assert pistes[nom, "rotation"][0] == pytest.approx((0, 0, 0, 1))
            # La pièce tournée par l’animation est celle du modèle, toit ouvert.
            acces = next(n for n in document["nodes"] if n["name"] == nom)["mesh"]
            points = _valeurs(document, binaire, document["meshes"][acces]["primitives"][0]["attributes"]["POSITION"])
            tournes = []
            for a, b, c in points:
                i, j, k = y * c - z * b + w * a, z * a - x * c + w * b, x * b - y * a + w * c
                tournes.append((a + 2 * (y * k - z * j) + tx, b + 2 * (z * i - x * k) + ty, c + 2 * (x * j - y * i) + tz))
            boite = pieces[nom].forme_a(1).optimalBoundingBox()
            assert [min(t[i] for t in tournes) * 1000 for i in range(3)] == pytest.approx(
                (boite.XMin, boite.ZMin, -boite.YMax), abs=0.4), nom
            assert [max(t[i] for t in tournes) * 1000 for i in range(3)] == pytest.approx(
                (boite.XMax, boite.ZMax, -boite.YMin), abs=0.4), nom


def test_les_places_reservees_sont_translucides_et_elles_seules(document):
    """Elles montrent un vide à garder, pas une pièce."""
    translucides = {m["name"] for m in document["materials"] if m.get("alphaMode") == "BLEND"}
    assert translucides == {"Place réservée"}
    assert all(m["pbrMetallicRoughness"]["baseColorFactor"][3] < 1
               for m in document["materials"] if m["name"] in translucides)


def test_les_faces_des_pieces_regardent_dehors(modele):
    """Une pièce aux triangles retournés serait invisible dans la vue 3D."""
    document, binaire = lire(glb(modele))
    for maillage in document["meshes"]:
        acces = document["accessors"][maillage["primitives"][0]["attributes"]["POSITION"]]
        debut = document["bufferViews"][acces["bufferView"]]["byteOffset"]
        s = list(struct.iter_unpack("<3f", binaire[debut:debut + 12 * acces["count"]]))
        volume = sum(a[0] * (b[1] * c[2] - b[2] * c[1]) + a[1] * (b[2] * c[0] - b[0] * c[2])
                     + a[2] * (b[0] * c[1] - b[1] * c[0]) for a, b, c in zip(s[::3], s[1::3], s[2::3]))
        assert volume > 0, maillage["name"]


def test_un_materiau_sans_rendu_est_refuse(modele):
    piece = replace(modele.pieces[0], materiau="Bois flotté")
    with pytest.raises(KeyError, match="MATERIAUX"):
        glb(replace(modele, pieces=[piece, *modele.pieces[1:]]))


@pytest.mark.parametrize("changements, lesques", [
    ({"cases_par_face": 5}, 20), ({"lesque": Lesque(epaisseur=120)}, 24)])
def test_changer_un_seul_parametre_change_la_vue_3d(modele, changements, lesques):
    octets = glb(construire(replace(MANGEOIRE, **changements)))
    assert octets != glb(modele)
    noeuds = lire(octets)[0]["nodes"]
    assert sum(n.get("extras", {}).get("designation") == "Lesque" for n in noeuds) == lesques
