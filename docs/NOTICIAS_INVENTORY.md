# Inventario del Ecosistema InformativoRaw

> Para reglas editoriales, marco AMARC/Kaplún/Walsh, pesos de `score_noticiabilidad_comunitaria` y filtros de ruido ver [`docs/EDITORIAL.md`](EDITORIAL.md) (fuente única de verdad). Para el detalle paso a paso y comandos del pasquín ver [`skills/pipeline-pasquin/SKILL.md`](../skills/pipeline-pasquin/SKILL.md).

## Componentes Principales (`src/informativo_raw/`)
| Módulo | Tipo | Uso en el Sistema | Estado |
|--------|------|-------------------|--------|
| `main.py` | Scraper paralelo | Recolecta 89 fuentes configuradas (84 activas) con `ThreadPoolExecutor`, source pooling y reporte en `runtime/source_health.json` | Activo |
| `source_policy.py` | Política de fuentes y tiers | Define `TIER_COMUNITARIAS`, `TIER_ZO`, `TIER_CABLES_*`, `TIER_FACTCHECK`, `TIER_MAINSTREAM`, `TIER_INFOBAE`, `TIER_SECUNDARIAS`, grupos económicos y confianza adaptativa | Activo |
| `storage/sqlite_store.py` | Persistencia SQLite | Administra `runtime/noticias.db` (modo WAL, migraciones, `articles`, `factchecks`, `filter_cache`) | Activo |
| `filter_engine.py` + `filter_keywords.yaml` | Motor de filtrado y scoring | Descarta ruido comercial, clickbait, deportes no argentinos y desinformación (Wardle & Derakhshan), y calcula `score_noticiabilidad_comunitaria` (ver `docs/EDITORIAL.md`) | Activo |
| `classifier/` | Clasificador NLP/reglas | Clasificación temática IPTC (`topic.py`) y geográfica (`geo.py`, `geo_data.py` con soporte spaCy opcional; excluye provincias del interior de `PROVINCIAL_AMBA`) | Activo |
| `dedup_engine.py` | Clustering temático | Agrupa noticias del mismo hecho entre múltiples medios por overlap léxico, sinónimos y entidades nombradas | Activo |
| `pasquin_data.py` + `pasquin_selection.py` | Orquestador de edición | Selección con `--perfil comunitario` por defecto (`--days 0`, `ROW_NUMBER()` por fuente, rotación MMR, limpieza de datelines ALL-CAPS), enriquecimiento en 2 niveles, diagnóstico y CLI HITL | Activo |
| `hitl.py` | Gate HITL SQLite | Persiste corridas (`hitl_runs`) y decisiones (`hitl_decisions`), aprobaciones y sellado criptográfico SHA-256 (`package_hash`) | Activo |
| `preview_enricher.py` + `preview_utils.py` + `sources/preview_matcher.py` | Enriquecimiento | Extracción en vivo (7 estrategias HTML) + fallback cross-source ("Fuentes de Fuentes") | Activo |
| `publisher/formatear_pasquin.py` + `formatear_whatsapp.py` + `formatear_utils.py` | Formateadores | Genera Mensaje 1 (noticias por sección sin numeración) y Mensaje 2 (`clima_smn.py` + `📎 FUENTES` + Cierre ANCLA) | Activo |
| `publisher/publish.py` | Publicador | Verifica autorización HITL (`package_hash`), divide mensajes largos por bloques y publica en Telegram + archivo HTML | Activo |
| `publisher/formatear_investigacion.py` | Pipeline MEPT | Investigación de hilos de X/Twitter vía `fxtwitter.py`, OCR (`ocr.py`), transcripción (`media.py`) y fuentes externas (`fetch_sources.py`) | Activo |
| `query.py` / `api.py` | Consulta CLI y REST | Búsqueda por fuente, grupo, keywords y endpoints FastAPI (`/api/v1/articles`, `/sources`, `/stats`) | Activo |

## Fuentes y Tiers Operativos (`source_policy.py` / `config/sources.py`)

Catálogo completo de líneas editoriales e ingesta en [`skills/noticias-fuentes/SKILL.md`](../skills/noticias-fuentes/SKILL.md).

| Tier | Ventana (`--days 0`) | Fuentes clave |
|------|----------------------|---------------|
| `TIER_COMUNITARIAS` (20 activas) | **96h** (procesos) | `TIEMPOAR` (cooperativa, WP REST API + fallback HTML), `FARCO`, `CANALABIERTO`, `LATINTA`, `ELGRITODELSUR`, `ENFANTTERRIBLE`, `RADIOGRAFICA`, `FMENTRANSITO`, `MUNDOGREMIAL`, `INFONEWS`, `ANRED`, `LAVACA`, `ANSOL`, `TIERRAVIVA`, `LATFEM`, `INFOGREMIALES`, `ELRESALTADOR`, `ELMEGAFONO`, `RESUMENLAT`, `REBELION` |
| `TIER_ZO` (14; 13 activas) | **96h** (procesos) | `ELCACTUS`, `EL1DIGITAL`, `NOFICCIONWEB`, `LACIUDAD`, `ANDIGITAL`, `UNMEDIO`, `VIVIELOESTE`, `ANTICIPOS`, `ZOESTE`, `PRIMPLANO`, `DIOESTE`, `ITUZAINGODIGITAL`, `ZONANORTE` (`OESTENOTI` pausada) |
| `SUR_GLOBAL_SOURCES` / `TIER_CABLES` | **96h** Sur Global / **48h** coyuntura | Sur Global: `PRENSALATINA`, `IPS_NOTICIAS`, `IPS_EN`, `PROGRESSIVEINTL`, `NODAL`, `RESUMENLAT`, `REBELION`. Cables/institucionales: `NA`, `EFE`, `BBCMUNDO`, `FRANCE24`, `DW`, `ALJAZEERA`, `GUARDIAN`, `CASAROSADA`, `DIPUTADOS_NOV`, `SENADO` |
| `TIER_FACTCHECK` (1) | **48h** | `CHEQUEADO` (sección `VERIFICACION` y cruce de fact-checks) |
| `TIER_MAINSTREAM` (14) + `TIER_INFOBAE` (1) | **48h** (coyuntura) | `CLARIN`, `PAGINA12`, `LANACION`, `AMBITO`, `PERFIL`, `ELDESTAPE`, `ELDIARIOAR`, `CRONICA`, `BAENEGOCIOS`, `C5N`, `LETRAP`, `LAGACETA`, `EUROPAPRESS`, `NODAL`, `INFOBAE` (máx. 1; acotados a contraste institucional en `--perfil comunitario`) |
| `TIER_SECUNDARIAS` (2) | **48h** | `RT`, `SPUTNIK` |

## Resumen del Flujo HITL del Pasquín
1. **Pre-selección (`status=review`)**: `pasquin_data.py --limit N --enrich --create-run --diagnose --json`
2. **Checkpoint 1 (selección humana)**: revisión de candidatos por sección, score y blindspots; elección de IDs.
3. **Aprobación en SQLite (`status=approved`)**: `pasquin_data.py --resume-run RUN_ID --approve-ids ID1,ID2,... --enrich --json`
4. **Checkpoint 2 (reescritura editorial)**: cruce de fuentes con `query.py`, ajuste a dato crudo y aprobación de textos.
5. **Formateo y sellado (`status=ready_to_publish`)**: `formatear_pasquin.py` genera Mensaje 1 y Mensaje 2 y guarda el `package_hash` SHA-256 en `HitlStore`.
6. **Checkpoint 3 (publicación)**: tras confirmación explícita del editor, `publish.py` verifica el `package_hash` y envía a Telegram (`status=published`).
