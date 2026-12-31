"""Comprueba la instalación y descarga los modelos de separación."""
import motor

dev, gpu = motor.dispositivo()
print("Graphics card / Grafica:", gpu or "not found, using the processor (slower) / no detectada, se usara el procesador")
for m in ("htdemucs_6s", "htdemucs_ft"):
    print("Downloading model / Descargando modelo", m, "...")
    try:
        motor.cargar_modelo(m)
    except motor.ErrorUsuario:
        print("  Not possible now. The app will retry with your first song."
              "\n  No se ha podido ahora. La app lo intentara con tu primera cancion.")
print("Check finished / Comprobacion terminada.")
