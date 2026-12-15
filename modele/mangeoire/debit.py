"""Combien de barres ou de plaques il faut acheter pour y débiter des morceaux.

Un rangement simple, pas le meilleur possible : il peut demander une barre ou
une plaque de trop, jamais une de moins."""

from __future__ import annotations

TRAIT = 4  # mm perdus par trait de scie


def barres_necessaires(longueurs: list[float], barre: float) -> int:
    """Les plus longs d’abord, chacun dans la première barre où il tient."""
    restes: list[float] = []
    for longueur in sorted(longueurs, reverse=True):
        if longueur > barre:
            raise ValueError(f"un morceau de {longueur:.0f} mm ne tient pas dans une barre de {barre:.0f} mm")
        for i, reste in enumerate(restes):
            if longueur <= reste:
                restes[i] = reste - longueur - TRAIT
                break
        else:
            restes.append(barre - longueur - TRAIT)
    return len(restes)


def plaques_necessaires(morceaux: list[tuple[float, float]], plaque: tuple[float, float]) -> int:
    """Des morceaux à angles droits, tournés au besoin, par des coupes de bord à
    bord (celles d’une scie circulaire). Le meilleur de plusieurs ordres."""
    ordres = (lambda m: m[0] * m[1], max, min, sum)
    return min(_ranger(sorted(morceaux, key=ordre, reverse=True), plaque, couper)
               for ordre in ordres for couper in (_en_long, _en_large))


def _en_long(x: float, y: float, a: float, b: float) -> list[tuple[float, float]]:
    """Ce qui reste d’une chute x × y après un morceau a × b dans un coin."""
    return [(x, y - b - TRAIT), (x - a - TRAIT, b)]


def _en_large(x: float, y: float, a: float, b: float) -> list[tuple[float, float]]:
    return [(x - a - TRAIT, y), (a, y - b - TRAIT)]


def _ranger(morceaux, plaque, couper) -> int:
    libres: list[tuple[float, float]] = []
    plaques = 0
    for a, b in morceaux:
        place = _place(libres, a, b)
        if place is None:
            plaques += 1
            libres.append(plaque)
            place = _place(libres, a, b)
            if place is None:
                raise ValueError(f"un morceau de {a:.0f} × {b:.0f} mm ne tient pas dans une plaque de "
                                 f"{plaque[0]} × {plaque[1]} mm")
        i, a, b = place
        x, y = libres.pop(i)
        libres += [(l, h) for l, h in couper(x, y, a, b) if l > 0 and h > 0]
    return plaques


def _place(libres, a, b) -> tuple[int, float, float] | None:
    """La chute où le morceau laisse le moins de marge d’un côté, et dans quel sens."""
    essais = [(min(x - l, y - h), i, l, h) for i, (x, y) in enumerate(libres)
              for l, h in ((a, b), (b, a)) if l <= x and h <= y]
    return min(essais)[1:] if essais else None
