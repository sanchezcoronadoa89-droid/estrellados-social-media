#!/usr/bin/env python3
"""Publica las piezas de cola/*.json cuya hora ya ha llegado. Sin IA.
Ficha de cola (la escribe encolar.py):
{"id","hora":"AAAA-MM-DDTHH:MM","tipo":"carrusel|imagen|reel","titulo","caption","alt":[...],"media":["media/…"], "portada_ms":0}
Resultado en estado/publicados.json; aviso por Telegram si algo falla (y uno corto si sale bien)."""
import glob, json, os, time, datetime as dt
from comun import RAIZ, CFG, TZ, api, subir_video, telegram, leer, guardar, ahora, ErrorIG, SECO
REPO = os.environ.get("GITHUB_REPOSITORY", "usuario/estrellados-social-media")
RAMA = os.environ.get("GITHUB_REF_NAME", "main")
RAW = f"https://raw.githubusercontent.com/{REPO}/{RAMA}/"

def esperar(cid, minutos=10):
    for _ in range(minutos * 6):
        st = api(cid, fields="status_code,status").get("status_code")
        if st == "FINISHED": return
        if st in ("ERROR", "EXPIRED"): raise ErrorIG({"message": f"Meta rechazó el archivo ({st})"})
        time.sleep(10)
    raise ErrorIG({"message": "Meta tardó demasiado en procesar el archivo"})

def imagen(url, alt, hijo):
    q = {"image_url": url}
    if hijo: q["is_carousel_item"] = "true"
    if alt: q["alt_text"] = alt[:1000]
    try: return api("me/media", "POST", **q)["id"]
    except ErrorIG as e:
        if alt and e.err.get("code") == 100: q.pop("alt_text"); return api("me/media", "POST", **q)["id"]
        raise

def publicar(f):
    media, alt = f["media"], f.get("alt", [])
    if f["tipo"] == "reel":
        q = dict(media_type="REELS", upload_type="resumable", caption=f["caption"], share_to_feed="true")
        if "portada_ms" in f: q["thumb_offset"] = str(f["portada_ms"])
        cid = api("me/media", "POST", **q)["id"]
        subir_video(cid, os.path.join(RAIZ, "cola", media[0]))
    elif f["tipo"] == "imagen":
        cid = api("me/media", "POST", image_url=RAW + "cola/" + media[0], caption=f["caption"], **({"alt_text": alt[0]} if alt else {}))["id"]
    else:
        hijos = [imagen(RAW + "cola/" + m, alt[i] if i < len(alt) else "", True) for i, m in enumerate(media)]
        for h in hijos: esperar(h, 3)
        cid = api("me/media", "POST", media_type="CAROUSEL", children=",".join(hijos), caption=f["caption"])["id"]
    esperar(cid)
    pid = api("me/media_publish", "POST", creation_id=cid)["id"]
    try: enlace = api(pid, fields="permalink").get("permalink", "")
    except ErrorIG: enlace = ""
    return pid, enlace

def main():
    hechos = leer("publicados.json", {})
    ok = leer("aprobaciones.json", {}).get("piezas", {})
    for ruta in sorted(glob.glob(os.path.join(RAIZ, "cola", "*.json"))):
        f = json.load(open(ruta, encoding="utf-8"))
        if f["id"] in hechos and hechos[f["id"]].get("ok"): continue
        hora = dt.datetime.fromisoformat(f["hora"]).replace(tzinfo=TZ)
        if ahora() < hora: continue
        if ahora() - hora > dt.timedelta(hours=3):
            if f["id"] not in hechos:
                hechos[f["id"]] = {"ok": False, "error": "caducada (más de 3 h tarde)"}
                telegram(f"⚠️ Estrellados: «{f['titulo']}» no salió a las {hora:%H:%M} y ya es tarde. No la publico sola. Decide en Claude.")
            continue
        if f.get("requiere_ok"):
            d = ok.get(f["id"], {}).get("estado")
            if d == "cambiar": continue                      # pediste cambios: no sale
            if d != "aprobada" and not CFG.get("ausencia_sale_sola"): continue
            sin_respuesta = d != "aprobada"
        else: sin_respuesta = False
        intentos = hechos.get(f["id"], {}).get("intentos", 0)
        if intentos >= 2: continue
        try:
            pid, enlace = publicar(f)
            hechos[f["id"]] = {"ok": True, "media_id": pid, "enlace": enlace, "publicada": ahora().isoformat(timespec="minutes")}
            telegram((f"✅ Publicada {ahora():%H:%M}: {f['titulo']} {enlace}" + ("\n(Salió sola: no respondiste a tiempo, regla de ausencia.)" if sin_respuesta else "")).strip())
        except Exception as e:
            hechos[f["id"]] = {"ok": False, "intentos": intentos + 1, "error": str(e)[:300]}
            if intentos + 1 >= 2 or "190" in str(e):
                telegram(f"🚨 Estrellados: falló la publicación de «{f['titulo']}» ({hora:%H:%M}).\nMotivo: {str(e)[:200]}\nAbre Claude o súbela desde el móvil.")
        guardar("publicados.json", hechos)
    guardar("publicados.json", hechos)

if __name__ == "__main__":
    main()
