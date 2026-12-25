# InformativoRaw — Ecosistema de scraping, IA y automatización de noticias

Sistema que recolecta noticias de **89 fuentes configuradas (83 activas)**
(agencias, medios nacionales, medios comunitarios/cooperativos y de Zona Oeste
del GBA), las clasifica por tema y geografía, y las distribuye en Telegram y
WhatsApp como pasquín. Incluye un pipeline de investigación de hilos de
X/Twitter (MEPT) con OCR y transcripción de audio, y un bot de suscripciones
con sistema de pagos.

Pipeline automatizado de recolección y preparación, con revisión humana
obligatoria antes de publicar. Más de **900 tests**.

## Componentes

| Módulo | Qué hace |
|--------|----------|
| `main.py` | Recolector paralelo: scrapea 89 fuentes configuradas (83 activas), deduplica y guarda en SQLite |
| `pasquin_data.py` | Selección editorial del pasquín (`--perfil comunitario` por defecto, ventanas diferenciadas, scoring y CLI HITL) |
| `filter_engine.py` | Filtro de calidad, ruido comercial y credibilidad (taxonomía Wardle & Derakhshan, scoring comunitario AMARC/Kaplún/Walsh, anti-clickbait) |
| `dedup_engine.py` | Deduplicación y clustering de noticias duplicadas entre medios |
| `classifier/` | Clasificación IPTC de tema + geografía (spaCy, vocabulario controlado) |
| `query.py` | Consulta por palabras clave, fuente, fecha, sección |
| `api.py` | API REST (FastAPI) sobre la base de noticias |
| `publisher/` | Formateo y publicación: pasquín Telegram, WhatsApp, clima SMN, MEPT |
| `sources/` | 20+ scrapers: RSS genérico (`rss_generic`), HTML con selectores, custom (`anred`, `casarosada`, `senado`, `tiempoar` vía WP API + fallback HTML) |
| `tests/` | Más de 900 tests de las funciones críticas |

## Arquitectura

```
                       ┌─────────────┐
  83 fuentes activas ─▶│   main.py   │ ──▶ SQLite (noticias.db)
                       └─────────────┘            │
                                                  ▼
                                         ┌──────────────────┐
                                         │ filter_engine.py │  calidad, ruido y scoring
                                         └──────────────────┘
                                                  │
                                                  ▼
                                         ┌──────────────────┐
                                         │ classifier/      │  tema IPTC + geografía
                                         └──────────────────┘
                                                  │
                                                  ▼
                                         ┌──────────────────┐
                                         │ publisher/       │  pasquín Telegram/WhatsApp
                                         └──────────────────┘
```

## Highlights

- **Perfil comunitario y cooperativo por defecto** (`--perfil comunitario`):
  prioriza medios comunitarios, cooperativos, sindicales, Zona Oeste y Sur
  Global, acotando el mainstream a contraste institucional. Aplica scoring
  editorial `score_noticiabilidad_comunitaria` apoyado en AMARC (*El cantar de
  las hormigas*), Kaplún y Walsh (procesos sociales, protagonismo popular,
  blindspots +18 pts y filtros de ruido comercial), ventana diferenciada
  (`--days 0`: 96h procesos / 48h coyuntura), partición SQL con `ROW_NUMBER()`
  por fuente para evitar crowd-out por volumen y rotación diversa sin sesgo
  alfabético. Están disponibles `--perfil equilibrado` y `--perfil cables`
  (`--alt-first` se mantiene como alias compatible).
- **MEPT (Me Enteré Por Twitter)**: `publisher/formatear_investigacion.py` +
  `fxtwitter.py` (API de X/Twitter) + `media.py` (OCR con tesseract + transcripción
  con whisper) + `fetch_sources.py` (búsqueda de fuentes externas).
- **Bot de suscripciones** (`publisher/bot_suscripciones.py`): validación de pagos
  por Mercado Pago, sistema de tiers según monto, activación por admin.
- **Clima nacional** (`publisher/clima_smn.py`): API pública del SMN, 5 regiones.
- **HITL editorial persistente** (`hitl.py`): revisión humana reanudable, decisiones
  idempotentes, hash SHA-256 del borrador y barrera obligatoria antes de publicar.

## Uso

```bash
python -m venv .venv
.venv/bin/pip install -e ".[dev,api,subscriptions,multimedia,nlp]"

python main.py            # wrapper compatible: scrapear todas las fuentes
python query.py           # wrapper compatible: ver lo que hay en la base
python api.py             # wrapper compatible: API REST en localhost
.venv/bin/pytest          # correr la suite de tests
```

El código de aplicación vive en `src/informativo_raw/`. Los scripts de la raíz
se conservan como wrappers de compatibilidad; el código nuevo debe importar
desde `informativo_raw`, no desde módulos de la raíz.

Los extras permiten instalar solo las capacidades necesarias:

- `api`: FastAPI y Uvicorn.
- `multimedia`: Whisper, OCR, imágenes y descarga de video.
- `subscriptions`: bots de Telegram y suscripciones.
- `nlp`: modelo y herramientas de spaCy.
- `dev`: tests, cliente HTTP, Playwright y herramientas de calidad.

El scraper programado por systemd deja un reporte de estado por fuente en
`runtime/source_health.json`. Allí cada fuente figura como `ok`, `empty`,
`error` u `omitted`, junto con artículos encontrados, artículos guardados y el
motivo de los errores u omisiones. El directorio `runtime/` contiene
únicamente datos operativos y no se versiona.

### Fuentes verificadas

- **Comunitarias, cooperativas y sindicales (`TIER_COMUNITARIAS`)**: se
  incorporaron con feeds verificados `FARCO`, `CANALABIERTO`, `LATINTA`,
  `ELGRITODELSUR`, `ENFANTTERRIBLE` y `RADIOGRAFICA` (RSS WordPress).
  `TIEMPOAR` (cooperativa de trabajadores) pasó de mainstream a este tier con
  scraper dedicado (`tiempoar.py`, WP REST API + fallback HTML), y
  `FMENTRANSITO` migró a `rss_generic` (`comunicacionsocial.org.ar/feed/`).
- **Zona Oeste del GBA (`TIER_ZO`)**: se sumaron `ELCACTUS`, `EL1DIGITAL`
  (UNLaM) y `NOFICCIONWEB` por RSS WordPress junto al resto de los portales
  locales.
- **Regionales**: `LAGACETA` (La Gaceta de Tucumán) está habilitada como fuente
  `mainstream` regional mediante el RSS oficial
  `https://feeds.feedburner.com/LaGacetaOnline` (cobertura del NOA, nacionales y
  deportes). Otras fuentes evaluadas en la misma revisión no se activaron:
  BioBioChile devolvió 404, La Jornada y El Nacional devolvieron 403, e InSight
  Crime publica principalmente en inglés.

## Flujo editorial HITL

La publicación no está conectada automáticamente al timer del scraper. El flujo
manual recomendado con `HitlStore` es:

```bash
# 1. Pre-seleccionar candidatos, diagnosticar descartes y abrir un run HITL (status=review)
.venv/bin/python pasquin_data.py --limit 20 --enrich --create-run --diagnose --json \
  > /tmp/pasquin.json

# 2. Aprobar explícitamente los IDs elegidos sobre el run (status=approved)
.venv/bin/python pasquin_data.py --resume-run RUN_ID --approve-ids ID1,ID2,... --enrich --json \
  > /tmp/pasquin.json

# Alternativa interactiva por tanda en terminal:
.venv/bin/python pasquin_data.py --limit 15 --review --review-batch --json \
  > /tmp/pasquin.json

# 3. Generar el borrador; conserva el run HITL y sella package_hash (status=ready_to_publish)
.venv/bin/python src/informativo_raw/publisher/formatear_pasquin.py \
  < /tmp/pasquin.json > runtime/publisher/borrador.txt

# 4. Inspeccionar sin enviar y publicar solo después de la aprobación
.venv/bin/python -m informativo_raw.publisher.publish --preview
.venv/bin/python -m informativo_raw.publisher.publish --solo-telegram
```

Las decisiones y estados se guardan en SQLite. Los estados son `review`,
`approved`, `ready_to_publish` y `published`. El publicador verifica que el
paquete —mensaje principal y segundo mensaje— sea exactamente el renderizado
después de la aprobación; si fue alterado o no tiene un run HITL aprobado, la
publicación se bloquea. Usá `publish.py --preview` para inspeccionar un borrador
sin ejecutar el gate ni enviar nada.

### Contrato editorial de salida

- El primer mensaje comienza con la fecha de la edición, incluye una cadena
  breve opcional y ordena las noticias por sección.
- Cada noticia tiene un título y, cuando existe, un copete limpiado. Los copetes
  se truncan en un límite seguro y no deben terminar en conectores o palabras
  incompletas.
- El primer mensaje respeta el límite de Telegram de 4096 caracteres.
- Si una edición supera ese límite, el publicador la divide en partes de hasta
  3900 caracteres, respetando líneas y bloques de noticias; nunca corta una
  noticia por la mitad cuando puede evitarlo.
- El segundo mensaje identifica la misma edición y contiene clima nacional
  cuando está disponible, fuentes y el cierre editorial fijo.
- Los titulares y copetes se normalizan en Unicode, se reparan casos
  inequívocos de mojibake y se descartan créditos incompletos o cortes
  semánticamente inválidos.
- Cuando se solicita `--enrich`, los artículos con copete vacío o corto se
  conservan como candidatos provisionales, se enriquecen desde su URL y luego
  vuelven a pasar el filtro estricto. Sin `--enrich`, un artículo sin copete
  verificable se descarta salvo las excepciones de fuentes locales/comunitarias.
- `--limit` es un objetivo de artículos finales válidos, no una garantía de
  rellenar con contenido de baja calidad: si el filtro, el enriquecimiento o la
  deduplicación reducen el conjunto, el JSON devuelve el déficit real.
- La aprobación HITL y su hash corresponden al paquete completo: primer mensaje
  y segundo mensaje. Cambiar cualquiera de los dos invalida la autorización.
- El estado `ready_to_publish` significa que el paquete fue renderizado y
  validado; no significa que haya sido enviado. El envío solo ocurre mediante
  `publish.py`.

## Documentación y skills

- [`docs/EDITORIAL.md`](docs/EDITORIAL.md): línea editorial, marco operativo AMARC/Kaplún/Walsh, pesos de `score_noticiabilidad_comunitaria` y filtros de ruido (fuente de verdad).
- [`docs/NOTICIAS_INVENTORY.md`](docs/NOTICIAS_INVENTORY.md): inventario de módulos, tiers operativos y resumen del flujo HITL.
- [`docs/NOTICIAS_BIBLIO.md`](docs/NOTICIAS_BIBLIO.md): bibliografía de comunicación, periodismo popular, desinformación y NLP.
- [`docs/NEWSLETTER.md`](docs/NEWSLETTER.md): formato y reglas anti-alucinación del newsletter semanal.
- [`docs/adr/`](docs/adr/): decisiones de arquitectura (`ADR-001` a `ADR-005`).
- [`skills/`](skills/): 14 skills modulares de pipelines (`pipeline-pasquin`, `pipeline-investigar`, `pipeline-editorial`), fuentes, formatos, taxonomía IPTC, geografía argentina y diagnóstico.

## Stack

Python · SQLite · FastAPI · spaCy · requests/BeautifulSoup · feedparser ·
python-telegram-bot · whisper · tesseract · pytest

## Licencia

**GNU GPL v3** — ver `LICENSE`. Software libre y de código abierto, con copyleft:
cualquier obra derivada debe distribuirse bajo la misma licencia y con el código
fuente disponible.

## Nota de privacidad

Este repo es un portfolio curado: los tokens, credenciales, aliases de pago,
links de canales y datos reales de producción fueron removidos. El proyecto
original corre 100% en Linux (Debian/Ubuntu/Arch/Artix) con systemd.
