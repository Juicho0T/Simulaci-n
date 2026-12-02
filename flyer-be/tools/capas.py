"""Separa el flyer (fondo negro) en capas PNG a 1080x1920 y escribe sus posiciones."""
import json, sys
from PIL import Image
src, out = sys.argv[1], sys.argv[2]
im = Image.open(src).convert("RGB")
k = 1080 / im.width  # 900 -> 1080
big = im.resize((1080, round(im.height * k)), Image.LANCZOS)
# (nombre, y0, y1, x0, x1) en píxeles del flyer original, con margen
capas = [("logo", 214, 373, 371, 528), ("mano", 459, 1067, 185, 714), ("fecha", 1160, 1223, 183, 716), ("linea", 1280, 1284, 400, 500), ("rsv", 1340, 1387, 208, 691)]
pos = {}
for n, y0, y1, x0, x1 in capas:
    m = 12
    box = [round((x0 - m) * k), round((y0 - m) * k), round((x1 + m) * k), round((y1 + m) * k)]
    big.crop(box).save(f"{out}/{n}.png")
    pos[n] = {"x": box[0], "y": box[1], "w": box[2] - box[0], "h": box[3] - box[1]}
open(f"{out}/capas.js", "w").write("window.CAPAS = " + json.dumps(pos) + ";\n")
print(pos)
