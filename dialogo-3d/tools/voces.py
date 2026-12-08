"""Genera las voces del guion con ElevenLabs y la línea de tiempo del video.

Uso:  python3 tools/voces.py            (desde la carpeta dialogo-3d)
Lee guion.json y escribe:
  assets/voz.wav            voces + ambiente nocturno, ya mezclados
  assets/linea-tiempo.js    inicio/fin de cada frase, plano y volumen cuadro a cuadro (para mover la boca)
La clave de ElevenLabs la inyecta el proxy del entorno (cabecera xi-api-key); aquí no se guarda ninguna.
Las frases ya generadas se guardan en .hyperframes/voces/ y no se vuelven a cobrar.
"""
import array, hashlib, json, math, os, subprocess, urllib.request, wave

# Clave de ElevenLabs: variable de entorno ELEVENLABS_API_KEY (en la nube la inyecta el proxy)
API_KEY = __import__("os").environ.get("ELEVENLABS_API_KEY", "proxy-injected")

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
G = json.load(open(os.path.join(ROOT, "guion.json"), encoding="utf-8"))
CACHE = os.path.join(ROOT, ".hyperframes", "voces")
os.makedirs(CACHE, exist_ok=True)
MODEL = "eleven_multilingual_v2"
FPS = 30
SR = 48000
LEAD, GAP = 0.45, 0.36

def tts(texto, voz, ajustes):
    key = hashlib.sha1(json.dumps([texto, voz, MODEL, ajustes], ensure_ascii=False).encode()).hexdigest()[:16]
    mp3 = os.path.join(CACHE, key + ".mp3")
    if not os.path.exists(mp3):
        body = json.dumps({"text": texto, "model_id": MODEL, "voice_settings": ajustes}).encode()
        req = urllib.request.Request(f"https://api.elevenlabs.io/v1/text-to-speech/{voz}?output_format=mp3_44100_128",
                                     data=body, headers={"Content-Type": "application/json", "xi-api-key": API_KEY})
        with urllib.request.urlopen(req, timeout=180) as r:
            open(mp3, "wb").write(r.read())
    wav = mp3.replace(".mp3", ".wav")
    if not os.path.exists(wav):
        # recorta silencios de los extremos para que el ritmo dependa solo de GAP/pausa
        subprocess.run(["ffmpeg", "-nostdin", "-y", "-v", "error", "-i", mp3, "-af",
                        "silenceremove=start_periods=1:start_threshold=-45dB,areverse,silenceremove=start_periods=1:start_threshold=-45dB,areverse",
                        "-ar", str(SR), "-ac", "1", wav], check=True)
    return wav

def leer(wav):
    with wave.open(wav) as w:
        a = array.array("h", w.readframes(w.getnframes()))
    return a

def envolvente(a):
    paso = SR // FPS
    vals = []
    for i in range(0, len(a), paso):
        seg = a[i:i + paso]
        rms = math.sqrt(sum(x * x for x in seg) / max(1, len(seg))) / 32768
        vals.append(rms)
    pico = max(vals) or 1
    return [round(min(1, v / pico * 1.3), 3) for v in vals]

ajustes = {
    "persona": {"stability": 0.38, "similarity_boost": 0.8, "style": 0.45, "use_speaker_boost": True, "speed": 1.04},
    "ia": {"stability": 0.7, "similarity_boost": 0.8, "style": 0.1, "use_speaker_boost": True, "speed": 1.0},
}

t = LEAD
lineas, pistas, silencios = [], [], []
for i, l in enumerate(G["lineas"]):
    who = l["quien"]
    voz = G["personajes"][who]["voz"]
    wav = tts(l.get("voz_texto") or l["texto"], voz, ajustes[who])
    a = leer(wav)
    dur = len(a) / SR
    if i:
        p = l.get("pausa", GAP)
        if p > 0.8:
            silencios.append((t + 0.1, t + p - 0.1))
        t += p
    lineas.append({"quien": who, "texto": l["texto"], "plano": l.get("plano", "amplio"),
                   "inicio": round(t, 3), "fin": round(t + dur, 3), "env": envolvente(a)})
    pistas.append((wav, t))
    print(f"{t:6.2f}-{t + dur:6.2f} {who:8s} {l['texto']}")
    t += dur

final = G.get("final", {"duracion": 2.5})
total = round(t + final["duracion"], 2)

# Ambiente: ruido grave filtrado + acorde suave; se apaga en las pausas dramáticas
vol = "0.05"
for a0, a1 in silencios:
    vol = f"if(between(t,{a0:.2f},{a1:.2f}),0.0,{vol})"
amb = os.path.join(CACHE, "ambiente.wav")
subprocess.run(["ffmpeg", "-nostdin", "-y", "-v", "error",
                "-f", "lavfi", "-i", f"anoisesrc=color=brown:amplitude=0.5:duration={total}:r={SR}",
                "-f", "lavfi", "-i", f"sine=frequency=110:duration={total}:sample_rate={SR}",
                "-f", "lavfi", "-i", f"sine=frequency=164.8:duration={total}:sample_rate={SR}",
                "-f", "lavfi", "-i", f"sine=frequency=207.7:duration={total}:sample_rate={SR}",
                "-filter_complex",
                "[0]lowpass=f=400,volume=0.6[n];[1]volume=0.25[a];[2]volume=0.18[b];[3]volume=0.12[c];"
                "[a][b][c]amix=inputs=3:normalize=0,tremolo=f=0.2:d=0.5,lowpass=f=900[pad];"
                f"[n][pad]amix=inputs=2:normalize=0,volume='{vol}':eval=frame,afade=t=in:d=1,afade=t=out:st={total - 1.2}:d=1.2[o]",
                "-map", "[o]", "-ac", "1", amb], check=True)

# Paso 1: voces juntas y normalizadas. Paso 2: + ambiente (en un solo paso ffmpeg se bloquea)
solo = os.path.join(CACHE, "voces-solo.wav")
args = ["ffmpeg", "-nostdin", "-y", "-v", "error"]
for p, _ in pistas:
    args += ["-i", p]
fl = "".join(f"[{k}]adelay={int(s * 1000)}:all=1[v{k}];" for k, (_, s) in enumerate(pistas))
fl += "".join(f"[v{k}]" for k in range(len(pistas))) + f"amix=inputs={len(pistas)}:normalize=0:duration=longest,apad=whole_dur={total},loudnorm=I=-15:TP=-1.5,aresample={SR}[voz]"
args += ["-filter_complex", fl, "-map", "[voz]", "-ac", "1", solo]
subprocess.run(args, check=True)
subprocess.run(["ffmpeg", "-nostdin", "-y", "-v", "error", "-i", solo, "-i", amb, "-filter_complex",
                f"[0][1]amix=inputs=2:normalize=0:duration=first,atrim=0:{total}[out]", "-map", "[out]",
                "-ar", str(SR), "-ac", "2", os.path.join(ROOT, "assets", "voz.wav")], check=True)

data = {"fps": FPS, "total": total, "lineas": lineas, "final": final,
        "personajes": G["personajes"], "pantallas": G["pantallas"], "titulo": G["titulo"]}
open(os.path.join(ROOT, "assets", "linea-tiempo.js"), "w", encoding="utf-8").write(
    "window.EP = " + json.dumps(data, ensure_ascii=False) + ";\n")
# La duración del video va escrita en el HTML (el render la lee antes de ejecutar el código)
import re
idx = os.path.join(ROOT, "index.html")
html = open(idx, encoding="utf-8").read()
html = re.sub(r'data-duration="[0-9.]+"( data-track-index="(?:0|9)")', rf'data-duration="{total}"\1', html)
html = re.sub(r'(data-composition-id="main" data-start="0" data-duration=")[0-9.]+"', rf'\g<1>{total}"', html)
open(idx, "w", encoding="utf-8").write(html)
print("duración total:", total, "s")
