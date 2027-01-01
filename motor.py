"""Motor de audio: conversión, separación de pistas, transcripción y exportación."""
import json, subprocess, threading, time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import numpy as np
import soundfile as sf
import imageio_ffmpeg
from separador import AQUI, ErrorDescarga, Presupuesto

SR = 44100
FFMPEG = imageio_ffmpeg.get_ffmpeg_exe()
_NOWIN = getattr(subprocess, "CREATE_NO_WINDOW", 0)
LIMITE_RAPIDO = 300  # segundos
MODOS = ("rapido", "preciso")


class ErrorUsuario(Exception):
    """Error con un mensaje pensado para enseñarlo en pantalla."""


def ffmpeg(*args):
    r = subprocess.run([FFMPEG, "-hide_banner", "-loglevel", "error", "-y", *map(str, args)],
                       capture_output=True, stdin=subprocess.DEVNULL, creationflags=_NOWIN)
    return r.returncode, r.stderr.decode("utf-8", "replace")


def a_wav(origen, destino):
    """Convierte cualquier audio o vídeo a WAV estéreo de 44,1 kHz.

    Los MP3 de canciones muy fuertes se pasan del máximo al descomprimirlos: se leen con decimales
    y se baja el volumen lo justo, en lugar de recortar la onda."""
    tmp = Path(destino).with_suffix(".f32.wav")
    try:
        code, err = ffmpeg("-i", origen, "-map", "0:a:0", "-vn", "-ac", 2, "-ar", SR, "-c:a", "pcm_f32le", tmp)
        if code:
            if "matches no streams" in err:
                raise ErrorUsuario("Ese vídeo no tiene sonido.")
            raise ErrorUsuario("No he podido leer ese archivo. Puede estar dañado, protegido o no ser audio ni vídeo.")
        x, _ = sf.read(str(tmp), dtype="float32", always_2d=True)
    finally:
        tmp.unlink(missing_ok=True)
    if len(x) < SR:
        raise ErrorUsuario("El audio dura menos de un segundo.")
    pico = float(np.abs(x).max())
    if pico > 0.98:
        x *= 0.98 / pico
    sf.write(str(destino), x, SR, subtype="PCM_24")
    return len(x) / SR


def dispositivo():
    try:
        import torch
        if torch.cuda.is_available():
            return "cuda", torch.cuda.get_device_name(0)
        return "cpu", None
    except Exception:
        return None, None


# ---------- separación ----------
def separar(wav, carpeta, modo, avisar):
    import torch
    import separador
    x, _ = sf.read(str(wav), dtype="float32", always_2d=True)
    if np.abs(x).max() < 1e-4:
        raise ErrorUsuario("Esa canción está en silencio.")
    x = torch.from_numpy(x.T.copy())
    dev, _ = dispositivo()
    reloj = Presupuesto(LIMITE_RAPIDO if modo == "rapido" else None)
    try:
        try:
            sal = separador.separar(x, modo, dev, avisar, reloj)
        except torch.cuda.OutOfMemoryError:
            separador._cargados.clear()
            torch.cuda.empty_cache()
            avisar(0, "Falta memoria en la gráfica: sigo con el procesador")
            sal = separador.separar(x, modo, "cpu", avisar, reloj)
    except ErrorDescarga:
        raise ErrorUsuario("No he podido descargar un modelo. Comprueba la conexión a internet y repite.")
    avisar(0.98, "Guardando las pistas")
    nueva = carpeta.with_name("pistas-nuevas")
    _vaciar(nueva)
    nueva.mkdir()
    # el mismo volumen para todas: así la suma sigue siendo la canción y ninguna se recorta
    k = min(1.0, 0.98 / max(float(s.abs().max()) for s in sal.values()))
    for p, s in sal.items():
        sf.write(str(nueva / f"{p}.wav"), (s * k).numpy().T, SR, subtype="PCM_24")
    (nueva / "modo.txt").write_text(modo)
    _vaciar(carpeta)
    nueva.rename(carpeta)


def _vaciar(c):
    import shutil
    shutil.rmtree(c, ignore_errors=True)


# ---------- partitura ----------
def _leer(ruta, sr, desde=0.0, hasta=None):
    import librosa
    with sf.SoundFile(str(ruta)) as f:
        a = int(desde * f.samplerate)
        b = f.frames if hasta is None else min(f.frames, int(hasta * f.samplerate))
        if b - a < f.samplerate:
            raise ErrorUsuario("El trozo elegido es demasiado corto.")
        f.seek(a)
        x = f.read(b - a, dtype="float32", always_2d=True).mean(1)
    return x if sr == SR else librosa.resample(x, orig_sr=SR, target_sr=sr)


def _estirar(y, semis):
    """Cambia tono y velocidad a la vez, como un disco: sirve para escuchar lo mismo de otra forma."""
    import librosa
    r = 2 ** (semis / 12)
    return librosa.resample(y, orig_sr=SR * r, target_sr=SR), 1 / r


def transcribir(carpeta, original, guardado, modo, pista, desde, hasta, avisar):
    """Partitura de la canción entera a partir de todas las pistas."""
    import arreglo, notas, ritmo, voz
    from separador import carpeta_zip, conseguir
    reloj = Presupuesto(LIMITE_RAPIDO if modo == "rapido" else None)
    preciso = modo == "preciso"
    try:
        avisar(0, "Buscando el ritmo de la canción")
        p = None
        if guardado.exists():
            p = json.loads(guardado.read_text("utf-8"))
        if not p or "compas" not in p:
            ruta = conseguir("pulso.onnx", lambda f: avisar(0.04 * f, "Descargando el modelo de ritmo"))
            avisar(0.04, "Buscando el ritmo de la canción")
            p = ritmo.pulsos(_leer(original, 22050), ruta)
            guardado.write_text(json.dumps(p), "utf-8")
        R = notas.Rejilla(p["pulsos"])
        pistas = {f.stem: f for f in carpeta.glob("*.wav")}
        # acompañamiento y bajo
        poli = notas.Poli(AQUI / "modelos-incluidos" / "notas.onnx")
        otros = [q for q in pistas if q not in ("vocals", "drums")]
        Q = {}
        for i, q in enumerate(otros):
            avisar(0.1 + 0.2 * i / max(1, len(otros)), "Escuchando los instrumentos")
            Q[q] = poli(_leer(pistas[q], 22050), preciso)
        casillas = {q: notas.en_casillas(R, *v) for q, v in Q.items()}
        acomp = {q: notas.acompanamiento(R, *v) for q, v in casillas.items() if q != "bass"}
        croma, graves = np.zeros((R.n, 12)), np.zeros((R.n, 12))
        for q, (N, _) in casillas.items():
            for m in range(88):
                croma[:, (m + 21) % 12] += N[:, m] * (0.5 if q == "bass" else 1)
                if m < 36:
                    graves[:, (m + 21) % 12] += N[:, m] * (1 if q == "bass" else 0.3)
        # voz
        mel, des = [], 0.0
        quiere = pista if pista in pistas else "vocals" if "vocals" in pistas else None
        if quiere == "vocals":
            nombre = f"GAME-1.0.3-{'large' if preciso else 'medium'}-onnx.zip"
            g = voz.Game(carpeta_zip(nombre, lambda f: avisar(0.3 + 0.05 * f, "Descargando el modelo de canto")))
            y = _leer(pistas["vocals"], SR, desde, hasta)
            a0, a1 = 0.35, 0.95
            lecturas = [(0, 8)] if not preciso else [(0, 16), (-1, 12), (1, 12)]
            fuentes, n = [], len(lecturas) + 1
            for i, (semis, pasos) in enumerate(lecturas):
                z, vel = (y, 1.0) if not semis else _estirar(y, semis)
                l = g.notas(z, pasos, avisar=lambda f, i=i: avisar(a0 + (a1 - a0) * (i + f) / n, "Escuchando la melodía"))
                fuentes.append([[a / vel + desde, b / vel + desde, m - semis] for a, b, m in l])
            curva = None
            if reloj.queda() > 100:
                h, paso, _ = notas.altura(y, SR, avisar=lambda f: avisar(a0 + (a1 - a0) * (n - 1 + f) / n, "Comprobando la afinación"))
                curva = (h, paso)
            alturas = [m for l in fuentes for *_, m in l]
            if curva is not None:
                alturas += list(curva[0][np.isfinite(curva[0])][::10])
            des = notas.afinacion(alturas)
            fuentes = [(0.45 / len(fuentes), [[a, b, m - des] for a, b, m in l]) for l in fuentes]
            for l in fuentes:
                for _, _, m in l[1]:
                    croma[:, int(round(m)) % 12] += 0.02
            tono = notas.tonalidad(croma.sum(0))
            if curva is not None:
                pre = int(desde / curva[1])
                curva = (0.55, np.concatenate([np.full(pre, np.nan), curva[0] - des]), curva[1])
            golpe = notas.golpes(R, np.concatenate([np.zeros(int(desde * SR), np.float32), y]), SR, -0.3)
            mel = [[x["s"], x["d"], x["m"]] for x in notas.decodificar(R, fuentes, curva, tono, golpe)]
        else:
            tono = notas.tonalidad(croma.sum(0))
        avisar(0.96, "Escribiendo la partitura")
        ac = notas.acordes(R, croma, graves, p["compas"], p["fase"], tono)
        tono = notas.relativa(tono, ac)
        baj = notas.bajo(R, *casillas["bass"]) if "bass" in casillas else []
        if quiere and quiere != "vocals":
            mel = [x[:3] for x in baj] if quiere == "bass" else arreglo.linea_principal([acomp[quiere]], R.n)
        orden = [q for q in ("synth", "guitar", "piano", "wind", "strings", "other") if q in acomp]
        principal = arreglo.linea_principal([acomp[q] for q in orden], R.n)
        fin = int(np.ceil(R.u(sf.info(str(original)).duration)))
        mel = arreglo.rellenar(mel, principal, fin, p["compas"])
        if not mel and not baj and not any(acomp.values()):
            raise ErrorUsuario("No encuentro notas claras en esta canción.")
        base = {"melodia": [[*x, 0] for x in mel],
                "facil": arreglo.facil(mel, ac, p["compas"], p["fase"]),
                "completa": arreglo.completa(mel, [acomp[q] for q in orden], baj, ac, fin),
                "acordes": ac, "fase": p["fase"]}
        base = json.loads(json.dumps(base, default=lambda v: v.item()))
        return {"pulsos": p["pulsos"], "bpm": p["bpm"], "compas": p["compas"], "tono": tono, "base": base,
                "afinacion": round(des, 3) if abs(des) > 0.04 else 0, "modo": modo}
    except ErrorDescarga:
        raise ErrorUsuario("No he podido descargar un modelo. Comprueba la conexión a internet y repite.")


# ---------- exportar ----------
def mezclar(rutas_ganancias, destino_wav):
    suma = None
    for ruta, g in rutas_ganancias:
        x, _ = sf.read(str(ruta), dtype="float32", always_2d=True)
        suma = x * g if suma is None else suma + x * g
    pico = float(np.abs(suma).max())
    if pico > 0.98:
        suma *= 0.98 / pico
    sf.write(str(destino_wav), suma, SR, subtype="PCM_24")


def convertir(origen, destino, fmt, calidad):
    codec = {"mp3": ["-c:a", "libmp3lame", "-b:a", calidad + "k"], "wav": ["-c:a", "pcm_s16le"], "flac": ["-c:a", "flac"]}[fmt]
    code, err = ffmpeg("-i", origen, "-map", "0:a:0", "-vn", "-map_metadata", "0", *codec, destino)
    if code:
        raise ErrorUsuario("No tiene sonido." if "matches no streams" in err else "No se puede leer el archivo.")


def a_mp3(wav, mp3):
    code, err = ffmpeg("-i", wav, "-c:a", "libmp3lame", "-b:a", "320k", mp3)
    if code:
        raise ErrorUsuario("No he podido crear el MP3.")
