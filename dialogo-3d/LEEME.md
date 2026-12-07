# Diálogos 3D low-poly (formato reel)

Videos verticales de 30–60 s con dos personajes 3D low-poly que conversan: una persona y su asistente de IA.
Usan voces de ElevenLabs, un corte de cámara por frase, boca sincronizada con la voz, subtítulos y tarjetas de interfaz.

## Hacer un episodio nuevo

1. Edita `guion.json`:
   - **`lineas`**: cada frase con `quien` (`persona` o `ia`), `texto` y `plano`.
   - **Planos:** `amplio`, `persona`, `persona_cerca`, `ia`, `ia_cerca` o `inserto:<id>`. Con `inserto` se muestra en pantalla completa una tarjeta definida en `pantallas`.
   - **`pausa`** (opcional): segundos de silencio antes de la frase. Úsalo antes del remate (~1 s); el ambiente se apaga durante la pausa.
   - **`voz_texto`** (opcional): cómo debe pronunciarse la frase, si es distinto del subtítulo (números, siglas).
   - **`pantallas`**: tarjetas (`tipo: "tarjeta"`) o terminales (`tipo: "terminal"`). Aparecen desenfocadas al fondo y nítidas en los insertos.
   - **`personajes`**: nombres, voces de ElevenLabs (`voice_id`) y colores.
2. Genera voces y tiempos (solo cobra las frases nuevas o cambiadas):
   ```bash
   python3 tools/voces.py
   ```
3. Revisa algunos fotogramas:
   ```bash
   npx hyperframes@0.9.87 snapshot --at 2,10,20 --timeout 170000
   ```
4. Renderiza:
   ```bash
   npx hyperframes@0.9.87 render --player-ready-timeout 180000 -o renders/episodio.mp4
   ```

## Fórmula del formato (de la referencia)
- Ping-pong rápido: frases de 0.5–3 s, ~0.35 s entre una y otra.
- La persona pregunta; la IA responde con algo cada vez más absurdo, siempre tranquila.
- Insertos de pantalla cuando aparece un dato concreto (hora, precio, lista de tareas).
- Primerísimo plano (`persona_cerca`) en las reacciones de sorpresa.
- Pausa en silencio y luego el remate más largo de la IA; cierra en plano amplio.

## Requisitos
- Clave de ElevenLabs guardada en el entorno para `api.elevenlabs.io`. La inyecta el proxy, no va en el código.
- `ffmpeg` y Node 18+.
