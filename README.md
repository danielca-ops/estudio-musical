# Estudio Musical

App para Windows que separa una canción en pistas, escribe la partitura de la melodía y te ayuda a practicarla al piano. Todo se procesa en tu PC.

![Modo práctica, con las notas cayendo hacia las teclas](docs/practicar.png)

## Qué hace

- **Pistas:** separa voz, batería, bajo, guitarra, piano y resto, con volumen para cada una.
- **Partitura:** saca la melodía para la mano derecha. Se puede corregir y guardar en PDF, MIDI o MusicXML.
- **Practicar:** las notas caen hacia su tecla y la app puede esperar a que toques cada una.
- **Sonido y grabación:** piano y sintetizador con seis sonidos.
- **YouTube:** reproduce vídeos encima del piano, sin descargarlos.
- **Convertir:** pasa varios archivos a MP3, WAV o FLAC.

## Instalar

Necesitas Windows 11, unos 8 GB libres e internet. Una gráfica NVIDIA acelera mucho la separación, pero no es obligatoria.

1. En esta página, pulsa **Code > Download ZIP** y extráelo entero en una carpeta corta, como `C:\EstudioMusical`.
2. Abre `instalar.bat`. Si Windows muestra un aviso azul, pulsa **Más información > Ejecutar de todas formas**.
3. Si falta Python 3.11, lo instala y te pide abrir `instalar.bat` otra vez.
4. Abre **Estudio Musical** desde el escritorio.

Para actualizar, cierra la app, copia los archivos nuevos encima de los antiguos y abre `instalar.bat` otra vez. Tus canciones se conservan.

## Cómo se usa

### 1. Separa las pistas

Importa un MP3, un MP4 u otro archivo de audio o vídeo y pulsa **Separar pistas**. Con **M** silencias una pista y con **S** oyes solo esa. Después puedes exportar la mezcla o cada pista.

![Pistas separadas con sus controles](docs/pistas.png)

### 2. Crea la partitura

En **Partitura**, elige la voz y pulsa **Crear partitura**. Si las notas duran el doble o la mitad, usa **÷2** o **×2** en el tempo. Debajo de la partitura hay un editor para corregir notas.

![Partitura de la melodía](docs/partitura.png)

### 3. Practica

En **Practicar**, pulsa reproducir. Con **Esperar a que toque cada nota**, la melodía se para hasta que aciertas la tecla. Se toca con el ratón o con el teclado del PC.

### 4. Toca y graba

En **Sonido y grabación** eliges el sonido, grabas con metrónomo y pasas lo grabado a partitura.

![Sonidos, mandos y grabación](docs/sonido.png)

Todo lo que exportas va a **Descargas > Estudio Musical**.

## Si algo falla

- **No se abre la ventana:** prueba `abrir_en_navegador.bat` y mira `registro.txt`.
- **La separación va lenta:** abajo a la izquierda debe aparecer el nombre de tu gráfica. Si no aparece, actualiza su controlador, borra la carpeta `entorno` y abre `instalar.bat`.
- **El icono de la barra de tareas no es el de la app:** desánclala, abre `instalar.bat`, abre la app desde el escritorio y ánclala otra vez.

Hay más ayuda en [LEEME.txt](LEEME.txt).

## Límites

- La partitura es aproximada: funciona mejor con una voz clara y suele necesitar retoques.
- Los tresillos se ajustan a corcheas o semicorcheas.
- Usa canciones tuyas, compradas o con licencia libre.

## Hecho con

[Demucs](https://github.com/facebookresearch/demucs), [librosa](https://librosa.org), [FFmpeg](https://ffmpeg.org), [OpenSheetMusicDisplay](https://opensheetmusicdisplay.org) y [pywebview](https://pywebview.flowrl.com).
