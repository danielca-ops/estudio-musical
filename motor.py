"""Motor de audio: conversión, separación de pistas y detección de la melodía."""
import subprocess, threading
import numpy as np
import soundfile as sf
import imageio_ffmpeg

SR = 44100
FFMPEG = imageio_ffmpeg.get_ffmpeg_exe()
_NOWIN = getattr(subprocess, "CREATE_NO_WINDOW", 0)


class ErrorUsuario(Exception):
    """Error con un mensaje pensado para enseñarlo en pantalla."""


def ffmpeg(*args):
    r = subprocess.run([FFMPEG, "-hide_banner", "-loglevel", "error", "-y", *map(str, args)],
                       capture_output=True, stdin=subprocess.DEVNULL, creationflags=_NOWIN)
    return r.returncode, r.stderr.decode("utf-8", "replace")


def a_wav(origen, destino):
    """Convierte cualquier audio o vídeo a WAV estéreo de 44,1 kHz."""
    code, err = ffmpeg("-i", origen, "-map", "0:a:0", "-vn", "-ac", 2, "-ar", SR,
                       "-c:a", "pcm_s16le", destino)
    if code:
        if "matches no streams" in err:
            raise ErrorUsuario("Ese vídeo no tiene sonido.")
        raise ErrorUsuario("No he podido leer ese archivo. Puede estar dañado, protegido o no ser audio ni vídeo.")
    info = sf.info(str(destino))
    if info.frames < SR:
        raise ErrorUsuario("El audio dura menos de un segundo.")
    return info.frames / SR


# ---------- separación ----------
_modelos = {}
_candado = threading.Lock()


def dispositivo():
    try:
        import torch
        if torch.cuda.is_available():
            return "cuda", torch.cuda.get_device_name(0)
        return "cpu", None
    except Exception:
        return None, None


def cargar_modelo(nombre):
    if nombre not in _modelos:
        from demucs.pretrained import get_model
        try:
            _modelos[nombre] = get_model(nombre).eval()
        except Exception as e:
            raise ErrorUsuario("No he podido descargar el modelo de separación. "
                               f"Comprueba la conexión a internet y repite. ({type(e).__name__})")
    return _modelos[nombre]


class _Tqdm:
    """Sustituye la barra de progreso de Demucs para enseñarla en la app."""
    def __init__(self, vueltas, avisar):
        self.vueltas, self.vuelta, self.avisar = vueltas, 0, avisar

    def tqdm(self, it, **_):
        it = list(it)
        for i, x in enumerate(it):
            yield x
            self.avisar((self.vuelta + (i + 1) / len(it)) / self.vueltas)
        self.vuelta += 1


def separar(wav, carpeta, nombre, avisar):
    import torch
    import demucs.apply as da
    with _candado:
        avisar(0, "Cargando el modelo (la primera vez se descarga)")
        modelo = cargar_modelo(nombre)
        x, _ = sf.read(str(wav), dtype="float32", always_2d=True)
        mezcla = torch.from_numpy(x.T.copy())
        ref = mezcla.mean(0)
        media, desv = ref.mean(), ref.std()
        if desv < 1e-6:
            raise ErrorUsuario("Esa canción está en silencio.")
        mezcla = (mezcla - media) / desv
        vueltas = len(getattr(modelo, "models", [0]))

        def correr(dev):
            original = da.tqdm
            da.tqdm = _Tqdm(vueltas, lambda f: avisar(f, "Separando pistas"))
            try:
                with torch.no_grad():
                    return da.apply_model(modelo, mezcla[None], device=dev, shifts=0,
                                          split=True, overlap=0.25, progress=True)[0].cpu()
            finally:
                da.tqdm = original

        dev, _ = dispositivo()
        try:
            salida = correr(dev)
        except RuntimeError as e:
            if dev != "cuda" or "memory" not in str(e).lower():
                raise
            torch.cuda.empty_cache()
            avisar(0, "Falta memoria en la gráfica: sigo con el procesador")
            salida = correr("cpu")
        salida = salida * desv + media
        carpeta.mkdir(exist_ok=True)
        for viejo in carpeta.glob("*.wav"):
            viejo.unlink()
        for fuente, s in zip(modelo.sources, salida):
            sf.write(str(carpeta / f"{fuente}.wav"), s.numpy().T.clip(-1, 1), SR, subtype="PCM_16")
        if dev == "cuda":
            torch.cuda.empty_cache()
        return list(modelo.sources)


# ---------- melodía ----------
RANGOS = {"bass": (30, 400), "guitar": (75, 1320), "piano": (60, 2100), "vocals": (65, 1100)}


def _mono(ruta, sr, desde=0.0, hasta=None):
    import librosa
    info = sf.info(str(ruta))
    a = int(desde * info.samplerate)
    b = info.frames if hasta is None else min(info.frames, int(hasta * info.samplerate))
    if b - a < info.samplerate // 2:
        raise ErrorUsuario("El trozo elegido es demasiado corto.")
    x, r = sf.read(str(ruta), start=a, stop=b, dtype="float32", always_2d=True)
    return librosa.resample(x.mean(1), orig_sr=r, target_sr=sr)


def _curva(y, sr, hop, fmin, fmax, avisar):
    """Altura en semitonos MIDI por fotograma (NaN donde no hay nota). Va por trozos para poder avisar."""
    import librosa
    marco = 4096 if fmin < 45 else 2048
    trozo, margen = hop * 860, hop * 20
    total = len(y) // hop + 1
    f0 = np.full(total, np.nan)
    for i in range(0, len(y), trozo):
        a, b = max(0, i - margen), min(len(y), i + trozo + margen)
        if np.abs(y[a:b]).max() > 1e-3:
            f, voz, _ = librosa.pyin(y[a:b], fmin=fmin, fmax=fmax, sr=sr, frame_length=marco,
                                     hop_length=hop, resolution=0.1, fill_na=np.nan)
            f = np.where(voz, f, np.nan)
            ini = (i - a) // hop
            n = min(trozo // hop, len(f) - ini, total - i // hop)
            f0[i // hop:i // hop + n] = f[ini:ini + n]
        avisar(min(1, (i + trozo) / len(y)))
    return 69 + 12 * np.log2(f0 / 440)


def _notas(midi, y, sr, hop):
    """Convierte la curva de altura en notas sueltas."""
    import librosa
    from scipy.ndimage import median_filter
    n = len(midi)
    rms = librosa.feature.rms(y=y, frame_length=1024, hop_length=hop)[0]
    rms = np.pad(rms, (0, max(0, n - len(rms))))[:n]
    db = 20 * np.log10(rms + 1e-9)
    viva = np.isfinite(midi)
    if not viva.any():
        return []
    viva &= db > np.percentile(db[viva], 90) - 32
    if viva.sum() < 4:
        return []
    # desafinación general de la grabación
    fase = np.angle(np.mean(np.exp(2j * np.pi * midi[viva]))) / (2 * np.pi)
    midi = midi - fase
    seg = lambda s: max(1, int(round(s * sr / hop)))
    # tapa huecos muy cortos (consonantes) dentro de una misma nota
    i, hueco = 0, seg(0.05)
    while i < n:
        if not viva[i]:
            j = i
            while j < n and not viva[j]:
                j += 1
            if 0 < i and j < n and j - i <= hueco and abs(midi[j] - midi[i - 1]) < 0.7:
                midi[i:j] = (midi[j] + midi[i - 1]) / 2
                viva[i:j] = True
            i = j
        else:
            i += 1
    # golpes de voz: bajada y subida clara de volumen dentro de una nota repetida
    suave = np.convolve(db, np.ones(3) / 3, "same")
    paso = seg(0.09)
    corte = np.zeros(n, bool)
    for k in range(paso, n - paso):
        if suave[k] == suave[k - paso:k + paso + 1].min():
            if min(suave[k - paso:k].max(), suave[k:k + paso + 1].max()) - suave[k] > 7:
                corte[k] = True
    notas, i = [], 0
    persistir, minimo = seg(0.07), seg(0.085)
    while i < n:
        if not viva[i]:
            i += 1
            continue
        j = i
        while j < n and viva[j]:
            j += 1
        linea = median_filter(midi[i:j], size=min(seg(0.09) | 1, max(1, (j - i) | 1)), mode="nearest")
        ini, actual, fuera = 0, None, 0
        bordes = []
        for k, v in enumerate(linea):
            if actual is None:
                actual = np.median(linea[k:k + persistir])
            if corte[i + k] and k - ini >= minimo:
                bordes.append(k); ini, actual, fuera = k, None, 0
                continue
            if abs(v - actual) > 0.62:
                fuera += 1
                if fuera >= persistir:
                    c = k - fuera + 1
                    bordes.append(c); ini, fuera = c, 0
                    actual = np.median(linea[c:k + 1])
            else:
                fuera = 0
                actual += 0.06 * (v - actual)
        marcas = [0, *bordes, j - i]
        for a, b in zip(marcas, marcas[1:]):
            if b - a < minimo:
                continue
            tramo = linea[a:b]
            borde = (b - a) // 5
            alt = int(round(float(np.median(tramo[borde:b - a - borde] if b - a - 2 * borde > 0 else tramo))))
            notas.append([(i + a) * hop / sr, (i + b) * hop / sr, alt])
        i = j
    # errores de octava: nota suelta a una octava justa de sus vecinas
    for k in range(1, len(notas) - 1):
        vec = [m for *_, m in notas[max(0, k - 3):k] + notas[k + 1:k + 4]]
        d = notas[k][2] - np.median(vec)
        if abs(d) > 9.5 and max(vec) - min(vec) < 10:
            notas[k][2] -= 12 * int(np.sign(d))
    # une trozos seguidos de la misma nota partidos por un adorno, no por un golpe de voz
    unidas = []
    for x in notas:
        p = unidas[-1] if unidas else None
        c = int(round(x[0] * sr / hop))
        if p and p[2] == x[2] and x[0] - p[1] < 0.03 and not corte[max(0, c - 2):c + 3].any():
            p[1] = x[1]
        else:
            unidas.append(x)
    return unidas


MAYOR = np.array([6.35, 2.23, 3.48, 2.33, 4.38, 4.09, 2.52, 5.19, 2.39, 3.66, 2.29, 2.88])
MENOR = np.array([6.33, 2.68, 3.52, 5.38, 2.60, 3.53, 2.54, 4.75, 3.98, 2.69, 3.34, 3.17])


def tonalidad(perfil):
    mejor = max(((np.corrcoef(np.roll(p, t), perfil)[0, 1], t, m)
                 for m, p in (("mayor", MAYOR), ("menor", MENOR)) for t in range(12)), key=lambda q: q[0])
    return {"tonica": int(mejor[1]), "modo": mejor[2]}


def pulso(original):
    """Tiempos de cada pulso de la canción y tempo aproximado."""
    import librosa
    y = _mono(original, 22050)
    fuerza = librosa.onset.onset_strength(y=y, sr=22050, aggregate=np.median)
    _, b = librosa.beat.beat_track(onset_envelope=fuerza, sr=22050, trim=False)
    t = librosa.frames_to_time(b, sr=22050)
    if len(t) < 4:
        t = np.arange(0, len(y) / 22050 + .5, .5)
    # los pulsos detectados tiemblan unas milésimas: se suavizan sin perder los cambios de tempo
    idx = np.arange(len(t))
    w = 8
    s = np.array([np.polyval(np.polyfit(idx[max(0, k - w):k + w + 1], t[max(0, k - w):k + w + 1], 1), k) for k in idx])
    t = np.maximum.accumulate(s)
    paso = float(np.median(np.diff(t)))
    antes = np.arange(t[0] - paso, -paso, -paso)[::-1]
    despues = np.arange(t[-1] + paso, len(y) / 22050 + 2 * paso, paso)
    t = np.concatenate([antes, t, despues])
    croma = librosa.feature.chroma_cqt(y=librosa.effects.harmonic(y), sr=22050, hop_length=2048).mean(1)
    return {"pulsos": [round(float(v), 4) for v in t], "bpm": round(60 / paso, 1), "croma": croma.tolist()}


def melodia(ruta, pista, desde, hasta, avisar):
    import librosa
    sr, hop = 22050, 256
    y = _mono(ruta, sr, desde, hasta)
    fmin, fmax = RANGOS.get(pista, (65, 1320))
    curva = _curva(y, sr, hop, fmin, fmax, avisar)
    return [{"a": round(a + desde, 4), "b": round(b + desde, 4), "m": m} for a, b, m in _notas(curva, y, sr, hop)]


# ---------- exportar ----------
def mezclar(rutas_ganancias, destino_wav):
    suma = None
    for ruta, g in rutas_ganancias:
        x, _ = sf.read(str(ruta), dtype="float32", always_2d=True)
        suma = x * g if suma is None else suma + x * g
    pico = float(np.abs(suma).max())
    if pico > 0.99:
        suma *= 0.99 / pico
    sf.write(str(destino_wav), suma, SR, subtype="PCM_16")


def convertir(origen, destino, fmt, calidad):
    codec = {"mp3": ["-c:a", "libmp3lame", "-b:a", calidad + "k"], "wav": ["-c:a", "pcm_s16le"], "flac": ["-c:a", "flac"]}[fmt]
    code, err = ffmpeg("-i", origen, "-map", "0:a:0", "-vn", "-map_metadata", "0", *codec, destino)
    if code:
        raise ErrorUsuario("No tiene sonido." if "matches no streams" in err else "No se puede leer el archivo.")


def a_mp3(wav, mp3):
    code, err = ffmpeg("-i", wav, "-c:a", "libmp3lame", "-b:a", "320k", mp3)
    if code:
        raise ErrorUsuario("No he podido crear el MP3.")
