# ADR-005: Ubicación de configuración de agentes y documentación del proyecto

**Fecha:** 2026-07-09
**Contexto:** La configuración global de agentes CLI (`AGENTS.md` y perfiles locales con permisos de máquina) vive en el entorno local del usuario, fuera del repositorio. A su vez, `informativo-raw-portfolio` necesita mantener versionada toda su documentación técnica, editorial y sus skills de dominio sin acoplarse a rutas locales ni a otros proyectos del entorno personal.

**Decisión:** Separar estrictamente configuración local de máquina y activos versionados del proyecto:
1. La configuración global de agentes y permisos locales queda fuera del repositorio (ver `.gitignore` para `.opencode/`).
2. Toda la documentación específica del proyecto vive en `docs/` (`EDITORIAL.md`, `NOTICIAS_INVENTORY.md`, `NOTICIAS_BIBLIO.md`, `AGENTS_CLASSIFICATION.md`, `NEWSLETTER.md` y `docs/adr/`).
3. Todas las skills operativas y de dominio del proyecto viven en `skills/*/SKILL.md`, referenciadas por nombre desde el agente local (`ADR-002`).

**Consecuencias:**
- El repositorio es portable y autocontenido: no contiene rutas absolutas de máquina ni permisos hardcodeados.
- Las skills y la documentación editorial se versionan junto al código que describen.
- No se duplican definiciones de pipeline entre el entorno local y el repo.

**Alternativas consideradas:**
- Versionar la configuración local de agentes dentro del repo (`config/agents/`) — acopla permisos y rutas de máquina personal al portfolio y colisiona en nombre con `src/informativo_raw/config/`.
- Duplicar archivos de documentación entre el entorno local y `docs/` — rompe la fuente única de verdad.

**Estado:** Implementada. Activos del proyecto versionados en `docs/` y `skills/`; configuración local de agentes fuera del repositorio.
