# ADR-001: Arquitectura de Subagentes y Bash

**Fecha:** 2026-07-09
**Contexto:** Los subagentes custom definidos en `opencode.json` (modo `subagent`) no tienen acceso a `bash` en OpenCode v1.17.15. Esto significa que no pueden ejecutar comandos python3, scripts ni herramientas del sistema. Inicialmente se intentó delegar la ejecución a subagentes mediante `task()`, pero los subagentes no podían ejecutar los comandos necesarios.

**Decisión:** El agente primario (`@noticias`, modo `primary`) ejecuta todos los comandos bash directamente. Los subagentes se usan exclusivamente para tareas que no requieren ejecución: análisis, clasificación, búsqueda de contexto, revisión editorial.

**Consecuencias:**
- El primario tiene un prompt más grande (debe incluir todos los comandos)
- Los subagentes están subutilizados pero la arquitectura es funcional
- No hay latencia extra de llamadas `task()` para ejecución
- Si OpenCode futuras versiones habilitan bash en subagentes, se puede reevaluar

**Alternativas consideradas:**
- **Opción B:** Usar `task(general)` como ejecutor — `general` tiene bash como built-in, pero no está especializado y pierde contexto del dominio noticias.
- **Opción C:** Crear subagentes con permisos específicos — requiere mucho trabajo y el beneficio sobre Opción A es dudoso.

**Estado:** Implementada desde el 7 Jul 2026. Pipeline funcional.
