"""Junta lo transcrito de todas las pistas en una partitura de piano.

Cada nota es [s, d, m, v]: inicio y duración en semicorcheas, altura MIDI y voz
(0 melodía, 1 acompañamiento de la mano derecha, 2 mano izquierda).
"""
import numpy as np
from notas import TIPOS


def linea_principal(acomp, n):
    """La voz más aguda que destaca, para cuando nadie canta."""
    todas = sorted((x for l in acomp for x in l if 55 <= x[2] <= 91), key=lambda x: x[0])
    if not todas:
        return []
    ref = np.percentile([x[3] for x in todas], 60)
    por = {}
    for s, d, m, f in todas:
        if f >= 0.62 * ref and (s not in por or m > por[s][1]):
            por[s] = [d, m, f]
    res = []
    for s in sorted(por):
        d, m, _ = por[s]
        if res and res[-1][0] + res[-1][1] > s:
            if m < res[-1][2] - 4:  # es acompañamiento por debajo de la nota que sigue sonando
                continue
            res[-1][1] = s - res[-1][0]
        res.append([s, d, m])
    return res


def huecos(mel, n, minimo):
    """Tramos sin melodía de al menos `minimo` casillas."""
    res, a = [], 0
    for s, d, *_ in mel:
        if s - a >= minimo:
            res.append((a, s))
        a = max(a, s + d)
    if n - a >= minimo:
        res.append((a, n))
    return res


def centrar(l, bajo=67, alto=77):
    """Sube o baja por octavas para que la melodía quede cómoda en la mano derecha."""
    if not l:
        return l
    med = np.median(np.repeat([x[2] for x in l], [max(1, x[1]) for x in l]))
    k = 0
    while med + k < bajo:
        k += 12
    while med + k > alto:
        k -= 12
    return [[s, d, m + k] for s, d, m in l]


def rellenar(voz, principal, n, compas):
    """Melodía completa: la voz y, donde calla un compás o más, el instrumento que lleva la línea."""
    voz = centrar(voz)
    res = [list(x) for x in voz]
    for a, b in huecos(voz, n, compas * 4):
        tramo = [[s, min(d, b - s), m] for s, d, m in principal if a <= s < b - 1]
        if len(tramo) >= 3:
            res += centrar(tramo)
    res.sort()
    for x, y in zip(res, res[1:]):
        x[1] = min(x[1], y[0] - x[0])
    return [x for x in res if x[1] > 0]


def _disposicion(t, k, previa):
    """Acorde entre el La2 y el Mi4, con el menor movimiento posible de la mano."""
    clases = [(t + x) % 12 for x in TIPOS[k]]
    if len(clases) > 3:
        clases = [clases[0], clases[1], clases[3]]  # sin la quinta
    op = []
    for i in range(len(clases)):
        base = clases[i:] + clases[:i]
        for o in (36, 48, 60):
            n = [base[0] + o]
            for c in base[1:]:
                x = n[-1] + 1
                while x % 12 != c:
                    x += 1
                n.append(x)
            if n[0] >= 45 and n[-1] <= 64:
                op.append(n)
    if not op:
        return [48 + clases[0]]
    centro = 53 if previa is None else np.mean(previa)
    return min(op, key=lambda n: abs(np.mean(n) - centro) + 0.15 * abs(np.mean(n) - 53))


def facil(mel, acordes, compas, fase):
    """Melodía y un acorde en bloque cada vez que cambia la armonía."""
    res = [[s, d, m, 0] for s, d, m in mel]
    C, previa = compas * 4, None
    for s, d, t, k in acordes:
        previa = _disposicion(t, k, previa)
        a = s
        while a < s + d:  # se repite al empezar cada compás
            b = min(s + d, a + C - (a - fase * 4) % C)
            res += [[a, b - a, m, 2] for m in previa]
            a = b
    return sorted(res)


def completa(mel, acomp, bajo, acordes, n):
    """Reducción para piano de lo que suena en todas las pistas."""
    alto = np.full(n + 1, 0)
    for s, d, m in mel:
        alto[s:s + d] = m
    por = {}
    for l in acomp:
        for s, d, m, f in l:
            if s < n:
                v = por.setdefault(s, {})
                if m not in v or f > v[m][1]:
                    v[m] = (max(d, v[m][0]) if m in v else d, f)
    graves = {s: (d, m + 12 if m < 36 else m - 12 if m > 52 else m) for s, d, m, _ in bajo if s < n}
    izq, der = [], []
    acorde = np.full(n + 1, -1)
    for i, (s, d, *_) in enumerate(acordes):
        acorde[s:s + d] = i
    suena = 0  # última nota del bajo, para no abrir la mano más de una décima
    for s in sorted(set(por) | set(graves)):
        v = por.get(s, {})
        arriba = alto[s]
        mi = []
        if s in graves:
            suena = graves[s][1]
            mi.append((suena, graves[s][0], 9.0))
        base = suena or 45
        ms = {}
        for m, (d, f) in v.items():
            x = m
            while x < 48 and x < base:  # el acompañamiento no baja del bajo
                x += 12
            tope = arriba if arriba else 84
            while x >= tope and x > 60:
                x -= 12
            if x not in ms or f > ms[x][1]:
                ms[x] = (d, f)
        for m, (d, f) in sorted(ms.items(), key=lambda q: -q[1][1]):
            if m < 60:
                if m != suena and m - base <= 16 and len(mi) < 3 and all(abs(m - y[0]) > 1 for y in mi) and max([m, *[y[0] for y in mi]]) - min([m, *[y[0] for y in mi]]) <= 16:
                    mi.append((m, d, f))
            elif len([y for y in der if y[0] == s]) < 3 and m != arriba and (not arriba or arriba - m <= 12):
                otros = [y[2] for y in der if y[0] == s]
                if all(abs(m - y) > 1 for y in otros) and (not otros or max(otros + [m]) - min(otros + [m]) <= 12):
                    der.append([s, d, m, 1])
        izq += [[s, d, m, 2] for m, d, _ in mi]
    return sorted([[s, d, m, 0] for s, d, m in mel] + der + izq)
