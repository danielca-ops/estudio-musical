"""Comprueba la instalación y descarga los modelos (unos 2,1 GB, solo la primera vez)."""
import motor
import separador

dev, gpu = motor.dispositivo()
print("Graphics card / Grafica:", gpu or "not found, using the processor (much slower) / no detectada, se usara el procesador (mucho mas lento)")
for i, nombre in enumerate(separador.ARCHIVOS, 1):
    def avisar(f):
        print(f"\r  {i}/{len(separador.ARCHIVOS)} {nombre}  {f:4.0%}", end="", flush=True)
    try:
        if nombre.endswith(".zip"):
            separador.carpeta_zip(nombre, avisar)
        else:
            separador.conseguir(nombre, avisar)
        avisar(1)
        print()
    except (separador.ErrorDescarga, OSError):
        print("\n  Not possible now. The app will retry when it needs it."
              "\n  No se ha podido ahora. La app lo intentara cuando lo necesite.")
print("Check finished / Comprobacion terminada.")
