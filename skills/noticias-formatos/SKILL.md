---
name: noticias-formatos
description: Formatos de salida para noticias: pasquin, ANCLA, Cadena Informativa, picadito radial, newsletter semanal. Usar cuando te pidan generar un pasquin, picadito, newsletter o boletin.
---

# noticias-formatos

## TLDR
- 5 formatos de salida: Pasquín (Telegram/WhatsApp), Picadito radial, ANCLA, Cadena Informativa, Newsletter Semanal BIP
- El Pasquín SIEMPRE se genera con `formatear_pasquin.py` / `formatear_whatsapp.py` (sin numeración, sin caja ASCII, con `🔹 TITULO EN MAYÚSCULA` y Segundo Mensaje con Clima SMN + Fuentes + Cierre ANCLA)
- Verificar siempre contra `runtime/noticias.db` antes de entregar — NO inventar datos

## EXPAND

### Tabla rápida de formatos

| Formato | Uso | Extensión | Estilo |
|---------|-----|-----------|--------|
| **Pasquín (Telegram / WhatsApp)** | Diario, reenviable | 10-18 noticias | `🔹 TITULO` sin número, 7 secciones con emoji, 2do mensaje SMN + Fuentes + ANCLA |
| **Picadito radial** | Radio comunitaria (3-5 min) | 4-8 noticias | Guion: arranque → lead → narración → cierre |
| **ANCLA** | Cable factual seco | 1 noticia | Título MAYÚSCULA + cuerpo + fecha + fuente |
| **Cadena Informativa** | Ultrabreve reenviable | 1 idea | 1-2 líneas + "Reproduzca esta información" |
| **Newsletter BIP** | Semanal (sábados) | 5 secciones | Ver `docs/NEWSLETTER.md` |

### Reglas generales
- Texto plano, sin markdown complejo en el pasquín diario
- Datos precisos: cargo antes que nombre, cifras, lugares (5W+H)
- Cero títulos pelados: cada noticia del pasquín lleva un copete de 1–3 oraciones completas (mín. 60 caracteres) sin repetir el título
- Cierre con llamado a replicar (herencia ANCLA de Rodolfo Walsh)

## FULL

### 1. Pasquín Diario (Telegram y WhatsApp)
Generado obligatoriamente por `src/informativo_raw/publisher/formatear_pasquin.py` (y `formatear_whatsapp.py`). **No usa numeración (`1) 2)`) ni cajas ASCII.**

**Primer mensaje (Noticias):**
```
📰 INFORMATIVORAW — lunes 23/11/2026

📢 CADENA: Titular clave 1 | Titular clave 2 | Titular clave 3 | Titular clave 4


🇦🇷 NACIONALES

🔹 TITULO EN MAYÚSCULA
Cuerpo de 1 a 3 oraciones completas con datos verificables (5W+H), sin repetir el titular.


🏛️ PROVINCIAL / AMBA

🔹 TITULO EN MAYÚSCULA
Cuerpo informativo completo terminado en punto.


🌐 INTERNACIONALES

🔹 TITULO EN MAYÚSCULA
Cuerpo informativo completo terminado en punto.


📍 ZONA OESTE

🔹 TITULO EN MAYÚSCULA
Cuerpo informativo completo terminado en punto.


⚽ DEPORTES

🔹 TITULO EN MAYÚSCULA
Cuerpo informativo sobre deporte con participación argentina.
```

**Segundo mensaje (Clima SMN + Fuentes + Cierre ANCLA):**
```
📰 EDICIÓN: lunes, 23 de noviembre de 2026

🌤️ CLIMA NACIONAL
🏔️ NOA: Salta 25°C (Nublado) — Jujuy 27°C (Nublado) — Tucumán 27°C (Parc. nublado)
...
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
📎 FUENTES
• ANRED
• NA
• UNMEDIO

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
📢 INFORMATIVORAW
Información cruda para gente cocida
...
Reproduzca esta información, compártala, reenvíela, póngala a circular por todos los medios a su alcance.
Nueve de cada diez están esperando este informativo.
El terror se basa en la incomunicación. Rompa el aislamiento.
```

### 2. Picadito radial (guion de radio)
```
CORTINA DE APERTURA [música, 10s]
LOCUTOR: Saludo + titular del día
NOTICIA 1 (~30-40s)
  ARRANQUE: Frase que capta atención
  LEAD: Qué + Quién + Dónde + Cuándo (esencial)
  NARRACIÓN: Cómo + Por qué (3-4 oraciones)
  CIERRE: Dato clave o info movilizadora
CORTINA DE TRANSICIÓN [2-3s]
```

**Reglas radio:** Voz activa, frases 20-25 palabras máx, palabras cortas, pasado > presente, cargo + nombre, cifras redondeadas.

### 3. ANCLA
```
TITULO EN MAYUSCULA: Cuerpo del hecho. Datos duros.
Fuente: [fuente real]. [Día] de [mes] de [año]. ANCLA.
```

### 4. Cadena Informativa
```
CADENA INFORMATIVA: [Hecho en 1-2 líneas].
---
Reproduzca esta información por los medios a su alcance.
Nueve de cada diez la estarán esperando.
```

### 5. Newsletter Semanal BIP
Para resumen semanal con criterio de Agenda Setting y triangulación de 3+ fuentes. Ver `docs/NEWSLETTER.md` para el formato exacto.
