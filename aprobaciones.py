#!/usr/bin/env python3
"""Aprobar por Telegram, sin IA (01/12/26). Corre en cada vuelta de GitHub, antes de publicar.py.
1. Lee lo que Alberto pulsó o escribió en @EstrelladosBot (getUpdates; solo su chat cuenta).
2. Por cada pieza de la cola con "requiere_ok" que aún no ha salido, le pregunta UNA vez:
   «¿Apruebas «título»? Sale a las HH:MM» con ✅ Aprobar / ✏️ Cambiar.
3. ✏️ → el bot pide qué cambiar; el siguiente texto queda como nota (estado «cambiar», no sale).
4. Si no responde, 45 min antes le recuerda que saldrá sola (regla de ausencia del 24/11).
Estado en estado/aprobaciones.json: {"offset", "esperando", "piezas": {id: {estado, nota, t, msg}}, "clips": [{file_id, autor, pie, mb, t, usado}]}."""
import glob, json, os, re, datetime as dt
from comun import RAIZ, CFG, TZ, tg, telegram, leer, guardar, ahora

E = leer("aprobaciones.json", {"offset": 0, "esperando": "", "piezas": {}})
P = E.setdefault("piezas", {})
CHAT = str(os.environ.get("TELEGRAM_CHAT_ID", ""))
HECHOS = leer("publicados.json", {})

def cola():
    out = {}
    for r in glob.glob(os.path.join(RAIZ, "cola", "*.json")):
        f = json.load(open(r, encoding="utf-8"))
        f["_hora"] = dt.datetime.fromisoformat(f["hora"]).replace(tzinfo=TZ)
        out[f["id"]] = f
    return out

def cerrar_botones(pid, texto):
    m = P.get(pid, {}).get("msg")
    if m: tg("editMessageText", chat_id=CHAT, message_id=m, text=texto)

def leer_respuestas(C):
    upd = tg("getUpdates", offset=E.get("offset", 0), timeout=0, allowed_updates=["message", "callback_query"]) or []
    for u in upd:
        E["offset"] = u["update_id"] + 1
        cb = u.get("callback_query")
        if cb:
            if str(cb.get("message", {}).get("chat", {}).get("id")) != CHAT: continue
            accion, _, pid = cb.get("data", "").partition(":")
            f = C.get(pid)
            if not f:
                tg("answerCallbackQuery", callback_query_id=cb["id"], text="Esa pieza ya no está en la cola."); continue
            if accion == "ok":
                P.setdefault(pid, {}).update(estado="aprobada", t=ahora().isoformat(timespec="minutes"))
                tg("answerCallbackQuery", callback_query_id=cb["id"], text="Aprobada ✅")
                cerrar_botones(pid, f"✅ Aprobada: «{f['titulo']}». Sale a las {f['_hora']:%H:%M} del {f['_hora']:%d/%m}.")
            elif accion == "cambia":
                P.setdefault(pid, {}).update(estado="cambiar", nota="", t=ahora().isoformat(timespec="minutes"))
                E["esperando"] = pid
                tg("answerCallbackQuery", callback_query_id=cb["id"], text="Dime qué cambiar")
                cerrar_botones(pid, f"✏️ «{f['titulo']}» queda parada: no sale hasta que Claude la cambie.")
                telegram(f"✏️ Escribe en un mensaje qué cambiarías de «{f['titulo']}». Lo verá Claude.")
            continue
        msg = u.get("message")
        # Buzón de clips (06/12/26): Alberto reenvía el vídeo cedido con el pie «@autor». Producción lo baja con getFile.
        doc = (msg or {}).get("document") or {}
        vid = (msg or {}).get("video") or (doc if str(doc.get("mime_type", "")).startswith("video/") else None)
        if msg and vid and str(msg.get("chat", {}).get("id")) == CHAT:
            pie = (msg.get("caption") or "").strip()
            autor = (re.findall(r"@[\w.]+", pie) or [""])[0]
            E.setdefault("clips", []).append({"file_id": vid["file_id"], "autor": autor, "pie": pie[:300], "mb": round(vid.get("file_size", 0) / 1e6, 1), "t": ahora().isoformat(timespec="minutes"), "usado": ""})
            if not autor: telegram("📹 Clip recibido, pero sin «@autor» en el pie. Reenvíalo con el @ de quien te lo cedió.")
            elif vid.get("file_size", 0) > 20e6: telegram(f"📹 Clip de {autor} recibido, pero pesa más de 20 MB y el bot no puede bajarlo. Mándalo recortado.")
            else: telegram(f"📹 Clip de {autor} guardado. Entra en el próximo reel que encaje, con crédito y Colab.")
            continue
        if msg and str(msg.get("chat", {}).get("id")) == CHAT and msg.get("text") and E.get("esperando"):
            pid = E["esperando"]; E["esperando"] = ""
            P.setdefault(pid, {}).update(nota=msg["text"][:1000])
            telegram("📝 Anotado. Claude lo verá en la cola (estado/aprobaciones.json) y en Tu mesa.")

def preguntar(C):
    n = ahora()
    rec = CFG["umbrales"].get("minutos_recordar_ok", 45)
    for pid, f in sorted(C.items(), key=lambda x: x[1]["_hora"]):
        if not f.get("requiere_ok") or (HECHOS.get(pid) or {}).get("ok") or f["_hora"] <= n: continue
        d = P.setdefault(pid, {})
        if not d.get("msg") and not d.get("estado"):
            r = telegram(f"🗂 ¿Apruebas «{f['titulo']}»? ({f['tipo']})\nSale a las {f['_hora']:%H:%M} del {f['_hora']:%d/%m}.",
                         [[("✅ Aprobar", f"ok:{pid}"), ("✏️ Cambiar", f"cambia:{pid}")]])
            if r: d["msg"] = r.get("message_id"); d["preguntada"] = n.isoformat(timespec="minutes")
        elif (not d.get("estado") and CFG.get("ausencia_sale_sola") and not d.get("recordada")
              and f["_hora"] - dt.timedelta(minutes=rec) <= n):
            telegram(f"⏰ Sin respuesta: «{f['titulo']}» sale sola a las {f['_hora']:%H:%M} (regla de ausencia). Pulsa ✏️ arriba si no quieres.")
            d["recordada"] = n.isoformat(timespec="minutes")

def main():
    if not CHAT: print("Sin TELEGRAM_CHAT_ID"); return
    C = cola()
    leer_respuestas(C)
    preguntar(C)
    guardar("aprobaciones.json", E)

if __name__ == "__main__":
    main()
