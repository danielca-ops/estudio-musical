"""Baja el sonido de un vídeo público de YouTube con yt-dlp, sin cuenta ni cookies."""
import re
from motor import ErrorUsuario

MAX_BYTES = 2 << 30


class _Callado:
    """yt-dlp escribiría en la consola; los errores ya llegan como excepción."""
    def debug(self, _): pass
    info = warning = error = debug


def _motivo(e):
    t = str(e).lower()
    if "not a bot" in t or "429" in t:
        return "YouTube ha frenado las descargas desde tu conexión. Espera un rato y prueba otra vez."
    if "sign in" in t or "members" in t or "drm" in t or "payment" in t or "purchase" in t:
        return "YouTube no deja usar este vídeo sin iniciar sesión o sin pagar, así que no se puede convertir."
    if "private video" in t or "video unavailable" in t or "has been removed" in t:
        return "Ese vídeo no existe o es privado."
    return ("No he podido descargar ese vídeo. Comprueba tu conexión a internet. "
            "Si pasa con todos, abre instalar.bat otra vez para actualizar la app.")


def bajar(vid, carpeta, avisar):
    """Deja el sonido en «carpeta» y devuelve (archivo, título)."""
    if not re.fullmatch(r"[A-Za-z0-9_-]{11}", vid):
        raise ErrorUsuario("Ese enlace no es válido.")
    try:
        import yt_dlp
    except ImportError:
        raise ErrorUsuario("Falta una librería. Abre instalar.bat otra vez para instalarla.")

    def paso(d):
        if d.get("downloaded_bytes", 0) > MAX_BYTES:
            raise ErrorUsuario("El archivo pasa de 2 GB.")
        total = d.get("total_bytes") or d.get("total_bytes_estimate")
        avisar(min(d.get("downloaded_bytes", 0) / total, 1) * .9 if total else 0, "Descargando el archivo")

    opciones = {
        "format": "bestaudio/best", "outtmpl": str(carpeta / "audio.%(ext)s"), "noplaylist": True,
        "logger": _Callado(), "noprogress": True, "progress_hooks": [paso], "fixup": "never",
        "cachedir": False, "socket_timeout": 20, "retries": 3,
    }
    avisar(0, "Conectando")
    try:
        with yt_dlp.YoutubeDL(opciones) as y:
            info = y.extract_info(f"https://www.youtube.com/watch?v={vid}", download=False)
            if info.get("live_status") in ("is_live", "is_upcoming", "post_live"):
                raise ErrorUsuario("Es un directo. Espera a que termine y se publique.")
            y.process_info(info)
    except yt_dlp.utils.YoutubeDLError as e:
        print("YouTube:", e)
        raise ErrorUsuario(_motivo(e))
    archivo = next((p for p in carpeta.glob("audio.*") if p.suffix not in (".part", ".ytdl")), None)
    if not archivo:
        raise ErrorUsuario(_motivo(""))
    return archivo, info.get("title") or vid
