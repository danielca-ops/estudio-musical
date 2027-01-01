"""Transcripción: de las pistas separadas a notas colocadas en el compás."""
import numpy as np
import librosa
from voz import sesion

# ---------- rejilla ----------


class Rejilla:
    """Cuatro casillas (semicorcheas) por pulso."""
    def __init__(self, pulsos):
        self.p = np.asarray(pulsos, float)
        self.n = (len(self.p) - 1) * 4
        self.t = np.interp(np.arange(self.n + 1) / 4, np.arange(len(self.p)), self.p)

    def u(self, t):
        return np.interp(t, self.p, np.arange(len(self.p))) * 4


def retraso(u):
    """Desfase común respecto a la rejilla, en semicorcheas (entre -0,5 y 0,5)."""
    if len(u) < 4:
        return 0.0
    z = np.mean(np.exp(2j * np.pi * np.asarray(u)))  # a la semicorchea
    return float(np.angle(z) / (2 * np.pi)) if abs(z) > 0.25 else 0.0


# ---------- altura cantada ----------
def altura(y, sr, fmin=65, fmax=1100, avisar=lambda f: None):
    """Curva de altura (MIDI con decimales, NaN sin voz) cada 256 muestras a 22050 Hz."""
    if sr != 22050:
        y = librosa.resample(y, orig_sr=sr, target_sr=22050)
    sr, hop = 22050, 256
    total = len(y) // hop + 1
    f0 = np.full(total, np.nan)
    trozo, margen = hop * 860, hop * 20
    for i in range(0, len(y), trozo):
        a, b = max(0, i - margen), min(len(y), i + trozo + margen)
        if np.abs(y[a:b]).max() > 2e-3:
            f, voz, _ = librosa.pyin(y[a:b], fmin=fmin, fmax=fmax, sr=sr, frame_length=2048, hop_length=hop,
                                     resolution=0.1, fill_na=np.nan)
            f = np.where(voz, f, np.nan)
            ini, n = (i - a) // hop, 0
            n = min(trozo // hop, len(f) - ini, total - i // hop)
            f0[i // hop:i // hop + n] = f[ini:ini + n]
        avisar(min(1, (i + trozo) / len(y)))
    rms = librosa.feature.rms(y=y, frame_length=1024, hop_length=hop)[0][:total]
    db = 20 * np.log10(np.pad(rms, (0, total - len(rms))) + 1e-9)
    viva = np.isfinite(f0)
    if viva.any():
        f0[db < np.percentile(db[viva], 90) - 34] = np.nan
    return 69 + 12 * np.log2(f0 / 440), hop / sr, db


def afinacion(alturas, pesos=None):
    """Cuánto se aparta la grabación de La=440, en semitonos."""
    a = np.asarray(alturas, float)
    ok = np.isfinite(a)
    if ok.sum() < 3:
        return 0.0
    w = np.ones(ok.sum()) if pesos is None else np.asarray(pesos)[ok]
    return float(np.angle(np.sum(w * np.exp(2j * np.pi * a[ok]))) / (2 * np.pi))


ESCALA = {"mayor": {0, 2, 4, 5, 7, 9, 11}, "menor": {0, 2, 3, 5, 7, 8, 10}}


def golpes(R, y, sr=44100, atras=0.0):
    """Ataques de la voz (consonantes, respiraciones, repeticiones) en cada casilla, de 0 a 1."""
    if sr != 22050:
        y = librosa.resample(y, orig_sr=sr, target_sr=22050)
    S = librosa.feature.melspectrogram(y=y, sr=22050, n_fft=1024, hop_length=128, n_mels=80, fmin=120, fmax=9000)
    L = librosa.power_to_db(S, ref=np.percentile(S.max(0), 95) + 1e-9, top_db=55)
    f = np.maximum(0, L[:, 4:] - L[:, :-4]).mean(0)
    f = np.pad(f, (2, 2))
    b = np.interp(np.arange(R.n + 1) + atras, np.arange(R.n + 1), R.t) * 22050 / 128
    g = np.zeros(R.n + 1)
    for s in range(R.n + 1):
        w = 0.45 * (b[min(R.n, s + 1)] - b[max(0, min(R.n, s + 1) - 1)])
        i, j = int(b[s] - w), int(b[s] + w) + 1
        if j > 0 and i < len(f):
            g[s] = f[max(0, i):j].max()
    return np.clip(g / (np.percentile(g[g > 0], 93) + 1e-9), 0, 1) if (g > 0).any() else g


def decodificar(R, fuentes, curva=None, tono=None, golpe=None, lo=40, hi=96, coste=1.2, wo=1.6, wg=0.8, sencillo=False):
    """Elige la melodía más probable casilla a casilla.

    fuentes: lista de (peso, [[inicio, fin, altura]]) de los modelos de notas.
    curva: (peso, alturas, paso en segundos), la altura fotograma a fotograma.
    Devuelve [{s, d, m}] en semicorcheas desde el pulso 0.
    """
    K, N = hi - lo + 1, R.n
    E, V, O = np.zeros((N, K)), np.zeros(N), np.zeros(N + 1)
    todas = [n for _, l in fuentes for n in l]
    if not todas and curva is None:
        return []
    atras = np.clip(retraso([R.u(n[0]) for n in todas]), -0.4, 0.4)
    total = sum(w for w, _ in fuentes) + (curva[0] if curva else 0)
    for w, l in fuentes:
        for a, b, m in l:
            x, z = R.u(a) - atras, R.u(b) - atras
            if z - x < 0.15:
                continue
            g = np.exp(-0.5 * ((np.arange(lo, hi + 1) - m) / 0.33) ** 2)
            for s in range(max(0, int(x)), min(N, int(np.ceil(z)))):
                c = max(0, min(z, s + 1) - max(x, s)) * w / total
                E[s] += c * g
                V[s] += c
            for s in range(max(0, int(np.round(x)) - 1), min(N, int(np.round(x)) + 2)):
                O[s] += w / total * np.exp(-0.5 * ((x - s) / 0.42) ** 2)
    if curva:
        w, h, paso = curva
        t = np.arange(len(h)) * paso
        u = R.u(t) - atras
        for s in range(N):
            i, j = np.searchsorted(u, (s + 0.12, s + 1))
            f = h[i:j]
            if j <= i:
                continue
            f = f[np.isfinite(f)]
            if len(f):
                g = np.exp(-0.5 * ((np.arange(lo, hi + 1)[None] - f[:, None]) / 0.38) ** 2).sum(0) / (j - i)
                E[s] += g * w / total
                V[s] += len(f) / (j - i) * w / total
    if tono:
        buenas = np.array([(m - tono["tonica"]) % 12 in ESCALA[tono["modo"]] for m in range(lo, hi + 1)])
        E *= np.where(buenas, 1.0, 0.86)
    # métrica: empezar en el pulso cuesta menos que en una semicorchea suelta
    metrica = np.array([0.0, 0.34, 0.08, 0.34])
    if sencillo:
        metrica = np.array([0.0, 9.0, 0.08, 9.0])
    nueva = coste + metrica[np.arange(N) % 4] - wo * np.minimum(O[:N], 1)
    if golpe is not None:
        nueva = nueva - wg * golpe[:N]
    punt = 2.0 * E - 0.35
    sil = 1.1 * (1 - np.minimum(V, 1)) - 0.35
    # Viterbi: estado K = silencio
    val = np.append(punt[0] - np.maximum(nueva[0], 0.05), sil[0])
    ant = np.zeros((N, K + 1), int)
    ini = np.zeros((N, K + 1), bool)
    ini[0, :K] = True
    for s in range(1, N):
        mejor = int(np.argmax(val))
        entrar = val[mejor] - max(nueva[s], 0.05)
        sigue = val[:K]
        usa = entrar > sigue
        v = np.where(usa, entrar, sigue) + punt[s]
        ant[s, :K] = np.where(usa, mejor, np.arange(K))
        ini[s, :K] = usa
        calla = mejor if val[mejor] - 0.12 > val[K] else K
        r = max(val[K], val[mejor] - 0.12) + sil[s]
        ant[s, K] = calla
        val = np.append(v, r)
    e = int(np.argmax(val))
    res, fin = [], N
    for s in range(N - 1, -1, -1):
        if e < K and ini[s, e]:
            res.append({"s": s, "d": fin - s, "m": e + lo})
            fin = s
        elif e == K:
            fin = s
        e = ant[s, e]
    return res[::-1]


# ---------- acompañamiento: varias notas a la vez ----------
class Poli:
    """Basic Pitch (Spotify, licencia Apache 2.0) en ONNX: probabilidad de cada nota y de cada ataque."""
    SR, HOP, VEN, SOL = 22050, 256, 43844, 30

    def __init__(self, ruta):
        self.s = sesion(ruta)

    def _una(self, y):
        sol = self.SOL * self.HOP
        paso = self.VEN - sol
        n = len(y)
        y = np.concatenate([np.zeros(sol // 2, np.float32), y.astype(np.float32)])
        vs = [np.pad(y[i:i + self.VEN], (0, max(0, self.VEN - len(y[i:i + self.VEN])))) for i in range(0, len(y), paso)]
        notas, ataques = [], []
        for i in range(0, len(vs), 8):
            a, b = self.s.run(["StatefulPartitionedCall:1", "StatefulPartitionedCall:2"],
                              {"serving_default_input_2:0": np.stack(vs[i:i + 8])[..., None]})
            notas.append(a[:, self.SOL // 2:-self.SOL // 2])
            ataques.append(b[:, self.SOL // 2:-self.SOL // 2])
        m = n // self.HOP
        # cada ventana da 142 fotogramas útiles: se colocan por tiempo para que no haya deriva
        res = []
        for x in (notas, ataques):
            x = np.concatenate(x)
            z = np.zeros((m + 200, 88), np.float32)
            for k, w in enumerate(x):
                a = int(round(k * paso / self.HOP))
                q = z[a:a + len(w)]
                q[:] = w[:len(q)]
            res.append(z[:m])
        return res

    def __call__(self, y, repaso=False):
        """y mono a 22050 -> (notas, ataques), cada uno fotogramas x 88 (la nota 0 es el La más grave)."""
        pico = np.abs(y).max()
        if pico < 1e-3:
            m = len(y) // self.HOP
            return np.zeros((m, 88), np.float32), np.zeros((m, 88), np.float32)
        y = y / pico * 0.8
        n, a = self._una(y)
        if repaso:  # segunda y tercera lectura, desplazando el audio, y promedio
            for d in (self.HOP * 47, self.HOP * 95):
                n2, a2 = self._una(np.concatenate([np.zeros(d, y.dtype), y]))
                n, a = n + n2[d // self.HOP:][:len(n)], a + a2[d // self.HOP:][:len(a)]
            n, a = n / 3, a / 3
        return n, a


def en_casillas(R, n, a, atras=0.0):
    """Resume las probabilidades en la rejilla: (casillas x 88 de nota, casillas x 88 de ataque)."""
    fps = Poli.SR / Poli.HOP
    b = np.interp(np.arange(R.n + 1) + atras, np.arange(R.n + 1), R.t) * fps
    N, A = np.zeros((R.n, 88), np.float32), np.zeros((R.n, 88), np.float32)
    for s in range(R.n):
        i, j = int(round(b[s])), int(round(b[s + 1]))
        if j <= 0 or i >= len(n) or j <= i:
            continue
        i = max(0, i)
        N[s] = n[i:j].mean(0)
        w = max(1, int((b[s + 1] - b[s]) * 0.5))
        A[s] = a[max(0, i - w):i + w + 1].max(0)
    return N, A


def acompanamiento(R, N, A, umbral=0.35, ataque=0.6, lo=21, hi=108):
    """Notas de una pista con acordes, ya en la rejilla: [s, d, m, fuerza]."""
    res = []
    for m in range(lo, hi + 1):
        x, o = N[:, m - 21], A[:, m - 21].copy()
        # un ataque pertenece a una sola casilla: la más fuerte de las vecinas, y en duda la más cercana al pulso
        peso = o * np.where(np.arange(len(o)) % 2, 0.85, 1.0)
        v = np.pad(peso, 1)
        o[(peso < v[:-2]) | (peso < v[2:])] = 0
        s = 0
        while s < R.n:
            if x[s] >= umbral and (o[s] >= ataque or x[s] >= umbral + 0.22 and s % 2 == 0):
                e = s + 1
                while e < R.n and x[e] >= umbral * 0.6 and not (o[e] >= ataque):
                    e += 1
                res.append([s, e - s, m, float(x[s:e].mean() * (0.6 + 0.4 * o[s]))])
                s = e
            else:
                s += 1
    # armónicos fantasma: una octava, 12ª o dos octavas por encima de otra mucho más fuerte, a la vez
    por = {}
    for r in res:
        por.setdefault(r[0], {})[r[2]] = r[3]
    return sorted(r for r in res if not any(por[r[0]].get(r[2] - k, 0) * f > r[3] for k, f in ((12, 0.5), (19, 0.55), (24, 0.55), (28, 0.5))))


def bajo(R, N, A, tono=None):
    """Línea de bajo: una sola nota a la vez."""
    K = np.arange(28, 64)
    E, O = N[:, K - 21].copy(), A[:, K - 21]
    E[:, 12:] -= 0.25 * E[:, :-12]  # la octava grave manda
    n, k = E.shape
    val = np.append(E[0] - 0.2, 0.0)
    ant, ini = np.zeros((n, k + 1), int), np.ones((n, k + 1), bool)
    met = np.array([0, 0.18, 0.05, 0.18])
    for s in range(1, n):
        b = int(np.argmax(val))
        entra = val[b] - 0.55 - met[s % 4] + 1.75 * np.maximum(0, O[s] - 0.25)
        usa = entra > val[:k]
        v = np.where(usa, entra, val[:k]) + 1.6 * E[s] - 0.42
        ant[s, :k], ini[s, :k] = np.where(usa, b, np.arange(k)), usa
        c = b if val[b] - 0.1 > val[k] else k
        ant[s, k] = c
        val = np.append(v, max(val[k], val[b] - 0.1))
    e, fin, res = int(np.argmax(val)), n, []
    for s in range(n - 1, -1, -1):
        if e < k and (ini[s, e] or s == 0):
            res.append([s, fin - s, int(K[e]), float(E[s:fin, e].mean())])
            fin = s
        elif e == k:
            fin = s
        e = ant[s, e]
    return res[::-1]


# ---------- acordes ----------
TIPOS = {"": (0, 4, 7), "m": (0, 3, 7), "7": (0, 4, 7, 10), "maj7": (0, 4, 7, 11), "m7": (0, 3, 7, 10),
         "dim": (0, 3, 6), "sus4": (0, 5, 7), "5": (0, 7)}
CASTIGO = {"": 0.0, "m": 0.0, "7": 0.07, "maj7": 0.07, "m7": 0.07, "dim": 0.06, "sus4": 0.06, "5": 0.05}


def acordes(R, croma, graves, compas, fase, tono):
    """Un acorde por pulso como mucho, con preferencia por cambiar al empezar el compás.

    croma, graves: casillas x 12."""
    P = R.n // 4
    C = croma[:P * 4].reshape(P, 4, 12).mean(1)
    G = graves[:P * 4].reshape(P, 4, 12).mean(1)
    eti = [(t, k) for k in TIPOS for t in range(12)]
    M = np.zeros((len(eti), 12))
    for i, (t, k) in enumerate(eti):
        M[i, [(t + x) % 12 for x in TIPOS[k]]] = 1
        M[i] /= np.linalg.norm(M[i])
    nor = np.linalg.norm(C, axis=1, keepdims=True)
    S = (C / np.maximum(nor, 1e-6)) @ M.T
    S -= np.array([CASTIGO[k] for _, k in eti])
    S += 0.30 * (G / np.maximum(G.max(1, keepdims=True), 1e-6))[:, [t for t, _ in eti]]
    esc = {(tono["tonica"] + x) % 12 for x in ESCALA[tono["modo"]]}
    S += np.array([0.16 * (len({(t + x) % 12 for x in TIPOS[k]} & esc) / len(TIPOS[k])) for t, k in eti])
    nada = nor[:, 0] < 0.12 * np.percentile(nor, 90)
    S[nada] = 0
    val, ant = S[0].copy(), np.zeros((P, len(eti)), int)
    for p in range(1, P):
        pos = (p - fase) % compas
        c = 0.25 if pos == 0 else 0.5 if compas == 4 and pos == 2 else 0.95
        b = int(np.argmax(val))
        cambia = val[b] - c > val
        ant[p] = np.where(cambia, b, np.arange(len(eti)))
        val = np.where(cambia, val[b] - c, val) + S[p]
    e, cam = int(np.argmax(val)), []
    for p in range(P - 1, -1, -1):
        cam.append(e)
        e = ant[p][e]
    cam = cam[::-1]
    res = []
    for p, e in enumerate(cam):
        if nada[p]:
            continue
        t, k = eti[e]
        if res and res[-1][2:] == [t, k] and res[-1][0] + res[-1][1] == p * 4:
            res[-1][1] += 4
        else:
            res.append([p * 4, 4, t, k])
    return res


MAYOR = np.array([6.35, 2.23, 3.48, 2.33, 4.38, 4.09, 2.52, 5.19, 2.39, 3.66, 2.29, 2.88])
MENOR = np.array([6.33, 2.68, 3.52, 5.38, 2.60, 3.53, 2.54, 4.75, 3.98, 2.69, 3.34, 3.17])


def relativa(tono, acordes):
    """Mayor o su relativa menor: tienen las mismas notas, así que se decide por los acordes."""
    M = tono["tonica"] if tono["modo"] == "mayor" else (tono["tonica"] + 3) % 12
    m = (M + 9) % 12
    total = sum(a[1] for a in acordes) or 1
    def casa(t, menor):
        es = lambda a: a[2] == t and (a[3] in (("m", "m7") if menor else ("", "maj7", "sus4")) or a[3] == "5")
        p = sum(a[1] for a in acordes if es(a)) / total
        return p + (0.15 if acordes and es(acordes[0]) else 0) + (0.3 if acordes and es(acordes[-1]) else 0)
    a, b = casa(M, False), casa(m, True)
    if abs(a - b) < 0.08:
        return tono
    return {"tonica": M, "modo": "mayor"} if a > b else {"tonica": m, "modo": "menor"}


def tonalidad(croma):
    mejor = max(((np.corrcoef(np.roll(p, t), croma)[0, 1], t, m) for m, p in (("mayor", MAYOR), ("menor", MENOR)) for t in range(12)), key=lambda q: q[0])
    return {"tonica": int(mejor[1]), "modo": mejor[2]}
