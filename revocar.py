#!/usr/bin/env python3
"""Anula la clave de Meta actual (IG_TOKEN): DELETE /me/permissions quita todos los permisos de la app al usuario
y la clave deja de valer. Comprueba después que ya no sirve. Solo guarda códigos de resultado, nunca la clave."""
import json, os, urllib.request, urllib.parse, urllib.error
from comun import guardar, ahora, telegram
TOK = os.environ.get("IG_TOKEN", "")
FB = "https://graph.facebook.com/v21.0/"

def llamar(ruta, metodo="GET"):
    url = FB + ruta + "?" + urllib.parse.urlencode({"access_token": TOK})
    try:
        r = json.loads(urllib.request.urlopen(urllib.request.Request(url, method=metodo), timeout=40).read())
        return {"ok": True, "r": r if isinstance(r, bool) or not isinstance(r, dict) else {k: v for k, v in r.items() if k in ("success", "id")}}
    except urllib.error.HTTPError as e:
        try: err = json.loads(e.read()).get("error", {})
        except Exception: err = {}
        return {"ok": False, "code": err.get("code"), "subcode": err.get("error_subcode"), "msg": (err.get("message") or f"HTTP {e.code}")[:120]}

R = {"cuando": ahora().isoformat(timespec="minutes"), "revocar": llamar("me/permissions", "DELETE"), "comprobar": llamar("me")}
R["anulada"] = not R["comprobar"]["ok"]
txt = json.dumps(R)
if TOK and TOK in txt: R = {"cuando": R["cuando"], "anulada": R["anulada"]}
guardar("revocacion.json", R)
telegram("🔒 Clave de Meta filtrada: " + ("ANULADA ✅. Genera una nueva y cámbiala en GitHub (secreto IG_TOKEN)." if R["anulada"] else "no se pudo anular ❌. Claude te dirá qué hacer."))
print("anulada" if R["anulada"] else "NO anulada")
