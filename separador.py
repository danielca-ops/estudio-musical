"""Separación de pistas: primero la voz y después los instrumentos.

Modelos de MVSep / Roman Solovyev (licencia MIT): BS PolarFormer para la voz y
BS Roformer Mega 53 para los instrumentos.
"""
import threading
import time
from pathlib import Path

import numpy as np
import requests

SR = 44100
AQUI = Path(__file__).resolve().parent
MODELOS = AQUI / "modelos"
_MSST = "https://github.com/ZFTurbo/Music-Source-Separation-Training/releases/download/"
_GAME = "https://github.com/openvpi/GAME/releases/download/v1.0.3/"
# nombre: (enlace, tamaño en bytes)
ARCHIVOS = {
    "voz.ckpt": (_MSST + "v1.0.20/model_bs_polarformer_float16.ckpt", 102410301),
    "instrumentos.ckpt": (_MSST + "v1.0.21/mvsep_mega_model_bs_roformer_53_stems_v1.ckpt", 1368919887),
    "pulso.onnx": ("https://raw.githubusercontent.com/mosynthkey/beat_this_cpp/07ab790a9ec2eda8093d52d249e3ec4f0510ee72/onnx/beat_this.onnx", 83077778),
    "GAME-1.0.3-medium-onnx.zip": (_GAME + "GAME-1.0.3-medium-onnx.zip", 179775226),
    "GAME-1.0.3-large-onnx.zip": (_GAME + "GAME-1.0.3-large-onnx.zip", 361619205),
}
# instrumentos del modelo Mega que usamos: (posición en el modelo, pista de la app)
CABEZAS = [("drums", 15, "drums"), ("bass", 4, "bass"), ("piano", 33, "piano"), ("digital-piano", 12, "piano"),
           ("guitar", 20, "guitar"), ("bowed_strings", 7, "strings"), ("synth", 38, "synth"), ("organ", 31, "synth"),
           ("wind", 50, "wind")]
PISTAS = ["vocals", "drums", "bass", "guitar", "piano", "strings", "synth", "wind", "other"]


class ErrorDescarga(Exception):
    pass


def conseguir(nombre, avisar=lambda f: None):
    """Ruta del modelo; lo descarga si falta y retoma descargas a medias."""
    MODELOS.mkdir(exist_ok=True)
    url, peso = ARCHIVOS[nombre]
    final = MODELOS / nombre
    if final.exists() and final.stat().st_size == peso:
        return final
    parte = MODELOS / (nombre + ".parte")
    for intento in range(4):
        n = parte.stat().st_size if parte.exists() else 0
        if n > peso:
            parte.unlink()
            n = 0
        if n < peso:
            try:
                with requests.get(url, stream=True, timeout=30, headers={"Range": f"bytes={n}-"} if n else {}) as r:
                    r.raise_for_status()
                    if n and r.status_code != 206:
                        n = 0
                    with open(parte, "ab" if n else "wb") as f:
                        for t in r.iter_content(1 << 20):
                            f.write(t)
                            n += len(t)
                            avisar(n / peso)
            except (requests.RequestException, OSError):
                time.sleep(2 * intento)
                continue
        if parte.stat().st_size == peso:
            parte.replace(final)
            return final
    raise ErrorDescarga(nombre)


def carpeta_zip(nombre, avisar=lambda f: None):
    """Carpeta ya extraída de un modelo que viene en ZIP."""
    import zipfile
    destino = MODELOS / nombre.removesuffix(".zip")
    if not (destino / "completo").exists():
        z = conseguir(nombre, avisar)
        with zipfile.ZipFile(z) as f:
            f.extractall(MODELOS)
        (destino / "completo").touch()
        z.unlink()
    return destino


_cargados = {}
_candado = threading.Lock()


def _modelo(cual, dev, avisar):
    import torch
    import roformer
    if (cual, dev) not in _cargados:
        if cual == "voz":
            m = roformer.cargar(conseguir("voz.ckpt", avisar), 256, 12, 4, [0], polar=True)
        else:
            m = roformer.cargar(conseguir("instrumentos.ckpt", avisar), 256, 12, 2, [i for _, i, _ in CABEZAS])
        _cargados[cual, dev] = m.to(dev)
    return _cargados[cual, dev]


class Presupuesto:
    """Reloj del modo rápido: avisa de cuánto queda."""
    def __init__(self, segundos=None):
        self.t0, self.limite = time.monotonic(), segundos

    def usado(self):
        return time.monotonic() - self.t0

    def queda(self):
        return float("inf") if self.limite is None else self.limite - self.usado()


def _pasada(m, x, salidas, solape, avisar, dev, reloj=None, parte=1.0, trozo=10 * SR):
    """Recorre la canción por trozos que se solapan y los funde.

    Con un reloj con límite, mide lo que tarda el primer trozo y, si no va a dar tiempo, solapa menos."""
    import torch
    n = x.shape[1]
    paso = int(trozo / solape)
    peso = torch.hann_window(trozo + 2)[1:-1]
    X = torch.nn.functional.pad(x, (trozo // 2, trozo + trozo // 2))
    suma = torch.zeros(salidas, 2, X.shape[1])
    W = torch.zeros(X.shape[1])
    inicios = list(range(0, n + trozo // 2, paso))
    i, t0 = -1, time.monotonic()
    while i + 1 < len(inicios):
        i += 1
        a = inicios[i]
        with torch.autocast("cuda", torch.float16, enabled=dev == "cuda"):
            y = m(X[:, a:a + trozo].to(dev)).float().cpu()
        suma[..., a:a + trozo] += y * peso
        W[a:a + trozo] += peso
        if i == 1 and reloj and (time.monotonic() - t0) / 2 * len(inicios) > reloj.queda() * parte:
            inicios = inicios[:2] + list(range(inicios[1] + int(trozo / 1.06), n + trozo // 2, int(trozo / 1.06)))
        avisar((i + 1) / len(inicios))
    return (suma / W.clamp(min=1e-4))[..., trozo // 2:trozo // 2 + n]


def _repasos(m, x, salidas, modo, avisar, dev, reloj, parte):
    """En modo preciso la canción se separa tres veces de formas distintas y se promedia."""
    if modo != "preciso":
        return _pasada(m, x, salidas, 1.25, avisar, dev, reloj, parte)
    y = _pasada(m, x, salidas, 2, lambda f: avisar(f / 3), dev)
    y += _pasada(m, x.flip(0), salidas, 2, lambda f: avisar((1 + f) / 3), dev).flip(1)        # canales cambiados
    d = 2 * SR + 137
    import torch
    z = _pasada(m, torch.nn.functional.pad(-x, (d, 0)), salidas, 2, lambda f: avisar((2 + f) / 3), dev)
    return (y - z[..., d:]) / 3                                                               # desplazada e invertida


def _rescatar(resto, grupos, duda=1.0):
    """Lo que ningún instrumento ha reclamado se reparte entre los que suenan en esa zona del espectro."""
    import torch
    nf, h = 4096, 1024
    v = torch.hann_window(nf)
    est = lambda a: torch.stft(a, nf, h, window=v, return_complex=True)
    T = est(resto)
    E = [est(g).abs().pow(2).sum(0) for g in grupos]
    S = sum(E) + duda * T.abs().pow(2).sum(0) + 1e-12
    return [g + torch.istft(T * (e / S), nf, h, window=v, length=resto.shape[1]) for g, e in zip(grupos, E)]


def separar(x, modo, dev, avisar, reloj):
    """x: tensor (2, muestras). Devuelve {pista: tensor}."""
    import torch
    with _candado, torch.inference_mode():
        red = lambda a, b, msg: lambda f: avisar(a + (b - a) * f, msg)
        m = _modelo("voz", dev, red(0, 0.05, "Descargando el modelo de voz"))
        ganancia = 0.9 / max(float(x.abs().max()), 1e-6)
        x = x * ganancia
        voz = _repasos(m, x, 1, modo, red(0.05, 0.35, "Separando la voz"), dev, reloj, 0.45)[0]
        m = _modelo("instrumentos", dev, red(0.35, 0.45, "Descargando el modelo de instrumentos"))
        inst = x - voz
        S = _repasos(m, inst, len(CABEZAS), modo, red(0.45, 0.93, "Separando los instrumentos"), dev, reloj, 0.9)
        avisar(0.95, "Limpiando lo que se cuela entre pistas")
        nombres = [p for p in PISTAS if p not in ("vocals", "other")]
        grupos = []
        for p in nombres:
            e = [S[i] for i, c in enumerate(CABEZAS) if c[2] == p]
            # si dos cabezas del mismo grupo dicen lo mismo, vale la que más energía tiene en cada momento
            grupos.append(e[0] if len(e) == 1 else _mayor(e))
        sal = {"vocals": voz, **dict(zip(nombres, grupos))}
        melodicas = [p for p in nombres if p != "bass"]  # el bajo sale mejor sin tocarlo
        for p, y in zip(melodicas, _rescatar(inst - sum(grupos), [sal[p] for p in melodicas])):
            sal[p] = y
        sal["other"] = inst - sum(sal[p] for p in nombres)
        # pistas vacías: lo que quede va al resto
        nivel = lambda a: float(a.pow(2).mean().sqrt())
        ref = nivel(x)
        for p in list(sal):
            if p not in ("vocals", "other") and nivel(sal[p]) < ref * 10 ** (-36 / 20):
                sal["other"] = sal["other"] + sal.pop(p)
        if nivel(sal["vocals"]) < ref * 10 ** (-40 / 20):
            sal["other"] = sal["other"] + sal.pop("vocals")
        if nivel(sal["other"]) < ref * 10 ** (-45 / 20):
            sal.pop("other")
        if dev == "cuda":
            torch.cuda.empty_cache()
        return sal


def _mayor(e):
    import torch
    n = e[0].shape[1]
    b = SR // 4
    E = torch.stack([torch.nn.functional.avg_pool1d(c.pow(2).mean(0)[None, None], 2 * b + 1, 1, b)[0, 0][:n] for c in e])
    w = torch.softmax(torch.log(E + 1e-10) * 4, 0)
    return sum(c * p for c, p in zip(e, w))
