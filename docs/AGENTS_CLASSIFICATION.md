# Clasificación de Agentes y Skills — InformativoRaw

## Agente Primario
| Agente | Ubicación | Modo | Responsabilidades |
|--------|-----------|------|-------------------|
| `noticias` | Configuración local de agentes (fuera del repo, ver `ADR-005`) | `primary` | Ejecuta el pipeline completo vía bash cargando skills modulares de `skills/*/SKILL.md` bajo demanda (`ADR-001`, `ADR-002`), respetando los checkpoints HITL persistidos en `HitlStore` (`hitl.py`). |

> **Nota arquitectónica (`ADR-001`):** Se eliminaron los antiguos subagentes `noticias-orquestador`, `noticias-reportero`, `noticias-revisor` y `noticias-enrich`. Toda la ejecución corre desde el agente primario `@noticias` cargando skills modulares con estructura `TLDR / EXPAND / FULL`.

## Skills del Ecosistema (14)

### Pipelines operativos (`skills/pipeline-*/SKILL.md`)
- `pipeline-pasquin` — Flujo paso a paso de `/pasquin` con `HitlStore` (`--create-run`, `--approve-ids`, rewrite, sellado SHA-256 y publicación).
- `pipeline-investigar` — Flujo MEPT ("Me Enteré Por Twitter") con `formatear_investigacion.py --raw` y crónica narrativa.
- `pipeline-editorial` — Flujo de nota editorial satírica basada en noticias reales de la BD.

### Periodismo, formatos y verificación
- `noticias-formatos` — Especificación de los 5 formatos de salida (Pasquín, Picadito radial, ANCLA, Cadena Informativa, Newsletter BIP).
- `noticias-anti-tautologia` — Reglas para titulares específicos con datos duros (cifras, nombres propios, hechos únicos).
- `noticias-fuentes` — Catálogo de fuentes, grupos empresarios y línea editorial.
- `periodismo-basico` — Pirámide invertida, 5W+H, géneros periodísticos y criterios de noticiabilidad.
- `periodismo-revolucionario` — Tradición Masetti (Prensa Latina) y Rodolfo Walsh (ANCLA, Cadena Informativa) + reglas del guion radial.
- `investigacion-formato-narrativo` — Estructura narrativa (inicio → conflicto → desenlace) y aislamiento de contenido no confiable (S1).

### Análisis de medios, clasificación y operaciones
- `ecosistema-medios-arg` — Mapa de medios argentinos, 6 teorías de la comunicación y glosario de operaciones periodísticas.
- `comunicacion-latinoamericana` — Teoría del Sur Global (Fals Borda, Freire, Beltrán, Kaplún, Mattelart, Ford, Schmucler).
- `categorizacion-iptc` — Taxonomía IPTC Media Topics (17 categorías top-level).
- `geo-noticias-argentina` — División política argentina (ISO 3166-2), AMBA y partidos/localidades de Zona Oeste.
- `devops-comandos` — Diagnóstico de `runtime/noticias.db`, `runtime/source_health.json` y timers systemd.
