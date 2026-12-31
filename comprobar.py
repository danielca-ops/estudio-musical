"""Comprueba la instalación y descarga los modelos de separación."""
import motor

dev, gpu = motor.dispositivo()
print("Grafica:", gpu or "no detectada, se usara el procesador (mas lento)")
for m in ("htdemucs_6s", "htdemucs_ft"):
    print("Descargando modelo", m, "...")
    try:
        motor.cargar_modelo(m)
    except motor.ErrorUsuario:
        print("  No se ha podido ahora. La app lo intentara al separar la primera cancion.")
print("Comprobacion terminada.")
