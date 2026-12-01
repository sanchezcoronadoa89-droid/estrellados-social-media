#!/usr/bin/env python3
"""Aprobar por Telegram, sin IA (01/12/26). Corre en cada vuelta de GitHub, antes de publicar.py.
1. Lee lo que Alberto pulsó o escribió en @EstrelladosBot (getUpdates; solo su chat cuenta).
2. Por cada pieza de la cola con "requiere_ok" que aún no ha salido, le pregunta UNA vez:
   «¿Apruebas «título»? Sale a las HH:MM» con ✅ Aprobar / ✏️ Cambiar.
3. ✏️ → el bot pide qué cambiar; el siguiente texto queda como nota (estado «cambiar», no sale).
4. Si no responde, 45 min antes le recuerda que saldrá sola (regla de ausencia del 24/11).
Estado en estado/aprobaciones.json: {"offset", "esperando", "piezas": {id: {estado, nota, t, msg}}}."""
import glob, json, os, datetime as dt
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
