---
name: pipeline-editorial
description: Pipeline de nota editorial satirica — basada en noticias REALES de la BD. Estilo Barcelona (ironia fina) o Pais de Boludos (humor absurdo). Cargar cuando el usuario pida escribir una editorial.
---

# Pipeline /editorial — nota editorial satírica

> **Filosofía:** Basada en noticias REALES de la BD. Sátira política. Nunca inventar de cero.
> **Ejecutá los pasos de a UNO, desde la raíz del repositorio.** Preguntar en cada ⬆️ HITL.

---

## TLDR

1. Cargar skill ecosistema-medios-arg
2. Consultar BD -> mostrar noticias
3. Preguntar selección de noticias base
4. Preguntar estilo (Barcelona / Pais de Boludos)
5. LLM escribe la editorial
6. Mostrar + preguntar feedback
7. Preguntar archivar

---

## Pipeline detallado

### Paso 0 — Cargar skills

```
skill("ecosistema-medios-arg")
```

### Paso 1 — Consultar BD (bash directo)

```bash
.venv/bin/python query.py -n 5 -j
```

Mostrá los resultados al usuario (título + fuente + preview).

### Paso 2 — ⬆️ PREGUNTAR: selección de noticias base

**LLAMÁ a `question()`**:
"Estas son las últimas N noticias. ¿Cuáles querés usar de base para la editorial? (IDs separados por coma, o 'todas')"

**ESPERAR respuesta.**

### Paso 3 — ⬆️ PREGUNTAR: estilo

**LLAMÁ a `question()`**:
"¿Qué estilo preferís? ¿Barcelona (ironía fina) o País de Boludos (humor absurdo)?"

**ESPERAR respuesta.**

### Paso 4 — LLM escribe la editorial

Escribí la nota editorial cumpliendo estas reglas:
- Formato Telegram Markdown
- Basada únicamente en hechos reales verificados en la BD
- Prohibido satirizar tragedias personales o temas sensibles

### Paso 5 — ⬆️ PREGUNTAR: revisión

Mostrá la editorial completa al usuario.

**LLAMÁ a `question()`**:
"Esta es la editorial. ¿Querés modificar algo? ¿Cambiar tono, agregar o sacar secciones?"

**ESPERAR feedback.** Ajustá a mano. Repetí hasta aprobación.

### Paso 6 — ⬆️ PREGUNTAR: archivar

**LLAMÁ a `question()`**:
"¿Archivo la editorial? (por defecto sí)"

Si dice que sí o no responde:

```bash
mkdir -p docs/archivo/editorial && cat editorial.txt > docs/archivo/editorial/$(date +%Y-%m-%d)-editorial.txt
```

---

## Resumen de HITL /editorial

| # | Momento | Qué preguntar |
|---|---------|--------------|
| 1 | Paso 2 | "¿Cuáles querés usar de base?" |
| 2 | Paso 3 | "¿Barcelona o País de Boludos?" |
| 3 | Paso 5 | "¿Querés modificar algo?" |
| 4 | Paso 6 | "¿Archivo? (default sí)" |
