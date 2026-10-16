# InformativoRaw — Ecosistema de scraping, IA y automatización de noticias

Sistema que recolecta noticias de ~50 fuentes (agencias, medios nacionales, medios
comunitarios y de Zona Oeste del GBA), las clasifica por tema y geografía, y las
distribuye en Telegram y WhatsApp como pasquín. Incluye un pipeline de
investigación de hilos de X/Twitter (MEPT) con OCR y transcripción de audio, y un
bot de suscripciones con sistema de pagos.

Pipeline automatizado de recolección y preparación, con revisión humana obligatoria
antes de publicar. Más de **800 tests**.

## Componentes

| Módulo | Qué hace |
|--------|----------|
| `main.py` | Recolector paralelo: scrapea ~50 fuentes, deduplica y guarda en SQLite |
| `pasquin_data.py` | Consulta y selección de artículos para el pasquín del día |
| `filter_engine.py` | Filtro por calidad y credibilidad (taxonomía Wardle & Derakhshan, scoring por fuente, anti-clickbait) |
| `dedup_engine.py` | Deduplicación y clustering de noticias duplicadas entre medios |
| `classifier/` | Clasificación IPTC de tema + geografía (spaCy, vocabulario controlado) |
| `query.py` | Consulta por palabras clave, fuente, fecha, sección |
| `api.py` | API REST (FastAPI) sobre la base de noticias |
| `publisher/` | Formateo y publicación: pasquín Telegram, WhatsApp, clima SMN, MEPT |
| `sources/` | 20+ scrapers: RSS genérico, HTML con selectores, custom (anred, casarosada, senado, fm_transito) |
| `tests/` | 800+ tests de las funciones críticas |

## Arquitectura

```
                     ┌─────────────┐
  ~50 fuentes  ───▶ │   main.py   │ ──▶ SQLite (noticias.db)
                     └─────────────┘          │
                                             ▼
                                    ┌──────────────────┐
                                    │ filter_engine.py │  filtro calidad/credibilidad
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

- **MEPT (Me Enteré Por Twitter)**: `publisher/formatear_investigacion.py` +
  `fxtwitter.py` (API de X/Twitter) + `media.py` (OCR con tesseract + transcripción
  con whisper) + `fetch_sources.py` (búsqueda de fuentes externas).
- **Bot de suscripciones** (`publisher/bot_suscripciones.py`): validación de pagos
  por Mercado Pago, sistema de tiers según monto, activación por admin.
- **Clima nacional** (`publisher/clima_smn.py`): API pública del SMN, 5 regiones.
- **HITL editorial persistente** (`hitl.py`): revisión humana reanudable, decisiones
  idempotentes, hash del borrador y barrera obligatoria antes de publicar.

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

## Flujo editorial HITL

La publicación no está conectada automáticamente al timer del scraper. El flujo
manual recomendado es:

```bash
# 1. Seleccionar candidatos y revisarlos por tanda
.venv/bin/python pasquin_data.py --limit 15 --review --review-batch --json \
  > /tmp/pasquin.json

# 2. Generar el borrador; conserva el run HITL y lo deja listo para publicar
.venv/bin/python src/informativo_raw/publisher/formatear_pasquin.py \
  < /tmp/pasquin.json > runtime/publisher/borrador.txt

# 3. Si la revisión se interrumpe, reanudar usando el ID informado por stderr
.venv/bin/python pasquin_data.py --resume-run RUN_ID --json \
  > /tmp/pasquin.json

# 4. Publicar solo después de la aprobación
.venv/bin/python -m informativo_raw.publisher.publish
```

Las decisiones y estados se guardan en SQLite. Los estados son `review`,
`approved`, `ready_to_publish` y `published`. El publicador verifica que el
paquete —mensaje principal y segundo mensaje— sea exactamente el renderizado
después de la aprobación; si fue alterado o no tiene un run HITL aprobado, la
publicación se bloquea. Usá `publish.py --preview` para inspeccionar un borrador
sin ejecutar el gate ni enviar nada.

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
