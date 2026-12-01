#!/usr/bin/env python3
"""Vigía de @estrellados.news. Sin IA. Avisa por Telegram SOLO de lo importante:
cita sin publicar, cola vacía antes de una cita, caída fuerte de seguidores, pico de comentarios o de DM,
clave de Instagram caducada o a punto de caducar. Cada aviso tiene enfriamiento para no repetir."""
import glob, json, os, datetime as dt
from comun import RAIZ, CFG, TZ, api, telegram, leer, guardar, ahora, ErrorIG
U = CFG["umbrales"]
E = leer("vigia.json", {"seguidores": [], "comentarios": {}, "dm_visto": "", "avisos": {}})

def avisar(clave, texto, horas):
    ult = E["avisos"].get(clave)
    if ult and ahora() - dt.datetime.fromisoformat(ult) < dt.timedelta(hours=horas): return
    E["avisos"][clave] = ahora().isoformat(timespec="minutes")
    telegram(texto)

def ts(s):
    return dt.datetime.strptime(s, "%Y-%m-%dT%H:%M:%S%z").astimezone(TZ)

def cola_tiene(t):
    for r in glob.glob(os.path.join(RAIZ, "cola", "*.json")):
        h = dt.datetime.fromisoformat(json.load(open(r, encoding="utf-8"))["hora"]).replace(tzinfo=TZ)
        if abs(h - t) <= dt.timedelta(minutes=45): return True
    return False

def main():
    n = ahora()
    try:
        yo = api("me", fields="username,followers_count,media_count")
        medios = api("me/media", fields="id,timestamp,comments_count,caption", limit="15").get("data", [])
    except ErrorIG as e:
        if e.err.get("code") == 190:
            avisar("clave", "🔑 Estrellados: la clave de Instagram ha caducado. Nada se publica solo hasta renovarla (1 minuto, guía en Claude).", 12)
        else:
            E.setdefault("fallos", 0); E["fallos"] += 1
            if E["fallos"] >= 4: avisar("api", f"⚠️ Estrellados: el vigía no puede leer Instagram desde hace 1 h.\n{e}", 6)
        guardar("vigia.json", E); return
    E["fallos"] = 0
    # 1. Seguidores: caída fuerte frente al máximo de las últimas 24 h
    seg = yo.get("followers_count", 0)
    E["seguidores"] = [x for x in E["seguidores"] if n - dt.datetime.fromisoformat(x[0]) < dt.timedelta(hours=24)] + [[n.isoformat(timespec="minutes"), seg]]
    tope = max(x[1] for x in E["seguidores"])
    if tope - seg >= max(U["caida_seguidores_min"], tope * U["caida_seguidores_pct"] / 100):
        avisar("caida", f"📉 Estrellados: caída de seguidores, de {tope} a {seg} (−{tope - seg}) en 24 h.", 12)
    # 2. Pico de comentarios desde la última vuelta
    antes, ahora_c = E["comentarios"], {m["id"]: m.get("comments_count", 0) for m in medios}
    if antes:
        sub = {k: v - antes.get(k, 0) for k, v in ahora_c.items()}
        total = sum(max(0, v) for v in sub.values())
        if total >= U["pico_comentarios"]:
            top = max(sub, key=sub.get); cap = next((m.get("caption", "") for m in medios if m["id"] == top), "")[:60]
            avisar("coment", f"💬 Estrellados: pico de comentarios, +{total} en el último rato. Sobre todo en «{cap}…». Conviene responder.", 2)
    E["comentarios"] = ahora_c
    # 3. Pico de mensajes directos (si la clave tiene permiso de mensajes)
    try:
        conv = api("me/conversations", platform="instagram", fields="updated_time", limit="25").get("data", [])
        visto = E.get("dm_visto") or n.isoformat()
        nuevos = [c for c in conv if ts(c["updated_time"].replace("Z", "+0000")) > dt.datetime.fromisoformat(visto)]
        if len(nuevos) >= U["pico_dm"]:
            avisar("dm", f"📨 Estrellados: {len(nuevos)} conversaciones nuevas por DM. Echa un ojo cuando puedas.", 3)
        E["dm_visto"] = n.isoformat(timespec="seconds")
    except ErrorIG:
        pass
    # 4. Citas del día: cola vacía antes de la hora y pieza que no ha salido
    hechos = [ts(m["timestamp"]) for m in medios]
    for hhmm in CFG["franjas"]:
        h, mi = map(int, hhmm.split(":")); t = n.replace(hour=h, minute=mi, second=0, microsecond=0)
        if t - dt.timedelta(minutes=U["minutos_cola_vacia"]) <= n < t and not cola_tiene(t) and not any(t - dt.timedelta(hours=2) <= x for x in hechos):
            avisar(f"vacia-{t:%m%d%H}", f"🕐 Estrellados: no hay pieza aprobada en cola para las {hhmm}. Si no llega, la cita se queda vacía.", 24)
        if t + dt.timedelta(minutes=U["minutos_tarde"]) <= n < t + dt.timedelta(hours=6) and not any(t - dt.timedelta(minutes=90) <= x <= t + dt.timedelta(hours=3) for x in hechos):
            avisar(f"tarde-{t:%m%d%H}", f"🚨 Estrellados: la cita de las {hhmm} no ha salido. Revisa la cola o súbela desde el móvil.", 24)
    # 5. Renovar la clave a tiempo
    if CFG.get("token_desde"):
        dias = (n.date() - dt.date.fromisoformat(CFG["token_desde"])).days
        if dias >= CFG["avisar_renovar_dias"]:
            avisar("renovar", f"🔑 Estrellados: la clave de Instagram caduca en {60 - dias} días. Renuévala (1 minuto, guía en Claude).", 24)
    guardar("vigia.json", E)

if __name__ == "__main__":
    main()
