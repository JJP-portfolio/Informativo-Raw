# ADR-002: Pipeline SSOT en Skills Modulares

**Fecha:** 2026-07-09
**Contexto:** El pipeline `/pasquin` estaba definido en 5 archivos diferentes (noticias.md, config/commands/pasquin.md, opencode.json, AGENTS.md, publisher/opencode.json) con 5 versiones diferentes del mismo flujo. Cada cambio requería editar 5 archivos y nunca se actualizaban todos, causando inconsistencias.

**Decisión:** Cada pipeline tiene exactamente UNA definición en su skill correspondiente en `skills/pipeline-*/SKILL.md`. Los demás archivos (agentes locales y documentación) solo referencian el skill por nombre, sin redefinir los pasos.

**Consecuencias:**
- Un solo lugar para modificar el pipeline
- Todos los comandos y agentes referencian el mismo skill
- Carga bajo demanda con `skill()` (ahorro de tokens)
- El prompt del agente primario se redujo 69% (398 → 122 líneas)

**Alternativas consideradas:**
- Mantener el pipeline en noticias.md — monolito de 398 líneas cargado siempre
- Pipeline en archivo separado fuera del sistema de skills — no integrable con `skill()`

**Estado:** Implementado en v3.0.0. Skills creados: `pipeline-pasquin`, `pipeline-investigar`, `pipeline-editorial`.
