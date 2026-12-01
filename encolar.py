#!/usr/bin/env python3
"""Deja una pieza en la cola. Por defecto queda PENDIENTE del OK de Alberto: el vigía se lo pide por Telegram
con botones ✅ Aprobar / ✏️ Cambiar. Con --aprobada (ya aprobó en la app) sale a su hora sin preguntar.
Antes: lo usa Claude (lo usa Claude; luego git push al repo y GitHub la publica a su hora).
Uso: python3 encolar.py --hora 2026-11-25T13:30 --tipo carrusel --titulo "El Parte 25/11" --caption copy.txt [--alt alt.txt] archivo1 archivo2 …
Las imágenes se pasan a JPEG (Instagram no acepta PNG por la API) y se comprueba formato, peso y copy."""
import argparse, json, os, re, shutil, datetime as dt
from PIL import Image
RAIZ = os.path.dirname(os.path.abspath(__file__))
a = argparse.ArgumentParser()
a.add_argument("--hora", required=True); a.add_argument("--tipo", choices=["carrusel", "imagen", "reel"], required=True)
a.add_argument("--titulo", required=True); a.add_argument("--caption", required=True); a.add_argument("--alt")
a.add_argument("--portada-ms", type=int); a.add_argument("--aprobada", action="store_true"); a.add_argument("archivos", nargs="+")
o = a.parse_args()
h = dt.datetime.fromisoformat(o.hora)
pid = h.strftime("%Y-%m-%d-%H%M")
cap = open(o.caption, encoding="utf-8").read().strip()
alt = [x.strip() for x in open(o.alt, encoding="utf-8").read().split("\n---\n")] if o.alt else []
err = []
if len(cap) > 2200: err.append(f"copy de {len(cap)} caracteres (máx. 2200)")
if len(re.findall(r"#\w+", cap)) > 30: err.append("más de 30 hashtags")
if o.tipo == "carrusel" and not 2 <= len(o.archivos) <= 10: err.append("un carrusel lleva de 2 a 10 imágenes")
if o.tipo != "carrusel" and len(o.archivos) != 1: err.append("imagen y reel llevan un solo archivo")
dest = os.path.join(RAIZ, "cola", "media", pid); os.makedirs(dest, exist_ok=True)
media = []
for i, f in enumerate(o.archivos, 1):
    if o.tipo == "reel":
        if not f.lower().endswith(".mp4"): err.append(f"{f}: el reel tiene que ser .mp4")
        if os.path.getsize(f) > 300e6: err.append(f"{f}: pesa más de 300 MB")
        n = f"{pid}-reel.mp4"; shutil.copy(f, os.path.join(dest, n))
    else:
        im = Image.open(f); r = im.width / im.height
        if not 0.79 <= r <= 1.92: err.append(f"{os.path.basename(f)}: proporción {im.width}x{im.height} fuera de 4:5…1,91:1")
        n = f"{pid}-{i:02d}.jpg"; im.convert("RGB").save(os.path.join(dest, n), "JPEG", quality=92, optimize=True)
        if os.path.getsize(os.path.join(dest, n)) > 8e6: err.append(f"{n}: pesa más de 8 MB")
    media.append(f"media/{pid}/{n}")
if err:
    shutil.rmtree(dest); raise SystemExit("NO encolada:\n- " + "\n- ".join(err))
ficha = {"id": pid, "hora": h.strftime("%Y-%m-%dT%H:%M"), "tipo": o.tipo, "titulo": o.titulo, "caption": cap, "alt": alt, "media": media, "requiere_ok": not o.aprobada}
if o.portada_ms is not None: ficha["portada_ms"] = o.portada_ms
json.dump(ficha, open(os.path.join(RAIZ, "cola", pid + ".json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print(f"✓ encolada {pid} ({o.tipo}, {len(media)} archivo/s, {'aprobada' if o.aprobada else 'pendiente de tu OK por Telegram'}) → haz git push; sale a las {h:%H:%M}")
