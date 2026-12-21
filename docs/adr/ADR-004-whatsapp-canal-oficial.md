# ADR-004: WhatsApp como Canal Oficial

**Fecha:** 2026-07-09
**Contexto:** WhatsApp fue agregado, deprecado, reactivado, eliminado y reincorporado varias veces en el pipeline `/pasquin`. La indecisión causó commits contradictorios, archivos zombie y confusión en la documentación.

**Decisión:** WhatsApp es un canal oficial secundario. El pipeline `/pasquin` incluye un paso opcional de envío a WhatsApp (paso 7, HITL: preguntar antes de enviar). El canal principal y único obligatorio es Telegram.

**Formato:** `src/informativo_raw/publisher/formatear_whatsapp.py` produce el mismo contenido que Telegram (Mensaje 1 y Mensaje 2 equivalente), adaptado al formato de WhatsApp (sin markdown complejo, bullets simples). El envío queda fuera del repositorio (difusión manual o integración externa del operador).

**Riesgo de ban:** Evaluado como muy bajo para 2-3 envíos/día a un grupo con modo "solo admins pueden enviar".

**Consecuencias:**
- El pipeline de Telegram corre siempre; WhatsApp es opcional (HITL pregunta)
- `formatear_whatsapp.py` se mantiene como formateador oficial
- La documentación refleja WhatsApp como canal secundario
- No hay futura indecisión: WhatsApp queda como canal oficial

**Alternativas consideradas:**
- Solo Telegram — ignorar el 30% de usuarios que prefieren WhatsApp
- WhatsApp Business API — requiere aprobación de Meta, facturación mensual
- Integración externa (n8n + cliente web de WhatsApp) — opcional fuera del repo, sin costo de API mensual

**Estado:** Implementado desde v2.10.0. WhatsApp es canal oficial secundario.
