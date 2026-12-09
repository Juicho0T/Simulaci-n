"""Carrusel continuo "línea del tiempo" (despedida de semestre) — 7 slides 3:4 de un panorama de 7560x1440.

Una línea morada recorre todo el carrusel a la misma altura, con un punto por evento.
Arriba de la línea va el texto (nunca cruza divisiones); abajo, las fotos (algunas cruzan entre slides).
Uso: python carrusel_linea_tiempo.py <carpeta_fotos> <carpeta_salida> <carpeta_previa>
"""

import sys as _sys
from pathlib import Path as _Path
_sys.path.insert(0, str(_Path(__file__).resolve().parents[1]))
import _comun  # noqa: E402  (fuentes y logos portables)

import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageOps

S = 2
SW, H = 1080, 1440
N = 7
W = SW * N
M = 90
LINEA_Y = 680
FOTO_Y, FOTO_H = 760, 440

FONDO1, FONDO2 = (24, 19, 44), (14, 16, 28)
ACENTO = (174, 92, 255)
CLARO = (198, 152, 255)
RELLENO = (40, 32, 66)
BLANCO = (240, 242, 247)
SUAVE = (180, 188, 204)

SERIF_B = "Caladea-Bold.ttf"
SERIF_BI = "Caladea-BoldItalic.ttf"
SERIF_I = "Caladea-Italic.ttf"
INTER = "Inter-Regular.otf"
INTER_M = "Inter-Medium.otf"
INTER_SB = "Inter-SemiBold.otf"
INTER_B = "Inter-Bold.otf"
DISPLAY = "InterDisplay-Black.otf"

_cache = {}


def s(v):
    return int(round(v * S))


def F(nombre, tam):
    if (nombre, tam) not in _cache:
        _cache[(nombre, tam)] = ImageFont.truetype(str(_comun.FUENTES / nombre), s(tam))
    return _cache[(nombre, tam)]


class Lienzo:
    def __init__(self, carpeta):
        self.carpeta = carpeta
        self.img = self._fondo()
        self.d = ImageDraw.Draw(self.img, "RGBA")
        self.textos, self.fotos = [], []
        self._cuadricula()

    # ---------------------------------------------------------------- fondo
    def _fondo(self):
        col = Image.new("RGB", (1, H))
        for y in range(H):
            t = y / H
            col.putpixel((0, y), tuple(round(a + (b - a) * t) for a, b in zip(FONDO1, FONDO2)))
        base = col.resize((s(W), s(H)), Image.Resampling.NEAREST)
        k = 8
        for cx, cy, r, a in [(900, 140, 440, 0.30), (2500, 1300, 400, 0.16), (3800, 160, 420, 0.22),
                             (5100, 1300, 420, 0.18), (6200, 180, 420, 0.22), (7300, 1250, 460, 0.26)]:
            m = Image.new("L", (W // k, H // k), 0)
            ImageDraw.Draw(m).ellipse([(cx - r) / k, (cy - r) / k, (cx + r) / k, (cy + r) / k], fill=int(255 * a))
            m = m.filter(ImageFilter.GaussianBlur(r / k * 0.55)).resize(base.size, Image.Resampling.BILINEAR)
            base.paste(Image.new("RGB", base.size, ACENTO), (0, 0), m)
        return base

    def _cuadricula(self):
        for x in range(0, W + 1, 60):
            self.d.line([(s(x), 0), (s(x), s(H))], fill=ACENTO + (26,), width=s(1))
        for y in range(0, H + 1, 60):
            self.d.line([(0, s(y)), (s(W), s(y))], fill=ACENTO + (26,), width=s(1))

    def linea_del_tiempo(self, x0, x1):
        """Línea luminosa continua de x0 a x1 (globales) con punta de flecha al final."""
        y = LINEA_Y
        capa = Image.new("L", self.img.size, 0)
        cd = ImageDraw.Draw(capa)
        cd.line([(s(x0), s(y)), (s(x1), s(y))], fill=255, width=s(14))
        cd.polygon([(s(x1 + 46), s(y)), (s(x1 - 4), s(y - 30)), (s(x1 - 4), s(y + 30))], fill=255)
        capa = capa.filter(ImageFilter.GaussianBlur(s(16)))
        self.img.paste(Image.new("RGB", self.img.size, ACENTO), (0, 0), capa)
        self.d.line([(s(x0), s(y)), (s(x1), s(y))], fill=CLARO, width=s(5))
        self.d.polygon([(s(x1 + 40), s(y)), (s(x1), s(y - 24)), (s(x1), s(y + 24))], fill=CLARO)

    def nodo(self, gx, grande=True):
        y = LINEA_Y
        r = 22 if grande else 12
        capa = Image.new("L", (s(4 * r + 80), s(4 * r + 80)), 0)
        c = capa.width // 2
        ImageDraw.Draw(capa).ellipse([c - s(r + 6), c - s(r + 6), c + s(r + 6), c + s(r + 6)], fill=255)
        capa = capa.filter(ImageFilter.GaussianBlur(s(14)))
        self.img.paste(Image.new("RGB", capa.size, ACENTO), (s(gx) - c, s(y) - c), capa)
        self.d.ellipse([s(gx - r), s(y - r), s(gx + r), s(y + r)], fill=FONDO1, outline=CLARO, width=s(5))
        self.d.ellipse([s(gx - r * 0.45), s(y - r * 0.45), s(gx + r * 0.45), s(y + r * 0.45)], fill=BLANCO)

    # ---------------------------------------------------------------- texto
    def t(self, n, x, y, texto, f, color=BLANCO, anchor="la"):
        ox = (n - 1) * SW
        self.d.text((s(ox + x), s(y)), texto, font=f, fill=color, anchor=anchor)
        b = self.d.textbbox((s(ox + x), s(y)), texto, font=f, anchor=anchor)
        self.textos.append((n, texto[:28], b[0] / S, b[1] / S, b[2] / S, b[3] / S))

    def ancho(self, texto, f):
        return self.d.textlength(texto, font=f) / S

    def parrafo(self, n, x, y, texto, nombre, tam, max_w, color=SUAVE, inter=1.42):
        f = F(nombre, tam)
        lineas, act = [], ""
        for p in texto.split():
            prueba = f"{act} {p}".strip()
            if self.ancho(prueba, f) <= max_w or not act:
                act = prueba
            else:
                lineas.append(act)
                act = p
        if act:
            lineas.append(act)
        for linea in lineas:
            self.t(n, x, y, linea, f, color)
            y += tam * inter
        return y

    def titulo(self, n, kicker, l1, l2, apoyo, tam=94):
        self.t(n, M, 196, kicker, F(INTER_B, 20), CLARO)
        for linea in (l1, l2):
            while self.ancho(linea, F(SERIF_B, tam)) > SW - 2 * M:
                tam -= 2
        self.t(n, M, 236, l1, F(SERIF_B, tam), BLANCO)
        self.t(n, M, 236 + tam * 1.06, l2, F(SERIF_BI, tam), ACENTO)
        y = 236 + tam * 2.2 + 18
        return self.parrafo(n, M, y, apoyo, INTER, 25, SW - 2 * M)

    def cabecera(self, n, seccion):
        ox = (n - 1) * SW
        logo = Image.open(_comun.LOGO_SBG).convert("RGBA")
        logo = ImageOps.contain(logo, (s(46), s(46)), Image.Resampling.LANCZOS)
        self.img.paste(logo.convert("RGB"), (s(ox + M), s(104) - logo.height // 2), logo.getchannel("A"))
        self.t(n, M + 62, 104, "AWS STUDENT BUILDER GROUP · ITD", F(INTER_B, 18), BLANCO, "lm")
        self.t(n, SW - M, 104, seccion.upper(), F(INTER_SB, 18), CLARO, "rm")
        self.d.line([(s(ox + M), s(146)), (s(ox + SW - M), s(146))], fill=CLARO, width=s(2))
        self.d.line([(s(ox + M), s(152)), (s(ox + SW - M), s(152))], fill=ACENTO, width=s(1))

    def pie(self, n):
        ox = (n - 1) * SW
        self.d.line([(s(ox + M), s(1352)), (s(ox + SW - M), s(1352))], fill=ACENTO + (150,), width=s(1))
        self.t(n, M, 1384, "Nuestro semestre  —  AWS Student Builder Group", F(SERIF_I, 20), SUAVE, "lm")
        self.t(n, SW - M, 1384, f"{n} / {N}" + ("  →" if n < N else ""), F(INTER_SB, 19), BLANCO, "rm")

    # ---------------------------------------------------------------- fotos
    def foto(self, nombre, gx, y=FOTO_Y, h=FOTO_H):
        f = ImageOps.exif_transpose(Image.open(self.carpeta / nombre)).convert("RGB")
        w = round(h * f.width / f.height)
        self.d.rectangle([s(gx + 12), s(y + 12), s(gx + w + 12), s(y + h + 12)], fill=ACENTO)
        self.img.paste(f.resize((s(w), s(h)), Image.Resampling.LANCZOS), (s(gx), s(y)))
        self.d.rectangle([s(gx), s(y), s(gx + w), s(y + h)], outline=BLANCO, width=s(2))
        self.fotos.append((nombre, gx, y, gx + w + 12, y + h + 12))
        return gx + w + 12

    # ---------------------------------------------------------------- verificación
    def verificar(self):
        errores = []
        for n, t, x0, y0, x1, y1 in self.textos:
            ox = (n - 1) * SW
            if x0 < ox + 80 or x1 > ox + SW - 80 or y0 < 60 or y1 > H - 30:
                errores.append(f"slide {n}: '{t}' fuera del margen ({x0 - ox:.0f}..{x1 - ox:.0f}, {y0:.0f}..{y1:.0f})")
            if y0 < LINEA_Y + 34 and y1 > LINEA_Y - 34:
                errores.append(f"slide {n}: '{t}' toca la línea del tiempo")
            for nombre, fx0, fy0, fx1, fy1 in self.fotos:
                if x0 < fx1 + 8 and x1 > fx0 - 8 and y0 < fy1 + 8 and y1 > fy0 - 8:
                    errores.append(f"slide {n}: '{t}' encima de {nombre}")
        for i, (nombre, x0, y0, x1, y1) in enumerate(self.fotos):
            if x0 < 80 or x1 > W - 80 or y1 > 1335:
                errores.append(f"{nombre} fuera del área")
            for k in range(1, N):
                b = k * SW
                if x0 < b < x1 and min(b - x0, x1 - b) < 110:
                    errores.append(f"{nombre}: trozo de {min(b - x0, x1 - b):.0f} px al cruzar {k}|{k + 1}")
            for otra in self.fotos[i + 1:]:
                if x0 < otra[3] and x1 > otra[1] and y0 < otra[4] and y1 > otra[2]:
                    errores.append(f"{nombre} se encima con {otra[0]}")
        return errores


def main():
    carpeta, salida, previa = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3])
    L = Lienzo(carpeta)

    def g(n, x):
        return (n - 1) * SW + x

    # La línea va del inicio de la slide 1 a la flecha de la slide 7
    L.linea_del_tiempo(g(1, M), g(7, SW - M - 60))

    # 1 · Portada
    n = 1
    L.cabecera(n, "Fin de semestre")
    L.titulo(n, "RECAP DEL SEMESTRE", "Nuestro semestre", "en una línea del tiempo",
             "Desliza y recorre todo lo que construimos juntos  →")
    L.nodo(g(n, M), grande=False)
    L.foto("foto_02.jpg", g(n, M))
    L.foto("foto_01.jpg", g(n, 787))                       # cruza 1|2

    # 2 · Skill Builder
    n = 2
    L.cabecera(n, "Evento 01")
    L.titulo(n, "01 · TALLER", "Explorando", "Skill Builder",
             "Charla sobre certificaciones de AWS, trivia por equipos y snacks hechos por el staff.")
    L.nodo(g(n, M + 20))
    L.foto("foto_05.jpg", g(n, 336))
    L.foto("5.webp", g(n, 708))                            # cruza 2|3

    # 3 · Conferencia
    n = 3
    L.cabecera(n, "Evento 02")
    L.titulo(n, "02 · CONFERENCIA", "Tu primera app", "web en la nube",
             "Con Ramsés Mata, Developer Advocate en AWS: de EC2 y S3 a Lambda, DynamoDB y CloudFront.")
    L.nodo(g(n, M + 20))
    L.foto("7.webp", g(n, 257))
    L.foto("8.webp", g(n, 629))                            # cruza 3|4

    # 4 · Claude Code
    n = 4
    L.cabecera(n, "Evento 03")
    L.titulo(n, "03 · TALLER", "Claude Code en", "Amazon Bedrock",
             "Programamos con IA desde la terminal: CLAUDE.md, skills, plugins y hasta un ajedrez 3D.")
    L.nodo(g(n, M + 20))
    L.foto("16.webp", g(n, 170))
    L.foto("19.webp", g(n, 797))

    # 5 · Hackathon
    n = 5
    L.cabecera(n, "Evento 04")
    L.titulo(n, "04 · HACKATHON", "Hackathon 24H", "ITD × ACISTI",
             "23 equipos, 24 horas de código, pitches y ganadores: el evento más grande del semestre.")
    L.nodo(g(n, M + 20))
    L.foto("48.webp", g(n, M))
    L.foto("42.webp", g(n, 905))                           # cruza 5|6

    # 6 · Gracias
    n = 6
    L.cabecera(n, "Gracias")
    L.titulo(n, "GRACIAS", "Gracias por", "construir con nosotros",
             "A cada builder, a los ponentes, a ACISTI, a nuestros patrocinadores y al Departamento "
             "de Sistemas y Computación.")
    L.foto("20.webp", g(n, 440))                           # cruza 6|7

    # 7 · Cierre
    n = 7
    L.cabecera(n, "Continuará")
    L.titulo(n, "CONTINUARÁ…", "Nos vemos", "en 2027",
             "Descansa, recarga energía y prepárate: lo mejor está por venir.")
    x0, x1 = 200, SW - M
    y = 790
    L.t(n, x0, y, "ANTES DEL PRÓXIMO SEMESTRE", F(INTER_B, 18), CLARO)
    y += 46
    ox = (n - 1) * SW
    for i, paso in enumerate(["Descansa y recarga energía", "Sigue aprendiendo en Skill Builder",
                              "Síguenos en Instagram"], 1):
        L.d.line([(s(ox + x0), s(y)), (s(ox + x1), s(y))], fill=ACENTO + (170,), width=s(1))
        L.t(n, x0, y + 46, f"0{i}", F(DISPLAY, 34), ACENTO, "lm")
        L.t(n, x0 + 78, y + 46, paso, F(INTER_M, 28), BLANCO, "lm")
        y += 92
    L.d.line([(s(ox + x0), s(y)), (s(ox + x1), s(y))], fill=ACENTO + (170,), width=s(1))

    for k in range(1, N + 1):
        L.pie(k)

    errores = L.verificar()
    final = L.img.resize((W, H), Image.Resampling.LANCZOS)
    previa.mkdir(parents=True, exist_ok=True)
    final.resize((W // 4, H // 4), Image.Resampling.LANCZOS).save(previa / "panorama_preview.png")
    if errores:
        sys.exit("Errores de diseño:\n" + "\n".join(errores))
    final.save(previa / "panorama_semestre.png")
    salida.mkdir(parents=True, exist_ok=True)
    for k in range(N):
        final.crop((k * SW, 0, (k + 1) * SW, H)).save(salida / f"semestre_slide_{k + 1}.png")
    print("ok")


if __name__ == "__main__":
    main()
