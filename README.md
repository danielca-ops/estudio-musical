# Estudio Musical

[English](#english) · [Español](#español)

## English

Windows app that splits a song into stems, writes the sheet music for its melody and helps you practice it on piano. Everything is processed on your PC.

The app is in English by default. To use it in Spanish, change **Language** at the bottom left.

![Practice mode, with notes falling towards the keys](docs/en/practice.png)

### What it does

- **Stems:** splits vocals, drums, bass, guitar, piano, strings, synths and wind, with a volume control for each one.
- **Sheet music:** uses every stem. Choose melody only, two hands (easy) or the whole song, with chord names. You can correct it and save it as PDF, MIDI or MusicXML.
- **Practice:** notes fall towards their key, and the app can wait until you play each one. Play one hand while the app plays the other.
- **Sound and recording:** recorded instruments and two synthesizers.
- **YouTube:** plays videos above the piano.
- **Convert:** turns several files, or the sound of a YouTube video, into MP3, WAV or FLAC.

### Install

You need Windows 11, about 10 GB of free space and an internet connection. An NVIDIA graphics card is strongly recommended: without one, splitting a song can take far longer than 5 minutes.

1. On this page, click **Code > Download ZIP** and extract the whole file into a short path, such as `C:\EstudioMusical`.
2. Open `instalar.bat`. If Windows shows a blue warning, click **More info > Run anyway**.
3. If Python 3.11 is missing, the installer adds it and asks you to open `instalar.bat` again.
4. Open **Estudio Musical** from your desktop.

To update, close the app, copy the new files over the old ones and open `instalar.bat` again. Your songs are kept.

### How to use it

#### 1. Split the song

Import an MP3, an MP4 or another audio or video file, choose the **Quality** and click **Split into stems**. **Fast** aims to finish within 5 minutes with an NVIDIA card. **Accurate** listens to the song several times and has no time limit. **M** mutes a stem and **S** plays only that one. You can then export the mix or each stem.

![Separated stems with their controls](docs/en/stems.png)

#### 2. Create the sheet music

In **Sheet music**, click **Create sheet music** and choose **Melody only**, **Two hands, easy** or **Whole song**. If the notes last twice or half as long as they should, use **÷2** or **×2** next to the tempo. Below the score there is an editor for correcting notes.

![Sheet music for the melody](docs/en/sheet-music.png)

#### 3. Practice

In **Practice**, press play. With **Wait for me to play each note**, the melody stops until you hit the right key. You play with the mouse or the computer keyboard.

The bar at the top, the 5-second buttons and the ← and → keys move through the song. **Sheet music** and **Practice** share the same position.

#### 4. Play and record

In **Sound and recording** you choose the sound, record with a metronome and turn your recording into sheet music.

![Sounds, controls and recording](docs/en/sound.png)

Everything you export goes to **Downloads > Estudio Musical**. PDFs are saved from the print window.

### If something goes wrong

- **The window doesn't open:** try `abrir_en_navegador.bat`, which opens the app in your browser, and check `registro.txt`.
- **Splitting is slow:** the name of your graphics card should appear at the bottom left. If it doesn't, update its driver, delete the `entorno` folder and open `instalar.bat`.
- **The taskbar icon is not the app's icon:** unpin it, open `instalar.bat`, open the app from the desktop and pin it again.

There is more help in [INSTRUCTIONS.txt](INSTRUCTIONS.txt).

### Limits

- The sheet music is approximate and usually needs some corrections, above all in rap, overlapping voices and very dense songs.
- Triplets are rounded to eighth or sixteenth notes.
- Use songs you made, bought or that have a free license.

### Built with

[Music-Source-Separation-Training](https://github.com/ZFTurbo/Music-Source-Separation-Training), [GAME](https://github.com/openvpi/GAME), [Basic Pitch](https://github.com/spotify/basic-pitch), [Beat This!](https://github.com/CPJKU/beat_this), [librosa](https://librosa.org), [FFmpeg](https://ffmpeg.org), [OpenSheetMusicDisplay](https://opensheetmusicdisplay.org) and [pywebview](https://pywebview.flowrl.com).

---

## Español

App para Windows que separa una canción en pistas, escribe la partitura de la melodía y te ayuda a practicarla al piano. Todo se procesa en tu PC.

La app viene en inglés. Para usarla en español, cambia **Language** a **Español**, abajo a la izquierda.

![Modo práctica, con las notas cayendo hacia las teclas](docs/es/practicar.png)

### Qué hace

- **Pistas:** separa voz, batería, bajo, guitarra, piano, cuerdas, sintes y viento, con volumen para cada una.
- **Partitura:** usa todas las pistas. Elige solo la melodía, dos manos (fácil) o la canción entera, con los acordes. Se puede corregir y guardar en PDF, MIDI o MusicXML.
- **Practicar:** las notas caen hacia su tecla y la app puede esperar a que toques cada una. Tocas una mano y la app toca la otra.
- **Sonido y grabación:** instrumentos grabados y dos sintetizadores.
- **YouTube:** reproduce vídeos encima del piano.
- **Convertir:** pasa varios archivos, o el sonido de un vídeo de YouTube, a MP3, WAV o FLAC.

### Instalar

Necesitas Windows 11, unos 10 GB libres e internet. Es muy recomendable una gráfica NVIDIA: sin ella, separar una canción puede tardar bastante más de 5 minutos.

1. En esta página, pulsa **Code > Download ZIP** y extráelo entero en una carpeta corta, como `C:\EstudioMusical`.
2. Abre `instalar.bat`. Si Windows muestra un aviso azul, pulsa **Más información > Ejecutar de todas formas**.
3. Si falta Python 3.11, lo instala y te pide abrir `instalar.bat` otra vez.
4. Abre **Estudio Musical** desde el escritorio.

Para actualizar, cierra la app, copia los archivos nuevos encima de los antiguos y abre `instalar.bat` otra vez. Tus canciones se conservan.

### Cómo se usa

#### 1. Separa las pistas

Importa un MP3, un MP4 u otro archivo de audio o vídeo, elige la **Calidad** y pulsa **Separar pistas**. La **rápida** está pensada para acabar en menos de 5 minutos con una gráfica NVIDIA. La **precisa** escucha la canción varias veces y no tiene límite de tiempo. Con **M** silencias una pista y con **S** oyes solo esa. Después puedes exportar la mezcla o cada pista.

![Pistas separadas con sus controles](docs/es/pistas.png)

#### 2. Crea la partitura

En **Partitura**, pulsa **Crear partitura** y elige **Solo melodía**, **Dos manos, fácil** o **Canción entera**. Si las notas duran el doble o la mitad, usa **÷2** o **×2** en el tempo. Debajo de la partitura hay un editor para corregir notas.

![Partitura de la melodía](docs/es/partitura.png)

#### 3. Practica

En **Practicar**, pulsa reproducir. Con **Esperar a que toque cada nota**, la melodía se para hasta que aciertas la tecla. Se toca con el ratón o con el teclado del PC.

La barra de arriba, los botones de 5 segundos y las teclas ← y → mueven la canción. **Partitura** y **Practicar** comparten la posición.

#### 4. Toca y graba

En **Sonido y grabación** eliges el sonido, grabas con metrónomo y pasas lo grabado a partitura.

![Sonidos, mandos y grabación](docs/es/sonido.png)

Todo lo que exportas va a **Descargas > Estudio Musical**. El PDF se guarda desde la ventana de imprimir.

### Si algo falla

- **No se abre la ventana:** prueba `abrir_en_navegador.bat` y mira `registro.txt`.
- **La separación va lenta:** abajo a la izquierda debe aparecer el nombre de tu gráfica. Si no aparece, actualiza su controlador, borra la carpeta `entorno` y abre `instalar.bat`.
- **El icono de la barra de tareas no es el de la app:** desánclala, abre `instalar.bat`, abre la app desde el escritorio y ánclala otra vez.

Hay más ayuda en [LEEME.txt](LEEME.txt).

### Límites

- La partitura es aproximada y suele necesitar retoques, sobre todo en rap, voces superpuestas y canciones muy cargadas.
- Los tresillos se ajustan a corcheas o semicorcheas.
- Usa canciones tuyas, compradas o con licencia libre.

### Hecho con

[Music-Source-Separation-Training](https://github.com/ZFTurbo/Music-Source-Separation-Training), [GAME](https://github.com/openvpi/GAME), [Basic Pitch](https://github.com/spotify/basic-pitch), [Beat This!](https://github.com/CPJKU/beat_this), [librosa](https://librosa.org), [FFmpeg](https://ffmpeg.org), [OpenSheetMusicDisplay](https://opensheetmusicdisplay.org) y [pywebview](https://pywebview.flowrl.com).
