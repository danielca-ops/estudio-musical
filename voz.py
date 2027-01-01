"""Notas cantadas con GAME (OpenVPI, licencia MIT) en ONNX."""
import numpy as np
import onnxruntime as ort


def sesion(ruta):
    o = ort.SessionOptions()
    o.log_severity_level = 3
    return ort.InferenceSession(str(ruta), o, providers=["CPUExecutionProvider"])


class Game:
    SR = 44100

    def __init__(self, carpeta):
        self.s = {n: sesion(carpeta / f"{n}.onnx") for n in ("encoder", "segmenter", "estimator", "bd2dur", "dur2bd")}

    def notas(self, y, pasos=8, umbral=0.2, presencia=0.2, avisar=lambda f: None):
        """y: voz mono a 44100. Devuelve [inicio, fin, altura con decimales]."""
        res = []
        trozos = cortar(y, self.SR)
        for i, (a, b) in enumerate(trozos):
            res += [[x + a / self.SR, z + a / self.SR, m] for x, z, m in self._trozo(y[a:b], pasos, umbral, presencia)]
            avisar((i + 1) / len(trozos))
        return res

    def _trozo(self, y, pasos, umbral, presencia):
        r = lambda n, **k: self.s[n].run(None, k)
        dur = np.array([len(y) / self.SR], np.float32)
        xs, xe, mt = r("encoder", waveform=y[None].astype(np.float32), duration=dur)
        conocidas = r("dur2bd", durations=dur[None], maskT=mt)[0]
        bd = conocidas
        for t in np.arange(pasos) / pasos:
            bd = r("segmenter", x_seg=xs, language=np.zeros(1, np.int64), known_boundaries=conocidas, prev_boundaries=bd,
                   t=np.array([t], np.float32), maskT=mt, threshold=np.array(umbral, np.float32), radius=np.array(2, np.int64))[0]
        d, mn = r("bd2dur", boundaries=bd, maskT=mt)
        pres, alt = r("estimator", x_est=xe, boundaries=bd, maskT=mt, maskN=mn, threshold=np.array(presencia, np.float32))
        fin = np.cumsum(d[0])
        return [[float(f - w), float(f), float(m)] for f, w, p, m, ok in zip(fin, d[0], pres[0], alt[0], mn[0]) if p and ok]


def cortar(y, sr, ideal=20.0, maximo=30.0):
    """Trozos de 20 a 30 s, cortados en el punto más callado."""
    n = len(y)
    h = sr // 50
    rms = np.sqrt(np.add.reduceat(y * y, np.arange(0, n, h)) / h)
    rms = np.convolve(rms, np.ones(9) / 9, "same")
    trozos, a = [], 0
    while n - a > maximo * sr:
        i, j = int((a + ideal * sr) / h), int((a + maximo * sr) / h)
        c = (i + int(np.argmin(rms[i:j]))) * h
        trozos.append((a, c))
        a = c
    return [*trozos, (a, n)]
