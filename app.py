"""Estudio Musical: servidor local. Solo escucha en este ordenador (127.0.0.1)."""
import json, logging, os, re, shutil, subprocess, sys, threading, time, traceback, uuid, webbrowser, zipfile
from pathlib import Path
from urllib.parse import unquote, urlparse
import requests
from flask import Flask, Response, abort, jsonify, request, send_file, send_from_directory
import motor
import youtube
from motor import ErrorUsuario

AQUI = Path(__file__).resolve().parent
CANCIONES = AQUI / "canciones"
CANCIONES.mkdir(exist_ok=True)
PUERTO = 8765
MAX_MIN = 20
VERSION = 5
ENLACES = AQUI / "enlaces.json"
AJUSTES = AQUI / "ajustes.json"
IDIOMAS = ("en", "es")  # el primero es el predeterminado
ventana = None
PISTAS = {"original", "vocals", "drums", "bass", "guitar", "piano", "strings", "synth", "wind", "other"}

app = Flask(__name__, static_folder=None)
trabajos, cerrojo = {}, threading.Lock()


@app.before_request
def solo_local():
    # evita que otra página web abierta en el navegador use la app
    host = request.host.split(":")[0]
    if host not in ("127.0.0.1", "localhost"):
        abort(403)
    origen = request.headers.get("Origin")
    if origen and origen != f"http://{request.host}":
        abort(403)


@app.errorhandler(ErrorUsuario)
def error_usuario(e):
    return jsonify(error=str(e)), 400


@app.errorhandler(500)
def error_500(e):
    return jsonify(error="Algo ha fallado. El detalle está en registro.txt."), 500


def carpeta(cid):
    if not re.fullmatch(r"[0-9a-f]{12}", cid) or not (CANCIONES / cid / "meta.json").exists():
        abort(404)
    return CANCIONES / cid


def leer(p, defecto=None):
    try:
        return json.loads(p.read_text("utf-8"))
    except (OSError, ValueError):
        return defecto


def escribir(p, datos):
    t = p.with_suffix(".tmp")
    t.write_text(json.dumps(datos, ensure_ascii=False), "utf-8")
    t.replace(p)


def ficha(c):
    m = leer(c / "meta.json", {})
    m["pistas"] = [p.stem for p in sorted((c / "pistas").glob("*.wav"))] if (c / "pistas").exists() else []
    m["partitura"] = (c / "partitura.json").exists()
    return m


def ruta_pista(c, pista):
    if pista not in PISTAS:
        abort(404)
    r = c / "original.wav" if pista == "original" else c / "pistas" / f"{pista}.wav"
    if not r.exists():
        abort(404)
    return r


def lanzar(fn):
    tid = uuid.uuid4().hex[:12]
    t = trabajos[tid] = {"estado": "en marcha", "progreso": 0, "mensaje": "Preparando"}
    inicio = time.monotonic()

    def avisar(p, msg=None):
        t["progreso"] = round(float(p), 3)
        va = time.monotonic() - inicio
        t["quedan"] = round(va * (1 - p) / p) if p > 0.08 and va > 15 and "Descargando" not in t["mensaje"] else None
        if msg:
            t["mensaje"] = msg

    def correr():
        try:
            t["resultado"] = fn(avisar)
            t["estado"] = "hecho"
        except ErrorUsuario as e:
            t.update(estado="error", error=str(e))
        except Exception as e:
            traceback.print_exc()
            t.update(estado="error", error=f"Ha fallado: {type(e).__name__}. El detalle está en registro.txt.")
    threading.Thread(target=correr, daemon=True).start()
    return jsonify(trabajo=tid)


@app.get("/")
def inicio():
    html = (AQUI / "web" / "index.html").read_text("utf-8").replace('<html lang="en">', f'<html lang="{idioma()}">', 1)
    return Response(html, mimetype="text/html", headers={"Cache-Control": "no-store"})


def idioma():
    i = (leer(AJUSTES) or {}).get("idioma")
    return i if i in IDIOMAS else IDIOMAS[0]


@app.put("/api/ajustes")
def ajustes():
    i = request.get_json().get("idioma")
    if i not in IDIOMAS:
        abort(400)
    escribir(AJUSTES, {"idioma": i})
    return jsonify(ok=True)


@app.get("/web/<path:f>")
def estaticos(f):
    return send_from_directory(AQUI / "web", f, max_age=0)


@app.get("/api/estado")
def estado():
    dev, gpu = motor.dispositivo()
    return jsonify(app="estudio-musical", version=VERSION, dispositivo=dev, gpu=gpu)


@app.get("/api/canciones")
def lista():
    fichas = [ficha(p.parent) for p in CANCIONES.glob("*/meta.json")]
    return jsonify(sorted(fichas, key=lambda m: -m.get("fecha", 0)))


def nueva_cancion(nombre, llenar):
    """Crea una canción. «llenar» recibe la ruta donde tiene que dejar el archivo original."""
    cid = uuid.uuid4().hex[:12]
    c = CANCIONES / cid
    c.mkdir()
    subida = c / ("subida" + re.sub(r"[^.\w]", "", Path(nombre).suffix)[:8])
    try:
        llenar(subida)
        dur = motor.a_wav(subida, c / "original.wav")
        if dur > MAX_MIN * 60:
            raise ErrorUsuario(f"Dura más de {MAX_MIN} minutos. Recórtalo antes de importarlo.")
        subida.unlink()
        escribir(c / "meta.json", {"id": cid, "titulo": Path(nombre).stem or "Canción",
                                   "duracion": dur, "fecha": time.time()})
    except BaseException:
        shutil.rmtree(c, ignore_errors=True)
        raise
    return ficha(c)


def recibir(destino):
    with open(destino, "wb") as f:
        shutil.copyfileobj(request.stream, f, 1 << 20)


@app.post("/api/canciones")
def importar():
    return jsonify(nueva_cancion(Path(request.args.get("nombre", "cancion")).name, recibir))


AUDIO = {".mp3", ".wav", ".flac", ".m4a", ".ogg", ".opus", ".aac", ".mp4", ".webm", ".mov", ".mkv"}
VIDEO_WEB = ("youtube.com", "youtu.be", "googlevideo.com", "youtube-nocookie.com")


def es_youtube(host):
    return any(host == d or host.endswith("." + d) for d in VIDEO_WEB)


@app.post("/api/enlace-directo")
def enlace_directo():
    url = str(request.get_json().get("url", "")).strip()
    u = urlparse(url)
    if u.scheme not in ("http", "https") or not u.hostname:
        raise ErrorUsuario("Pega un enlace completo, que empiece por https://")
    if es_youtube(u.hostname):
        raise ErrorUsuario("Para guardar el sonido de un vídeo de YouTube, usa la pestaña Convertir.")

    def tarea(avisar):
        avisar(0, "Conectando")
        try:
            with requests.get(url, stream=True, timeout=20, headers={"User-Agent": "EstudioMusical/2"}) as r:
                r.raise_for_status()
                final = urlparse(r.url)
                tipo = r.headers.get("Content-Type", "").split(";")[0].lower()
                nombre = Path(unquote(final.path)).name or "cancion"
                if es_youtube(final.hostname or "") or not (
                        tipo.startswith(("audio/", "video/")) or
                        (tipo in ("", "application/octet-stream", "binary/octet-stream", "application/ogg")
                         and Path(nombre).suffix.lower() in AUDIO)):
                    raise ErrorUsuario("Ese enlace lleva a una página, no a un archivo de audio o vídeo. "
                                       "Usa el enlace de descarga directa.")
                total = int(r.headers.get("Content-Length") or 0)

                def llenar(destino):
                    n = 0
                    with open(destino, "wb") as f:
                        for trozo in r.iter_content(1 << 18):
                            n += len(trozo)
                            if n > 2 << 30:
                                raise ErrorUsuario("El archivo pasa de 2 GB.")
                            f.write(trozo)
                            avisar(n / total if total else 0, "Descargando el archivo")
                return nueva_cancion(nombre, llenar)
        except requests.RequestException:
            raise ErrorUsuario("No he podido descargar ese enlace. Comprueba que funciona y que tienes internet.")
    return lanzar(tarea)


# ---------- archivos que la app entrega ----------
def carpeta_salida():
    d = None
    if os.name == "nt":
        try:  # carpeta Descargas real, aunque se haya movido de sitio
            import winreg
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                                r"Software\Microsoft\Windows\CurrentVersion\Explorer\User Shell Folders") as k:
                d = Path(os.path.expandvars(winreg.QueryValueEx(k, "{374DE290-123F-4565-9164-39C4925E467B}")[0]))
        except OSError:
            pass
    d = (d or Path.home() / "Downloads") / "Estudio Musical"
    d.mkdir(parents=True, exist_ok=True)
    return d


def ruta_libre(nombre):
    limpio = re.sub(r'[\\/:*?"<>|\x00-\x1f]', "", nombre).strip(" .") or "archivo"
    p = Path(limpio)
    base, ext, d, n = p.stem[:120], p.suffix, carpeta_salida(), 1
    r = d / f"{base}{ext}"
    while r.exists():
        n += 1
        r = d / f"{base} ({n}){ext}"
    return r


@app.post("/api/guardar")
def guardar():
    r = ruta_libre(request.args.get("nombre", "archivo"))
    recibir(r)
    return jsonify(archivo=r.name)


@app.post("/api/abrir-carpeta")
def abrir_carpeta():
    d = carpeta_salida()
    if os.name == "nt":
        os.startfile(d)
    return jsonify(carpeta=str(d))


@app.post("/api/convertir")
def convertir():
    nombre = Path(request.args.get("nombre", "audio")).name
    fmt = request.args.get("formato")
    calidad = request.args.get("calidad", "320")
    if fmt not in ("mp3", "wav", "flac") or calidad not in ("320", "192", "128"):
        abort(400)
    tmp = CANCIONES / f"tmp-{uuid.uuid4().hex}"
    salida = tmp.with_suffix("." + fmt)
    try:
        recibir(tmp)
        motor.convertir(tmp, salida, fmt, calidad)
        final = ruta_libre(f"{Path(nombre).stem}.{fmt}")
        shutil.move(salida, final)
    finally:
        tmp.unlink(missing_ok=True)
        salida.unlink(missing_ok=True)
    return jsonify(archivo=final.name)


@app.post("/api/convertir-youtube")
def convertir_youtube():
    d = request.get_json()
    vid, fmt, calidad = str(d.get("id", "")), d.get("formato"), d.get("calidad")
    if fmt not in ("mp3", "wav", "flac") or calidad not in ("320", "192", "128"):
        abort(400)

    def tarea(avisar):
        tmp = CANCIONES / f"tmp-{uuid.uuid4().hex}"
        tmp.mkdir()
        try:
            archivo, titulo = youtube.bajar(vid, tmp, avisar)
            avisar(.92, "Convirtiendo…")
            salida = tmp / f"salida.{fmt}"
            motor.convertir(archivo, salida, fmt, calidad)
            final = ruta_libre(f"{titulo}.{fmt}")
            shutil.move(salida, final)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
        return {"archivo": final.name}
    return lanzar(tarea)


@app.route("/api/enlaces", methods=["GET", "PUT"])
def enlaces():
    if request.method == "PUT":
        escribir(ENLACES, request.get_json())
        return jsonify(ok=True)
    return jsonify(leer(ENLACES, []))


@app.post("/api/enfocar")
def enfocar():
    if ventana:
        ventana.restore()
        ventana.show()
    return jsonify(ventana=bool(ventana))


@app.delete("/api/canciones/<cid>")
def borrar(cid):
    shutil.rmtree(carpeta(cid))
    return jsonify(ok=True)


@app.get("/api/canciones/<cid>/audio/<pista>")
def audio(cid, pista):
    return send_file(ruta_pista(carpeta(cid), pista), mimetype="audio/wav", conditional=True, max_age=0)


@app.post("/api/canciones/<cid>/separar")
def separar(cid):
    c = carpeta(cid)
    modo = request.get_json().get("modo")
    if modo not in motor.MODOS:
        abort(400)

    def tarea(avisar):
        motor.separar(c / "original.wav", c / "pistas", modo, avisar)
        return ficha(c)
    return lanzar(tarea)


@app.post("/api/canciones/<cid>/transcribir")
def transcribir(cid):
    c = carpeta(cid)
    d = request.get_json()
    modo = d.get("modo")
    if modo not in motor.MODOS:
        abort(400)
    if not (c / "pistas").exists():
        raise ErrorUsuario("Primero separa las pistas: la partitura se hace con todas ellas.")
    desde = max(0.0, float(d.get("desde") or 0))
    hasta = float(d["hasta"]) if d.get("hasta") else None
    return lanzar(lambda avisar: motor.transcribir(c / "pistas", c / "original.wav", c / "pulso.json", modo,
                                                   d.get("pista", "auto"), desde, hasta, avisar))


@app.route("/api/canciones/<cid>/partitura", methods=["GET", "PUT"])
def partitura(cid):
    f = carpeta(cid) / "partitura.json"
    if request.method == "PUT":
        escribir(f, request.get_json())
        return jsonify(ok=True)
    return jsonify(leer(f))


@app.get("/api/trabajos/<tid>")
def trabajo(tid):
    if tid not in trabajos:
        abort(404)
    return jsonify(trabajos[tid])


@app.post("/api/canciones/<cid>/exportar")
def exportar(cid):
    c = carpeta(cid)
    d = request.get_json()
    fmt = "wav" if d.get("formato") == "wav" else "mp3"
    sal = c / "exportar"
    nombres = NOMBRES[idioma()]
    with cerrojo:
        shutil.rmtree(sal, ignore_errors=True)
        sal.mkdir()
        gan = [(p, min(2.0, max(0.0, float(g)))) for p, g in d["ganancias"].items()]
        if d.get("sueltas"):
            final = sal / "pistas.zip"
            with zipfile.ZipFile(final, "w", zipfile.ZIP_STORED) as z:
                for p, _ in gan:
                    r = ruta_pista(c, p)
                    if fmt == "mp3":
                        motor.a_mp3(r, sal / f"{p}.mp3")
                        r = sal / f"{p}.mp3"
                    z.write(r, f"{nombres.get(p, p)}.{fmt}")
        else:
            gan = [(ruta_pista(c, p), g) for p, g in gan if g > 0]
            if not gan:
                raise ErrorUsuario("Todas las pistas están en silencio.")
            final = sal / "mezcla.wav"
            motor.mezclar(gan, final)
            if fmt == "mp3":
                motor.a_mp3(final, sal / "mezcla.mp3")
                final = sal / "mezcla.mp3"
        r = ruta_libre(f"{leer(c / 'meta.json')['titulo']} {nombres['pistas' if d.get('sueltas') else 'mezcla']}{final.suffix}")
        shutil.move(final, r)
        shutil.rmtree(sal, ignore_errors=True)
    return jsonify(archivo=r.name)


NOMBRES = {"es": {"vocals": "voz", "drums": "bateria", "bass": "bajo", "guitar": "guitarra",
                  "strings": "cuerdas", "synth": "sintes", "wind": "viento", "other": "resto",
                  "pistas": "pistas", "mezcla": "mezcla"},
           "en": {"pistas": "stems", "mezcla": "mix"}}  # las pistas ya tienen nombre en inglés


def mensaje(en, es):
    texto = es if idioma() == "es" else en
    if os.name == "nt":
        import ctypes
        ctypes.windll.user32.MessageBoxW(0, texto, "Estudio Musical", 0x40)
    else:
        print(texto)


def buscar_edge():
    for v in ("ProgramFiles(x86)", "ProgramFiles", "LOCALAPPDATA"):
        p = Path(os.environ.get(v, "")) / "Microsoft/Edge/Application/msedge.exe"
        if os.environ.get(v) and p.exists():
            return p


def abrir_ventana(url):
    """Ventana propia. Si algo falla, usa Edge sin barras y, en último caso, el navegador."""
    global ventana
    try:
        import webview
        if os.name == "nt":
            import ventana_windows
            ventana_windows.identificar_proceso()
        ventana = webview.create_window("Estudio Musical", url, width=1360, height=880, min_size=(900, 640),
                                        background_color="#cfd2c8")
        if os.name == "nt":
            def al_mostrar(*_):
                try:
                    ventana_windows.identificar_ventana(ventana.native.Handle.ToInt64())
                except Exception:  # solo afecta al icono: la app sigue
                    traceback.print_exc()
            ventana.events.shown += al_mostrar
        webview.start(gui="edgechromium" if os.name == "nt" else None, icon=str(AQUI / "icono.ico"),
                      private_mode=False, storage_path=str(AQUI / "ventana"))
        return
    except Exception:
        traceback.print_exc()
        ventana = None
    edge = buscar_edge()
    if edge:
        subprocess.run([str(edge), f"--app={url}", f"--user-data-dir={AQUI / 'ventana-edge'}", "--no-first-run"])
        return
    webbrowser.open(url)
    threading.Event().wait()


def main():
    url = f"http://127.0.0.1:{PUERTO}"
    if sys.stdout is None or sys.stderr is None:  # sin ventana negra: los mensajes van a un archivo
        sys.stdout = sys.stderr = open(AQUI / "registro.txt", "w", encoding="utf-8", buffering=1)
    local = requests.Session()
    local.trust_env = False  # no pasar por el proxy del sistema
    try:
        e = local.get(url + "/api/estado", timeout=10).json()
        if e.get("version") != VERSION:
            mensaje("The previous version is still open. Close its window and open the app again.",
                    "La versión anterior sigue abierta. Cierra su ventana y vuelve a abrir la app.")
        elif not local.post(url + "/api/enfocar", timeout=5).json()["ventana"]:
            webbrowser.open(url)
        return
    except requests.ConnectionError:
        pass
    except Exception:
        mensaje(f"Another program is using port {PUERTO}. Close it or restart the PC and try again.",
                f"Otro programa está usando el puerto {PUERTO}. Ciérralo o reinicia el PC y vuelve a probar.")
        return
    for resto in CANCIONES.glob("tmp-*"):
        resto.unlink(missing_ok=True)
    logging.getLogger("waitress.queue").setLevel(logging.ERROR)
    from waitress import create_server
    servidor = create_server(app, host="127.0.0.1", port=PUERTO, threads=8, max_request_body_size=8 << 30)
    if "--servidor" in sys.argv or "--navegador" in sys.argv:
        print(f"\n  Estudio Musical: {url}\n  Keep this window open. Close it to exit."
              "\n  Deja esta ventana abierta. Para salir, ciérrala.\n")
        if "--navegador" in sys.argv:
            threading.Timer(1, webbrowser.open, [url]).start()
        servidor.run()
        return
    threading.Thread(target=servidor.run, daemon=True).start()
    abrir_ventana(url)
    os._exit(0)


if __name__ == "__main__":
    main()
