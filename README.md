# Publicador, aprobaciones y vigía de @estrellados.news (sin IA, sin tu ordenador)

Qué hace: cada 10 minutos, GitHub (gratis) mira la cola. Si una pieza aprobada ya tiene su hora, la publica con la **API oficial de Instagram**. En la misma vuelta, el vigía revisa la cuenta y te escribe por **@EstrelladosBot** solo si pasa algo importante. No gasta tokens de Claude, no necesita tu PC encendido y no depende de que pulses «Add photo/video».

## Lo que haces tú, UNA sola vez (unos 15 minutos)

**1. Clave de Instagram (5 min)**
1. Entra en developers.facebook.com con tu Facebook → «Mis apps» → «Crear app» → nombre «Estrellados Publicador» → caso de uso **«Administrar mensajes y contenido en Instagram»** → Crear.
2. En la app: «Casos de uso» → Instagram → **«Configuración de la API con inicio de sesión de Instagram»** → apartado «Generar identificadores de acceso» → **«Añadir cuenta»** → entra con @estrellados.news y acepta SOLO instagram_business_basic e instagram_business_content_publish (v2, 03/12/26: nada de ads_*, mensajes ni Marketing API; una sola autorización, sin repetir intentos).
   - Si te pide que la cuenta tenga un rol: «Roles de la app» → «Añadir personas» → «Evaluador de Instagram» → estrellados.news. Después, en Instagram: Configuración → Apps y sitios web → Invitaciones de evaluador → Aceptar. Vuelve al paso 2.
3. Pulsa **«Generar identificador»** junto a la cuenta y cópialo (empieza por `IGAA…`, dura 60 días). No lo pegues en el chat.

**2. GitHub (5 min)**
1. Conecta GitHub a Claude: https://claude.ai/connect-github
2. Crea un repositorio en github.com/new: nombre **estrellados-social-media**, **Public** (así es gratis y Meta puede leer las imágenes), «Create repository».
3. Instala la app de Claude en ese repositorio: https://github.com/apps/claude/installations/select_target

**3. Guarda los 3 secretos en GitHub (3 min)**
En el repositorio: Settings → Secrets and variables → Actions → «New repository secret», tres veces:
| Nombre | Valor |
|---|---|
| `IG_TOKEN` | la clave `IGAA…` del paso 1 |
| `TELEGRAM_BOT_TOKEN` | la clave de @EstrelladosBot (la de @BotFather, la misma que pusiste en Ajustes del entorno) |
| `TELEGRAM_CHAT_ID` | tu número de chat (te lo da Claude en el hilo) |

Escribe «hecho» en el hilo. Claude sube el código, hace una prueba sin publicar nada y lo deja en marcha.

## Aprobar desde Telegram (01/12/26)
Cuando Claude deja una pieza en la cola, @EstrelladosBot te pregunta «¿Apruebas «título»? Sale a las HH:MM» con **✅ Aprobar** y **✏️ Cambiar**. Lo que pulses se recoge en la siguiente vuelta (10 min como mucho; GitHub a veces tarda algo más).
- ✅ → sale a su hora. ✏️ → el bot te pide qué cambiar en un mensaje; la pieza no sale y Claude ve tu nota en `estado/aprobaciones.json`.
- Si no respondes, 45 min antes te recuerda que sale sola (tu regla de ausencia del 24/11; se apaga con `"ausencia_sale_sola": false` en `config.json`).
- Si ya aprobaste en la app, Claude la encola con `--aprobada` y el bot no pregunta.

## Clave de Meta: dos tipos valen
- `IGAA…` (inicio de sesión de Instagram) → graph.instagram.com.
- `EAA…` (inicio de sesión unificado / Facebook, el que Meta da hoy a apps nuevas) → graph.facebook.com con la cuenta `ig_user_id` de `config.json`.
El código lo detecta solo. Al subir código, `diag.py` hace una prueba sin publicar (lee la cuenta, prepara un contenedor que caduca solo y escribe por Telegram) y deja el resultado en `estado/diagnostico.json`.

## Cómo funciona después
- **Publicar:** cuando una pieza está lista, Claude la mete en la cola con `encolar.py` (pendiente de tu ✅, o `--aprobada`) (pasa las imágenes a JPEG, comprueba proporción, peso y copy) y hace `git push`. GitHub la publica a su hora (13:30 o 21:00; GitHub puede retrasarse unos minutos). Los reels se suben directos a Meta; las imágenes, desde el propio repositorio.
- **Si falla:** reintenta una vez; si vuelve a fallar, te llega un 🚨 por Telegram con el motivo. Si pasan 3 h, no la publica sola.
- **Vigía (solo lo importante, cada aviso con enfriamiento):**
  - 🕐 No hay pieza en cola 90 min antes de una cita.
  - 🚨 Una cita no ha salido 30 min después de su hora.
  - 📉 Caída de seguidores de un 3 % o más (mínimo 10) en 24 h.
  - 💬 Pico de comentarios: 15 o más desde la última vuelta.
  - 📨 Pico de DM: 5 conversaciones nuevas o más.
  - 🔑 Clave caducada, o renovación a los 50 días.
- Umbrales y franjas: `config.json`. Estado: `estado/` (lo guarda el propio GitHub).

## Renovar la clave (cada 60 días, 1 minuto)
Repite el paso 1.3 (Generar identificador) y cambia el secreto `IG_TOKEN`. El vigía te avisa 10 días antes.

## Limitaciones
- Las stories con stickers, menciones o enlace, la música de la biblioteca de IG y fijar posts siguen siendo cosa del móvil (la API no lo permite).
- Las imágenes de la cola son públicas en GitHub unas horas antes de salir (con una dirección que nadie conoce).
