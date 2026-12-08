"""Narración con ElevenLabs (tiempos por palabra) + ambiente y transiciones.

Uso (desde explica-3d):  python3 tools/voz.py
Lee guion.json y escribe:
  assets/narracion.wav   voz + ambiente espacial + "whoosh" en cada cambio de escena
  assets/narracion.js    segmentos con inicio/fin y cada palabra con su tiempo (subtítulos y palabra clave)
Además escribe la duración real en index.html. La clave de ElevenLabs la inyecta el proxy (xi-api-key).
Los segmentos ya generados quedan en .hyperframes/voz/ y no se vuelven a cobrar.
"""
import base64, hashlib, json, os, re, subprocess, unicodedata, urllib.request

# Clave de ElevenLabs: variable de entorno ELEVENLABS_API_KEY (en la nube la inyecta el proxy)
API_KEY = __import__("os").environ.get("ELEVENLABS_API_KEY", "proxy-injected")

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
G = json.load(open(os.path.join(ROOT, "guion.json"), encoding="utf-8"))
CACHE = os.path.join(ROOT, ".hyperframes", "voz")
os.makedirs(CACHE, exist_ok=True)
MODEL, SR = "eleven_multilingual_v2", 48000
LEAD, GAP, TAIL = 0.5, 0.32, 2.2
TEMPO = 1.14  # acelera la voz ya generada sin cambiar el tono (no vuelve a cobrar)
AJUSTES = {"stability": 0.42, "similarity_boost": 0.8, "style": 0.35, "use_speaker_boost": True, "speed": 1.06}
FF = ["ffmpeg", "-nostdin", "-y", "-v", "error"]

def norm(w):
    w = unicodedata.normalize("NFD", w.lower())
    return re.sub(r"[^a-z0-9ñ-]", "", "".join(c for c in w if unicodedata.category(c) != "Mn"))

def tts(texto):
    key = hashlib.sha1(json.dumps([texto, G["voz"], MODEL, AJUSTES], ensure_ascii=False).encode()).hexdigest()[:16]
    js = os.path.join(CACHE, key + ".json")
    if not os.path.exists(js):
        body = json.dumps({"text": texto, "model_id": MODEL, "voice_settings": AJUSTES}).encode()
        req = urllib.request.Request(f"https://api.elevenlabs.io/v1/text-to-speech/{G['voz']}/with-timestamps?output_format=mp3_44100_128",
                                     data=body, headers={"Content-Type": "application/json", "xi-api-key": API_KEY})
        with urllib.request.urlopen(req, timeout=180) as r:
            open(js, "wb").write(r.read())
    d = json.load(open(js))
    wav = js.replace(".json", ".wav")
    if not os.path.exists(wav):
        mp3 = js.replace(".json", ".mp3")
        open(mp3, "wb").write(base64.b64decode(d["audio_base64"]))
        subprocess.run(FF + ["-i", mp3, "-ar", str(SR), "-ac", "1", wav], check=True)
    fast = wav.replace(".wav", f"_x{TEMPO:.2f}.wav")
    if not os.path.exists(fast):
        subprocess.run(FF + ["-i", wav, "-af", f"atempo={TEMPO}", fast], check=True)
    dur = float(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", fast]).decode())
    al = {k: ([x / TEMPO for x in v] if k.endswith("seconds") else v) for k, v in d["alignment"].items()}
    return fast, dur, al

def palabras(texto_sub, al):
    """Tiempos por palabra a partir de la alineación por carácter. Si el texto hablado difiere del subtítulo,
    se reparte el subtítulo proporcionalmente sobre la duración hablada."""
    chars, st, en = al["characters"], al["character_start_times_seconds"], al["character_end_times_seconds"]
    spoken, cur = [], None
    for c, s, e in zip(chars, st, en):
        if c.isspace():
            if cur: spoken.append(cur); cur = None
            continue
        if cur is None: cur = {"w": "", "s": s, "e": e}
        cur["w"] += c; cur["e"] = e
    if cur: spoken.append(cur)
    sub = texto_sub.split()
    if len(sub) == len(spoken):
        return [{"w": w, "s": round(p["s"], 3), "e": round(p["e"], 3)} for w, p in zip(sub, spoken)]
    t0, t1 = spoken[0]["s"], spoken[-1]["e"]
    tot = sum(len(w) + 1 for w in sub); acc = 0; out = []
    for w in sub:
        a = t0 + (t1 - t0) * acc / tot; acc += len(w) + 1
        out.append({"w": w, "s": round(a, 3), "e": round(t0 + (t1 - t0) * acc / tot, 3)})
    return out

def marcar_clave(sg, ws):
    clave = [norm(x) for x in sg.get("clave", "").split()]
    n = len(clave)
    for k in range(len(ws) - n + 1):
        if n and [norm(w["w"]) for w in ws[k:k + n]] == clave:
            for w in ws[k:k + n]: w["k"] = 1
            break

def stt(path):
    """Transcripción con tiempos por palabra (ElevenLabs Scribe); se guarda para no volver a cobrar."""
    js = os.path.join(CACHE, "stt-" + hashlib.sha1(open(path, "rb").read()).hexdigest()[:12] + ".json")
    if not os.path.exists(js):
        out = subprocess.check_output(["curl", "-s", "-H", f"xi-api-key: {API_KEY}", "-F", "model_id=scribe_v1", "-F", "language_code=spa",
                                       "-F", "timestamps_granularity=word", "-F", f"file=@{path}", "https://api.elevenlabs.io/v1/speech-to-text"])
        open(js, "wb").write(out)
    return [w for w in json.load(open(js))["words"] if w["type"] == "word"]

segs, pistas = [], []
EXT = G.get("audio")  # narración ya grabada (por ejemplo, descargada de ElevenLabs)
if EXT:
    ext = os.path.join(ROOT, EXT)
    sw = stt(ext); j = 0
    for sg in G["segmentos"]:
        ws = []
        for w in sg["texto"].split():
            # busca la palabra en las siguientes de la transcripción (tolera "diez" vs "10", etc.)
            hit = next((k for k in range(j, min(j + 4, len(sw))) if norm(sw[k]["text"]) == norm(w)), None)
            k = hit if hit is not None else min(j, len(sw) - 1)
            ws.append({"w": w, "s": round(sw[k]["start"], 3), "e": round(sw[k]["end"], 3)})
            j = k + 1
        marcar_clave(sg, ws)
        seg = {k: v for k, v in sg.items() if k not in ("voz_texto",)}
        seg.update({"inicio": ws[0]["s"], "fin": ws[-1]["e"], "palabras": ws})
        segs.append(seg)
        print(f"{seg['inicio']:6.2f}-{seg['fin']:6.2f} [{sg['escena']}] {sg['texto'][:60]}...")
    dur = float(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", ext]).decode())
    extwav = os.path.join(CACHE, "externo.wav")
    subprocess.run(FF + ["-i", ext, "-ar", str(SR), "-ac", "1", extwav], check=True)
    pistas.append((extwav, 0.0))
    total = round(max(dur, segs[-1]["fin"]) + TAIL, 2)
else:
    t = LEAD
    for i, sg in enumerate(G["segmentos"]):
        wav, dur, al = tts(sg.get("voz_texto") or sg["texto"])
        ws = palabras(sg["texto"], al)
        marcar_clave(sg, ws)
        for w in ws: w["s"] = round(w["s"] + t, 3); w["e"] = round(w["e"] + t, 3)
        seg = {k: v for k, v in sg.items() if k not in ("voz_texto",)}
        seg.update({"inicio": round(t, 3), "fin": round(t + dur, 3), "palabras": ws})
        segs.append(seg); pistas.append((wav, t))
        print(f"{t:6.2f}-{t + dur:6.2f} [{sg['escena']}] {sg['texto'][:60]}...")
        t += dur + GAP
    total = round(t - GAP + TAIL, 2)

# Ambiente espacial (drone suave) y whoosh en cada cambio de escena
amb = os.path.join(CACHE, "ambiente.wav")
subprocess.run(FF + ["-f", "lavfi", "-i", f"sine=frequency=41:duration={total}:sample_rate={SR}",
                     "-f", "lavfi", "-i", f"sine=frequency=58.3:duration={total}:sample_rate={SR}",
                     "-f", "lavfi", "-i", f"anoisesrc=color=pink:amplitude=0.3:duration={total}:r={SR}:seed=3",
                     "-filter_complex", "[0]volume=0.35[a];[1]volume=0.22,tremolo=f=0.13:d=0.6[b];[2]lowpass=f=600,highpass=f=120,volume=0.35[n];"
                     f"[a][b][n]amix=inputs=3:normalize=0,volume=0.13,afade=t=in:d=1.5,afade=t=out:st={total - 1.6}:d=1.6[o]",
                     "-map", "[o]", "-ac", "1", amb], check=True)
whoosh = os.path.join(CACHE, "whoosh.wav")
subprocess.run(FF + ["-f", "lavfi", "-i", f"anoisesrc=color=white:amplitude=0.6:duration=0.9:r={SR}:seed=5",
                     "-af", "bandpass=f=900:w=1400,volume='0.5*sin(PI*t/0.9)':eval=frame,afade=t=in:d=0.35,afade=t=out:st=0.5:d=0.4",
                     "-ac", "1", whoosh], check=True)

solo = os.path.join(CACHE, "voz-sola.wav")
args = FF[:]
for p, _ in pistas: args += ["-i", p]
fl = "".join(f"[{k}]adelay={int(s * 1000)}:all=1[v{k}];" for k, (_, s) in enumerate(pistas))
fl += "".join(f"[v{k}]" for k in range(len(pistas))) + f"amix=inputs={len(pistas)}:normalize=0:duration=longest,apad=whole_dur={total},loudnorm=I=-15:TP=-1.5,aresample={SR}[v]"
subprocess.run(args + ["-filter_complex", fl, "-map", "[v]", "-ac", "1", solo], check=True)
args = FF + ["-i", solo, "-i", amb]
ws_t = [s["inicio"] - 0.55 for s in segs[1:]]
golpes = []
for sg in segs:
    if sg.get("golpe"):
        for w in sg["palabras"]:
            if norm(w["w"]) == norm(sg["golpe"]):
                golpes.append(w["s"]); break
boom = os.path.join(CACHE, "golpe.wav")
subprocess.run(FF + ["-f", "lavfi", "-i", f"sine=frequency=48:duration=1.8:sample_rate={SR}", "-f", "lavfi", "-i", f"anoisesrc=color=brown:amplitude=0.8:duration=1.8:r={SR}:seed=9",
                     "-filter_complex", "[0]volume=1.2[a];[1]lowpass=f=300,volume=0.8[b];[a][b]amix=inputs=2:normalize=0,afade=t=out:st=0.05:d=1.7,volume=0.9[o]", "-map", "[o]", "-ac", "1", boom], check=True)
for _ in ws_t: args += ["-i", whoosh]
for _ in golpes: args += ["-i", boom]
fl = "".join(f"[{k + 2}]adelay={int(max(0, s) * 1000)}:all=1,volume=0.5[w{k}];" for k, s in enumerate(ws_t))
fl += "".join(f"[{len(ws_t) + k + 2}]adelay={int(max(0, s - 0.05) * 1000)}:all=1[g{k}];" for k, s in enumerate(golpes))
fl += "[0][1]" + "".join(f"[w{k}]" for k in range(len(ws_t))) + "".join(f"[g{k}]" for k in range(len(golpes))) + f"amix=inputs={2 + len(ws_t) + len(golpes)}:normalize=0:duration=first,atrim=0:{total}[o]"
subprocess.run(args + ["-filter_complex", fl, "-map", "[o]", "-ar", str(SR), "-ac", "2", os.path.join(ROOT, "assets", "narracion.wav")], check=True)

# Volumen de la voz cuadro a cuadro (30 fps) para mover la boca de los personajes
import array, math, wave
with wave.open(solo) as w:
    pcm = array.array("h", w.readframes(w.getnframes())); sr = w.getframerate()
paso = sr // 30
env = [math.sqrt(sum(x * x for x in pcm[i:i + paso]) / max(1, len(pcm[i:i + paso]))) for i in range(0, len(pcm), paso)]
pico = sorted(env)[int(len(env) * 0.98)] or 1
env = [round(min(1, v / pico), 3) for v in env]
open(os.path.join(ROOT, "assets", "narracion.js"), "w", encoding="utf-8").write(
    "window.NAR = " + json.dumps({"total": total, "titulo": G["titulo"], "segmentos": segs, "boca": env}, ensure_ascii=False) + ";\n")
idx = os.path.join(ROOT, "index.html")
if os.path.exists(idx):
    h = open(idx, encoding="utf-8").read()
    h = re.sub(r'data-duration="[0-9.]+"', f'data-duration="{total}"', h)
    open(idx, "w", encoding="utf-8").write(h)
print("duración total:", total, "s")
