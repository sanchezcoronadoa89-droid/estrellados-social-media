#!/usr/bin/env python3
# Prueba técnica v2 (01/12/26): sin respuestas crudas de Meta en estado/.
"""Prueba sin publicar nada (se lanza al subir código o a mano). Comprueba la clave de Meta en los dos hosts,
los permisos, que se puede CREAR un contenedor (no se publica; caduca solo en 24 h) y Telegram.
Escribe estado/diagnostico.json (sin la clave) y manda el resultado por Telegram."""
import json, os, urllib.request, urllib.parse, urllib.error
from comun import CFG, MODO, IG_ID, telegram, guardar, ahora

TOK = os.environ.get("IG_TOKEN", "")
REPO = os.environ.get("GITHUB_REPOSITORY", ""); RAMA = os.environ.get("GITHUB_REF_NAME", "main")

def llamar(url, metodo="GET", **q):
    q["access_token"] = TOK
    d = urllib.parse.urlencode(q)
    try:
        req = urllib.request.Request(url + ("?" + d if metodo == "GET" else ""), data=None if metodo == "GET" else d.encode(), method=metodo)
        r = json.loads(urllib.request.urlopen(req, timeout=40).read())
        if isinstance(r, dict): r.pop("paging", None)   # los enlaces de paginación llevan la clave: nunca se guardan
        return {"ok": True, "r": r}
    except urllib.error.HTTPError as e:
        try: err = json.loads(e.read()).get("error", {})
        except Exception: err = {"message": f"HTTP {e.code}"}
        return {"ok": False, "error": {k: err.get(k) for k in ("code", "error_subcode", "type", "message")}}
    except Exception as e:
        return {"ok": False, "error": {"message": str(e)[:200]}}

def main():
    R = {"cuando": ahora().isoformat(timespec="minutes"), "tipo_clave": (TOK[:3] + "…") if TOK else "FALTA IG_TOKEN",
         "modo": MODO, "telegram_chat": bool(os.environ.get("TELEGRAM_CHAT_ID")), "telegram_bot": bool(os.environ.get("TELEGRAM_BOT_TOKEN"))}
    IG, FB = "https://graph.instagram.com/v21.0/", "https://graph.facebook.com/v21.0/"
    R["ig_me"] = llamar(IG + "me", fields="user_id,username,followers_count")
    R["fb_me"] = llamar(FB + "me", fields="id,name")
    R["fb_permisos"] = llamar(FB + "me/permissions")
    R["fb_cuenta_ig"] = llamar(FB + IG_ID, fields="username,followers_count,media_count")
    img = f"https://raw.githubusercontent.com/{REPO}/{RAMA}/diag/prueba.jpg"
    base = (IG + "me") if MODO == "ig" else (FB + IG_ID)
    R["contenedor_sin_publicar"] = llamar(base + "/media", "POST", image_url=img, caption="Prueba técnica, no se publica")
    R["comentarios"] = llamar(base + "/media", fields="id,comments_count", limit="1")
    if isinstance(R["fb_permisos"].get("r"), dict):
        R["fb_permisos"] = {"ok": True, "concedidos": [p["permission"] for p in R["fb_permisos"]["r"].get("data", []) if p.get("status") == "granted"]}
    leer_ok = R["ig_me"]["ok"] if MODO == "ig" else R["fb_cuenta_ig"]["ok"]
    crear_ok = R["contenedor_sin_publicar"]["ok"]
    R["veredicto"] = "listo" if leer_ok and crear_ok else ("lee pero no puede publicar" if leer_ok else "la clave no vale")
    cuenta = (R["ig_me"].get("r") or R["fb_cuenta_ig"].get("r") or {}).get("username", "?")
    txt = json.dumps(R, ensure_ascii=False)
    if TOK and TOK in txt: R = {"cuando": R["cuando"], "veredicto": R["veredicto"], "nota": "detalle omitido: contenía la clave"}
    guardar("diagnostico.json", R)
    telegram(f"🔧 Prueba del publicador (no se ha publicado nada)\nTelegram: ✅\nCuenta: @{cuenta} · leer {'✅' if leer_ok else '❌'} · preparar publicación {'✅' if crear_ok else '❌'}\nResultado: {R['veredicto']}.")
    print(R.get("veredicto"))

if __name__ == "__main__":
    main()
