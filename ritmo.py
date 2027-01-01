"""Pulso, compás y tempo con Beat This! (CPJKU, licencia MIT) en ONNX."""
import numpy as np
import librosa
from voz import sesion

SR, SALTO, FPS = 22050, 441, 50


def _mel(y):
    S = np.abs(librosa.stft(y, n_fft=1024, hop_length=SALTO, window="hann", center=True, pad_mode="reflect")) / 32.0
    banco = librosa.filters.mel(sr=SR, n_fft=1024, n_mels=128, fmin=30, fmax=11000, htk=False, norm=None)
    return np.log1p(1000 * (banco @ S)).T.astype(np.float32)


def activaciones(y, ruta):
    """Probabilidad de pulso y de primer tiempo en cada fotograma (50 por segundo)."""
    s, M = sesion(ruta), _mel(y)
    n, borde, largo = len(M), 6, 1500
    P = np.full((2, n), -1000.0, np.float32)
    paso = largo - 2 * borde
    for a in range(-borde, max(1, n - borde), paso):
        i, j = max(0, a), min(n, a + largo)
        x = np.pad(M[i:j], ((i - a, max(0, min(a + largo, n + borde) - j)), (0, 0)))
        r = s.run(None, {"input_spectrogram": x[None]})
        u, v = max(0, a + borde), min(n, a + len(x) - borde)
        for k in (0, 1):
            P[k, u:v] = np.asarray(r[k]).reshape(-1)[u - a:v - a]
    return 1 / (1 + np.exp(-P))


def pulsos(y, ruta):
    """y mono a 22050 -> dict con pulsos (s), bpm, compás (3 o 4) y fase (índice del primer tiempo fuerte)."""
    b, d = activaciones(y, ruta)
    n = len(b)
    act = np.log(np.maximum(b, d) + 1e-3) - np.log(0.06)
    # tempo de referencia: autocorrelación de la activación, con preferencia suave por 70-170
    z = b - b.mean()
    ac = np.correlate(z, z, "full")[n - 1:]
    lags = np.arange(int(FPS * 60 / 220), min(n - 1, int(FPS * 60 / 45)))
    pico = lambda l: ac[l] + 0.5 * ac[np.minimum(2 * l, n - 1)]
    pref = np.exp(-0.5 * (np.log2(60 * FPS / lags / 115) / 0.9) ** 2)
    ref = lags[np.argmax(pico(lags) * pref)]
    # camino de pulsos más probable, con el tempo casi constante (admite cambios lentos)
    val, ant = act.copy(), np.full(n, -1)
    saltos = np.arange(max(2, int(ref * 0.75)), int(ref * 1.34) + 1)
    coste = -18 * np.log2(saltos / ref) ** 2
    for t in range(n):
        p = t - saltos
        ok = p >= 0
        if ok.any():
            c = val[p[ok]] + coste[ok]
            k = np.argmax(c)
            if c[k] > 0:
                val[t] += c[k]
                ant[t] = p[ok][k]
    t = n - 1 - int(np.argmax(val[::-1][:int(ref * 1.5)]))
    camino = []
    while t >= 0:
        camino.append(t)
        t = ant[t]
    f = np.array(camino[::-1])
    # posición fina del pico (interpolación) y suavizado local del tempo
    fino = []
    for i in f:
        a, c, e = b[max(0, i - 1)], b[i], b[min(n - 1, i + 1)]
        den = a - 2 * c + e
        fino.append(i + (0.5 * (a - e) / den if den < -1e-4 else 0))
    t = np.array(fino) / FPS
    idx, w = np.arange(len(t)), 6
    if len(t) > 8:
        t = np.array([np.polyval(np.polyfit(idx[max(0, k - w):k + w + 1], t[max(0, k - w):k + w + 1], 1), k) for k in idx])
    paso = float(np.median(np.diff(t)))
    # compás: el patrón de tiempos fuertes que mejor encaja
    fuerte = np.array([np.log(d[max(0, i - 2):i + 3].max() + 1e-3) for i in f])
    fuerte -= fuerte.mean()
    nota = lambda c, k: fuerte[k::c].mean() * np.sqrt(min(1, len(fuerte) / 24)) - (0.15 if c == 3 else 0)
    _, compas, fase = max((nota(c, k), c, k) for c in (3, 4) for k in range(c))
    dur = len(y) / SR
    antes = np.arange(t[0] - paso, -2 * paso, -paso)[::-1]
    despues = np.arange(t[-1] + paso, dur + 3 * paso, paso)
    return {"pulsos": [round(float(v), 4) for v in np.concatenate([antes, t, despues])], "bpm": round(60 / paso, 1),
            "compas": int(compas), "fase": int((fase + len(antes)) % compas)}
