"""Piezas comunes del publicador y el vigía de @estrellados.news. Sin IA: solo la API oficial de Instagram y Telegram.
Secretos (nunca en el repo): IG_TOKEN, TELEGRAM_BOT_TOKEN, TELEGRAM_CHAT_ID como variables de entorno."""
import json, os, time, urllib.request, urllib.parse, urllib.error, datetime as dt
from zoneinfo import ZoneInfo
RAIZ = os.path.dirname(os.path.abspath(__file__))
CFG = json.load(open(os.path.join(RAIZ, "config.json"), encoding="utf-8"))
TZ = ZoneInfo(CFG["zona"])
# Dos tipos de clave (01/12/26): IGAA… = inicio de sesión de Instagram (graph.instagram.com, «me»);
# EAA… = inicio de sesión unificado/Facebook (graph.facebook.com, con el id de la cuenta de IG en vez de «me»).
_TOK = os.environ.get("IG_TOKEN", "")
MODO = os.environ.get("IG_MODO") or ("ig" if _TOK.startswith("IG") else "fb")
G = "https://graph.instagram.com/v21.0/" if MODO == "ig" else "https://graph.facebook.com/v21.0/"
IG_ID = str(CFG.get("ig_user_id", ""))
SECO = os.environ.get("SECO") == "1"   # prueba en seco: no llama a Instagram ni a Telegram

class ErrorIG(Exception):
    def __init__(self, err):
        self.err = err or {}
        super().__init__(f'{self.err.get("code","?")}: {self.err.get("message","sin mensaje")}'[:300])

def ahora():
    return dt.datetime.now(TZ)

def api(ruta, metodo="GET", **q):
    if SECO:
        print("SECO", metodo, ruta, {k: v for k, v in q.items() if k != "caption"}); return {"id": "seco", "status_code": "FINISHED", "data": []}
    q["access_token"] = os.environ["IG_TOKEN"]
    datos = urllib.parse.urlencode(q).encode()
    if MODO == "fb" and (ruta == "me" or ruta.startswith("me/")) and IG_ID:
        ruta = IG_ID + ruta[2:]
    url = G + ruta
    req = urllib.request.Request(url + ("?" + datos.decode() if metodo == "GET" else ""), data=None if metodo == "GET" else datos, method=metodo)
    try:
        return json.loads(urllib.request.urlopen(req, timeout=60).read())
    except urllib.error.HTTPError as e:
        try: raise ErrorIG(json.loads(e.read()).get("error"))
        except (ValueError, KeyError): raise ErrorIG({"message": f"HTTP {e.code}"})

def subir_video(contenedor, ruta_mp4):
    """Subida reanudable a Meta: el vídeo va directo desde el repo, sin URL pública."""
    if SECO: print("SECO subir", ruta_mp4); return
    datos = open(ruta_mp4, "rb").read()
    req = urllib.request.Request(f"https://rupload.facebook.com/ig-api-upload/v21.0/{contenedor}", data=datos, method="POST",
        headers={"Authorization": "OAuth " + os.environ["IG_TOKEN"], "offset": "0", "file_size": str(len(datos))})
    try:
        r = json.loads(urllib.request.urlopen(req, timeout=300).read())
    except urllib.error.HTTPError as e:
        raise ErrorIG({"message": f"subida de vídeo HTTP {e.code}: {e.read()[:200]!r}"})
    if not r.get("success", True): raise ErrorIG({"message": f"subida de vídeo: {r}"})

def tg(metodo, **q):
    """Llamada a la API del bot. Devuelve el «result» o None si falla."""
    tok = os.environ.get("TELEGRAM_BOT_TOKEN")
    if SECO or not tok: print("TG", metodo, {k: v for k, v in q.items() if k != "reply_markup"}); return None
    datos = urllib.parse.urlencode({k: (json.dumps(v) if isinstance(v, (dict, list)) else v) for k, v in q.items()}).encode()
    for i in range(3):
        try: return json.loads(urllib.request.urlopen(f"https://api.telegram.org/bot{tok}/{metodo}", datos, timeout=30).read()).get("result")
        except urllib.error.HTTPError as e:
            print("Telegram", metodo, e.code, e.read()[:200]); return None
        except Exception as e: print("Telegram falló:", e); time.sleep(5 * (i + 1))
    return None

def telegram(texto, botones=None):
    """Mensaje a Alberto. botones = [[("✅ Aprobar", "ok:id"), …]] → teclado en línea."""
    chat = os.environ.get("TELEGRAM_CHAT_ID")
    if not chat and not SECO: print("Sin Telegram:", texto); return None
    q = {"chat_id": chat, "text": texto, "disable_web_page_preview": "true"}
    if botones: q["reply_markup"] = {"inline_keyboard": [[{"text": t, "callback_data": d} for t, d in fila] for fila in botones]}
    if SECO: print("TELEGRAM>", texto, botones or ""); return None
    return tg("sendMessage", **q)

def leer(nombre, defecto):
    p = os.path.join(RAIZ, "estado", nombre)
    return json.load(open(p, encoding="utf-8")) if os.path.exists(p) else defecto

def guardar(nombre, datos):
    os.makedirs(os.path.join(RAIZ, "estado"), exist_ok=True)
    json.dump(datos, open(os.path.join(RAIZ, "estado", nombre), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
