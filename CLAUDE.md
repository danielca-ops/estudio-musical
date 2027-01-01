# Estudio Musical

App local para Windows: separa una canción en pistas, escribe la partitura y ayuda a practicarla al piano. Servidor Flask en `127.0.0.1:8765` con una página web dentro de una ventana propia (pywebview). El código y los comentarios están en español.

El dueño del proyecto está aprendiendo Git: explica los pasos con palabras sencillas y en español.

## Archivos

| Archivo | Qué hace |
|---|---|
| `app.py` | Servidor, rutas `/api/…`, ventana, idioma guardado y carpetas |
| `motor.py` | Une todo: importar, separar, transcribir y exportar |
| `separador.py` | Descarga los modelos y separa las pistas |
| `roformer.py` | Red BS-RoFormer, solo para usarla |
| `ritmo.py` | Pulso, tempo y compás |
| `voz.py` | Notas cantadas (GAME, en ONNX) |
| `notas.py` | Rejilla, melodía, acompañamiento, bajo, acordes y tonalidad |
| `arreglo.py` | Partitura de piano: melodía, dos manos fácil o canción entera |
| `youtube.py` | Baja el sonido de un vídeo de YouTube |
| `comprobar.py` | Lo usa el instalador: mira la gráfica y descarga los modelos |
| `ventana_windows.py` | Icono y nombre en la barra de tareas |
| `web/app.js` | Interfaz, mezclador, reproducción y editor de notas |
| `web/partitura.js` | Datos de la partitura, MusicXML y MIDI |
| `web/extras.js` | Práctica, YouTube y conversor |
| `web/sinte.js` | Instrumentos y limitador |
| `web/idioma.js` | Traducciones |

Las notas son `{s, d, m, v}`: inicio y duración en semicorcheas, altura MIDI y voz (0 melodía, 1 acompañamiento de la derecha, 2 mano izquierda).

## Ejecutar

- Windows: `instalar.bat` una vez y después `iniciar.bat`. Necesita Python 3.11 y se instala en `entorno/`.
- Sin ventana, para desarrollar: `python app.py --servidor` y abrir `http://127.0.0.1:8765`.
- Los modelos (unos 2,1 GB) se descargan en `modelos/`. Separar sin una gráfica NVIDIA es muy lento.
- No hay pruebas automáticas. Después de un cambio, recorre a mano la parte afectada y pasa `node --check` a los `.js` que toques.

## Reglas

- **Nunca subas** `canciones/`, `modelos/`, `entorno/`, `enlaces.json` ni `ajustes.json`. El repositorio es público.
- YouTube: la pestaña Convertir guarda el sonido de un vídeo público (`youtube.py`, con yt-dlp). No añadas cuentas, cookies ni nada que se salte DRM, pagos o restricciones de acceso, ni descargas de otros servicios de streaming.
- Los `.bat` y `.ps1` van en ASCII y con finales de línea CRLF.
- El servidor solo escucha en `127.0.0.1` y rechaza peticiones de otras páginas: no lo cambies.
- Si añades un modelo, una muestra o una librería, apúntalo en `LICENCIAS.txt`.

## Textos e idiomas

- El texto en español es la clave. En JavaScript se usa `T('texto', datos…)` y su inglés va en `EN`, en `web/idioma.js`.
- Los mensajes de Python para el usuario (`ErrorUsuario`, `avisar`) también necesitan su inglés en ese diccionario.
- Idioma nuevo: diccionario y `DICCIONARIOS` en `web/idioma.js`, opción en el selector de `web/index.html`, e `IDIOMAS` y `NOMBRES` en `app.py`. Si falta en `NOMBRES`, exportar pistas da error.

## Versiones

- Una rama por cambio y pull request hacia `main`.
- Apunta cada novedad en `CHANGELOG.md`, en inglés y en español.
- Número: arreglo `3.0.1`, novedad `3.1.0`, cambio grande `4.0.0`. La etiqueta (`v3.0.0`) se pone en `main` cuando ya está probada.
- `VERSION`, en `app.py`, es un número interno para detectar que sigue abierta una versión vieja: súbelo en cada versión publicada.

## Sin comprobar todavía

La versión 3 se ha probado en Linux y con procesador. Falta comprobar en un Windows real:

- el instalador y la actualización desde la 2.1;
- la separación con una gráfica NVIDIA (CUDA y precisión mixta) y si la calidad rápida baja de 5 minutos;
- el icono al anclar la app a la barra de tareas;
- la exactitud con canciones reales: las medidas se hicieron con voces sintéticas.
