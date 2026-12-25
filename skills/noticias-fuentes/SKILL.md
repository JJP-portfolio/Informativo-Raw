---
name: noticias-fuentes
description: Catalogo actualizado de fuentes de noticias con linea editorial, tipo y cobertura. Usar cuando necesites identificar la linea editorial de una fuente, agrupar fuentes por tipo, o decidir que fuentes incluir.
---

# noticias-fuentes

## TLDR
- Catalogo de ~115+ fuentes en 11 grupos y mapa operativo de tiers de `source_policy.py` (89 fuentes configuradas en `config/sources.py`, 83 activas)
- `pasquin_data.py` usa `--perfil comunitario` y ventana diferenciada `--days 0` (96h procesos / 48h coyuntura) por defecto — ver `docs/EDITORIAL.md` para scoring, perfiles y filtros de ruido
- `TIER_COMUNITARIAS` (20 activas): incluye `TIEMPOAR` (cooperativa), `FARCO`, `CANALABIERTO`, `LATINTA`, `ELGRITODELSUR`, `ENFANTTERRIBLE` y `RADIOGRAFICA`; `TIER_ZO` (14; 13 activas): suma `ELCACTUS`, `EL1DIGITAL` y `NOFICCIONWEB`
- Télam: DEFUNCT cerrada por Milei (Decreto 548/2024)
- Usar para decidir que fuentes incluir, auditar diversidad estructural, comparar coberturas o identificar sesgos

## EXPAND

### Grupos de fuentes (resumen)

| Grupo | Cantidad | Ejemplos | Linea general |
|-------|----------|----------|---------------|
| Comunitarios / cooperativos / sindicales (`TIER_COMUNITARIAS`) | 20 activas | FARCO, TIEMPOAR, CANALABIERTO, RADIOGRAFICA, FMENTRANSITO, ANRED, LAVACA, ANSOL, INFONEWS, LATINTA, ELGRITODELSUR, ENFANTTERRIBLE, TIERRAVIVA, LATFEM, INFOGREMIALES, MUNDOGREMIAL | Popular / cooperativa / sindical / DDHH |
| Zona Oeste (`TIER_ZO`) | 14 (13 activas) | ELCACTUS, EL1DIGITAL, NOFICCIONWEB, UNMEDIO, LACIUDAD, PRIMPLANO, VIVIELOESTE, ANTICIPOS, DIOESTE, ITUZAINGODIGITAL | Local, territorial, servicio (con filtro SEO) |
| Agencias wire y Sur Global (`TIER_CABLES`) | 12+ | NA, AP, EFE, PRENSALATINA, IPS_NOTICIAS, IPS_EN, MERCOPRESS | Factual / perspectiva Sur Global |
| Servicios publicos intl. y alternativos globales | 15+ | BBCMUNDO, FRANCE24, DW, ALJAZEERA, GUARDIAN, DEMOCRACYNOW, GLOBALVOICES | Segun pais / independiente |
| Mainstream argentino (`TIER_MAINSTREAM` + `TIER_INFOBAE`) | 12 | CLARIN, PAGINA12, LANACION, INFOBAE, C5N, AMBITO, PERFIL, ELDESTAPE, ELDIARIOAR, CRONICA, BAENEGOCIOS, LETRAP | Contraste institucional acotado (3–4 notas en `--perfil comunitario`) |
| Latinoamericanas | 7 | ANDINA, AVN, COLPrensa, UYPRESS, ABI, RESUMENLAT, NODAL | Estatales / cooperativas / regionales |
| Regionales argentinas | 12 | LACAPITAL, LAVOZ, RIONEGRO, LAGACETA | Provinciales (excluidas de `PROVINCIAL_AMBA`) |
| Investigacion | 8 | OCCRP, ICIJ, CIPER, CONNECTAS | Sin fines de lucro |
| Fact-checking (`TIER_FACTCHECK`) | 5 | CHEQUEADO, AFP FACTUAL, FACT CHEQUEADO | Verificacion |
| Datos/academia | 6 | SCIELO, CEPAL, OWID, LATINOBAROMETRO | Datos abiertos |
| Pago | 6 | BLOOMBERG, FACTIVA, LEXISNEXIS | Suscripcion |

### Piramide operativa (`source_policy.py` / `pasquin_selection.py`)

Resumen por tier operativo *(ver `docs/EDITORIAL.md` para pesos de `score_noticiabilidad_comunitaria`, filtros de ruido y reglas de rotación)*:

| Tier operativo | Ventana (`--days 0`) | Rol en `--perfil comunitario` (default) |
|----------------|----------------------|-----------------------------------------|
| `TIER_COMUNITARIAS` (20) | **96h** (procesos) | Nucleo principal junto a ZO y Sur Global (~65–70% combinado) |
| `TIER_ZO` (14; 13 activas) | **96h** (procesos) | Cobertura territorial del Oeste del GBA |
| Sur Global (`SUR_GLOBAL_SOURCES`) | **96h** (procesos) | Agenda internacional no hegemonica; elegibles para blindspot |
| `TIER_FACTCHECK` (`CHEQUEADO`) | **48h** | Verificacion de datos (seccion `VERIFICACION`) |
| `TIER_CABLES_ES` / `TIER_CABLES_EN` | **48h** (coyuntura) | Referencia factual de coyuntura e internacional |
| `TIER_MAINSTREAM` (14) + `TIER_INFOBAE` (1) | **48h** (coyuntura) | Contraste institucional acotado a 3–4 notas (`INFOBAE` max. 1) |
| `TIER_SECUNDARIAS` (`RT`, `SPUTNIK`) | **48h** | Prioridad baja / respaldo |

### Fuentes por linea editorial (espectro rapido)

| Derecha | Centro / Agencias | Progresista / Comunitario / Popular |
|---------|-------------------|-------------------------------------|
| INFOBAE, LANACION, CLARIN | AP, EFE, BBCMUNDO, FRANCE24 | FARCO, RADIOGRAFICA, FMENTRANSITO, TIEMPOAR |
| AMBITO, PERFIL, CRONICA | NA, GUARDIAN, ELDIARIOAR | CANALABIERTO, INFOGREMIALES, MUNDOGREMIAL |
| BLOOMBERG, DOWJONES | EUROPAPRESS, IPS_NOTICIAS | ANRED, INFONEWS, LAVACA, ANSOL, TIERRAVIVA |
| Urgente24 | LETRAP, CHEQUEADO | LATINTA, ELGRITODELSUR, ENFANTTERRIBLE, LATFEM |
| | | PAGINA12, C5N, ELDESTAPE, PRENSALATINA, RESUMENLAT, REBELION |

## FULL

### Agencias de noticias (wire services)
| Codigo | Nombre | Linea editorial | Tipo |
|--------|--------|-----------------|------|
| NA | Noticias Argentinas | Unica agencia argentina activa | Cable |
| AP | Associated Press | Agencia estadounidense, gold standard | Cable (miembro) |
| EFE | EFE | Agencia espanola, servicio publico | Cable (estatal) |
| PRENSALATINA | Prensa Latina | Cubana, perspectiva del sur global | Cable (estatal) |
| IPS | Inter Press Service | Agencia del Sur Global, desarrollo y DDHH. Fundada 1964. | Cable (cooperativa, gratuita) |
| MERCOPRESS | MercoPress | Uruguay, cubre Mercosur y Atlantico Sur en ingles | Cable (gratuita) |
| REUTERS | Reuters | (bloqueado DataDome) | Cable (pago) |
| AFP | AFP | (bloqueado subscription, fact-check gratuito) | Cable |
| DPA | DPA | Alemana, (bloqueado) | Cable |

### Latin American agencies
| Codigo | Nombre | Linea editorial | Pais |
|--------|--------|-----------------|------|
| ANDINA | Agencia Andina | Estatal peruana, factual | Peru |
| ABI | Agencia Boliviana de Informacion | Estatal boliviana (en reestructuracion) | Bolivia |
| AVN | Agencia Venezolana de Noticias | Estatal venezolana, pro-Bolivariana | Venezuela |
| COLPrensa | Colprensa | Cooperativa colombiana, ~100 noticias/dia | Colombia |
| UYPRESS | UY Press | Privada uruguaya, factual | Uruguay |
| TELAM | Télam | **DEFUNCT** — cerrada DNU 70/2023, Decreto 548/2024 | Argentina |

### Servicios publicos internacionales
| Codigo | Nombre | Linea editorial |
|--------|--------|-----------------|
| BBCMUNDO | BBC Mundo | Servicio publico britanico |
| FRANCE24 | France 24 | Servicio publico frances |
| DW | Deutsche Welle | Servicio publico aleman |
| ALJAZEERA | Al Jazeera | Qatar, perspectiva del sur global |
| XINHUA | Xinhua | Agencia estatal china |
| TASS | TASS | Agencia estatal rusa |
| GUARDIAN | The Guardian | Reino Unido, centro-izquierda |
| KYODO | Kyodo News | Agencia japonesa |
| YONHAP | Yonhap News | Agencia de Corea del Sur, publica |
| ANSA | ANSA | Agencia italiana |
| EURAPRESS | Europa Press | Privada espanola, centro-derecha |
| DIPLOMAT | The Diplomat | Asia-Pacifico |
| MIDDLEEASTEYE | Middle East Eye | Medio Oriente |
| RT | RT | Rusia, (bloqueado?) |
| SPUTNIK | Sputnik | Rusia, (bloqueado?) |

### Mainstream argentino (`TIER_MAINSTREAM` y `TIER_INFOBAE`)
> **Nota de reclasificacion:** `TIEMPOAR` (Tiempo Argentino, cooperativa de trabajadores) fue reclasificado a `TIER_COMUNITARIAS`. En `--perfil comunitario` (default), el mainstream queda acotado a 3–4 notas de contraste institucional.

| Codigo | Medio | Linea editorial |
|--------|-------|-----------------|
| CLARIN | Clarin | Centro-derecha, Grupo Clarin |
| PAGINA12 | Pagina12 | Progresista, Grupo Octubre |
| LANACION | La Nacion | Derecha liberal-conservadora |
| INFOBAE | Infobae | Derecha liberal, mileista (`TIER_INFOBAE`, max. 1) |
| C5N | C5N | Progresista oposicion, Grupo Indalo |
| ELDESTAPE | El Destape | Progresista, investigacion |
| ELDIARIOAR | elDiarioAR | Centro-progresista, independiente |
| AMBITO | Ambito Financiero | Liberal, economia |
| PERFIL | Perfil | Centro-liberal, Grupo Perfil |
| CRONICA | Cronica | Sensacionalista popular, Grupo Olmos |
| BAENEGOCIOS | BA Negocios | Centro, economia |
| LETRAP | Letra P | Centro, analisis politico |

### Regionales argentinas
> Las noticias de provincias del interior quedan **excluidas de `PROVINCIAL_AMBA`** (reservada exclusivamente a PBA/AMBA) y clasifican en `NACIONALES` o `GENERAL` segun alcance.

| Codigo | Medio | Cobertura | Linea |
|--------|-------|-----------|-------|
| LACAPITAL | La Capital | Rosario, Santa Fe | Centrista, fundado 1867 |
| ELDIA | El Dia | La Plata, PBA | Centrista, fundado 1884 |
| LAVOZ | La Voz del Interior | Cordoba | Centrista, Grupo Clarin |
| LOSANDES | Los Andes | Mendoza, Cuyo | Centrista |
| LAGACETA | La Gaceta | Tucuman, NOA | Centrista |
| RIONEGRO | Diario Rio Negro | Rio Negro, Patagonia | Centrista, fundado 1912 |
| ELTRIBUNO | El Tribuno | Salta, Jujuy, NOA | Centrista-popular |
| ELLIBERAL | El Liberal | Santiago del Estero | Centrista, fundado 1898 |
| ELANCASTI | El Ancasti | Catamarca | Centrista |
| DIARIOCUYO | Diario de Cuyo | San Juan | Centrista (adquirido por Los Andes 2025) |
| UNO | Diario UNO | Entre Rios / Mendoza | Centrista |
| ELCORDILLERANO | El Cordillerano | Bariloche, Patagonia | Local |

### Zona Oeste ampliado (`TIER_ZO`)
> Ventana de **96h** con `--days 0`. El filtro `es_guia_compra_seo()` se aplica tambien sobre `TIER_ZO` para descartar guias SEO comerciales de portales locales.

| Codigo | Medio | Cobertura | Ingesta / Estado |
|--------|-------|-----------|------------------|
| ELCACTUS | El Cactus | Moron, Ituzaingo, Hurlingham, Merlo (Zona Oeste) | **Nueva en `TIER_ZO`** (RSS WordPress: `elcactus.com.ar/feed/`) |
| EL1DIGITAL | El1 Digital / UNLaM | La Matanza y Zona Oeste (Univ. Nacional de La Matanza) | **Nueva en `TIER_ZO`** (RSS WordPress: `el1.com.ar/feed/`) |
| NOFICCIONWEB | No Ficcion Web | La Matanza y Zona Oeste | **Nueva en `TIER_ZO`** (RSS WordPress: `noficcionweb.com.ar/feed/`) |
| UNMEDIO | Un/Medio | Moron y Zona Oeste | LocalSource + enricher |
| VIVIELOESTE | Vivi el Oeste | Zona Oeste del GBA | LocalSource + enricher |
| ANTICIPOS | Diario Anticipos | Moron, Hurlingham, Ituzaingo | RSS WordPress |
| ZOESTE | Zona Oeste Diario | Castelar, Moron | LocalSource + enricher |
| OESTENOTI | Oeste Noticias | Merlo, Ituzaingo, Hurlingham | Pausada (403) |
| PRIMPLANO | Primer Plano Online | Castelar, Moron, Merlo, Ituzaingo | LocalSource + enricher |
| DIOESTE | El Diario Oeste | Moron, Ituzaingo, Merlo | RSS |
| LACIUDAD | Diario La Ciudad | Ituzaingo, Moron, Merlo, Hurlingham | **Migrada a RSS** (`laciudadweb.com.ar/rss/`) |
| ITUZAINGODIGITAL | Ituzaingo Digital | Ituzaingo y Zona Oeste | RSS |
| ANDIGITAL | ANDigital | Provincia BA, Ramos Mejia, La Matanza | **Reparada** (`a[href*='/nota/']`) |
| ZONANORTE | Zona Norte Diario | Zona Norte + Zona Oeste, Tres de Febrero | LocalSource + enricher |

### Comunitarios, cooperativos y sindicales (`TIER_COMUNITARIAS`)
> Ventana de **96h** con `--days 0`. Base estructural prioritaria de `--perfil comunitario` y elegibles para deteccion de blindspots (**+18 pts**).

| Codigo | Medio | Red / Perfil | Ingesta / Estado |
|--------|-------|--------------|------------------|
| TIEMPOAR | Tiempo Argentino | Cooperativa de trabajadores (DDHH, politica, sociedad) | **Reclasificado a `TIER_COMUNITARIAS`** (WP REST API + fallback HTML) |
| FARCO | Agencia FARCO | Foro Argentino de Radios Comunitarias | **Nueva en `TIER_COMUNITARIAS`** (RSS WordPress: `agencia.farco.org.ar/feed/`) |
| CANALABIERTO | Canal Abierto | Periodismo sindical y popular | **Nueva en `TIER_COMUNITARIAS`** (RSS WordPress: `canalabierto.com.ar/feed/`) |
| LATINTA | La Tinta | Medio cooperativo de Cordoba | **Nueva en `TIER_COMUNITARIAS`** (RSS WordPress: `latinta.com.ar/feed/`) |
| ELGRITODELSUR | El Grito del Sur | Medio autogestivo/cooperativo (comunicacion popular y DDHH) | **Nueva en `TIER_COMUNITARIAS`** (RSS WordPress: `elgritodelsur.com.ar/feed/`) |
| ENFANTTERRIBLE | Enfant Terrible | Medio autogestivo de Cordoba | **Nueva en `TIER_COMUNITARIAS`** (RSS WordPress: `enfantterrible.com.ar/feed/`) |
| RADIOGRAFICA | Radio Grafica | FM 89.3, cooperativa/sindical grafica (red FARCO) | **Nueva en `TIER_COMUNITARIAS`** (RSS WordPress: `radiografica.org.ar/feed/`) |
| FMENTRANSITO | FM En Transito | Radio comunitaria Zona Oeste (FM 93.9, cooperativa) | **Migrada a RSS** (`comunicacionsocial.org.ar/feed/`) |
| INFONEWS | Infonews | Periodismo cooperativo (FATPREN) | **Reparada** (HTML limpio + enricher) |
| MUNDOGREMIAL | Mundo Gremial | Agenda sindical y laboral nacional/internacional | **Reparada** (HTML + UTF-8) |
| INFOGREMIALES | InfoGremiales | Actualidad sindical argentina | RSS |
| LATFEM | LatFem | Periodismo feminista y de DDHH | RSS |
| ANRED | ANRed | Agencia de noticias popular, alternativa y autogestiva | Scraper propio + enricher |
| LAVACA | Lavaca / Revista MU | Cooperativa / UMA (feminismos, DDHH, procesos sociales) | RSS WordPress |
| ANSOL | ANSOL | Agencia de Noticias del Cooperativismo y economia social | RSS propio |
| TIERRAVIVA | Agencia Tierra Viva | Agroecologia, bienes comunes, ambiente y DDHH (UMA) | RSS WordPress |
| ELRESALTADOR | El Resaltador (Cordoba) | Medio autogestivo (RMD) | RSS WordPress |
| ELMEGAFONO | El Megafono (Cordoba) | Medio popular (RMD) | RSS WordPress |
| RESUMENLAT | Resumen Latinoamericano | Alternativo latinoamericano y geopolitica del Sur Global | RSS WordPress |
| REBELION | Rebelion | Alternativo internacional, movimientos sociales y ecologia | HTML scraping |

### Fuentes reparadas y migradas (referencia tecnica)
| Codigo | Tier | Cambio implementado |
|--------|------|---------------------|
| `TIEMPOAR` | `TIER_COMUNITARIAS` | Reclasificado desde mainstream; ingesta via WP REST API + fallback HTML |
| `FMENTRANSITO` | `TIER_COMUNITARIAS` | Migrado a RSS (`comunicacionsocial.org.ar/feed/`) |
| `LACIUDAD` | `TIER_ZO` | Migrado a RSS (`laciudadweb.com.ar/rss/`) |
| `MUNDOGREMIAL` | `TIER_COMUNITARIAS` | Reparado: parser HTML + normalizacion UTF-8 |
| `ANDIGITAL` | `TIER_ZO` | Reparado: selector `a[href*='/nota/']` |
| `INFONEWS` | `TIER_COMUNITARIAS` | Reparado: HTML limpio + enricher de copetes |

### Investigacion y sin fines de lucro
| Codigo | Nombre | Cobertura | Linea |
|--------|--------|-----------|-------|
| OCCRP | Organized Crime and Corruption Reporting Project | Global, 50+ socios, 97 paises. Aleph DB. | Anti-corrupcion, gratis |
| ICIJ | International Consortium of Investigative Journalists | Global, 290+ periodistas. Offshore Leaks DB. | Anti-corrupcion, gratis |
| FORBIDDEN | Forbidden Stories | Global, continua trabajo de periodistas asesinados. | Libertad de prensa |
| GIJN | Global Investigative Journalism Network | 263 miembros en 97 paises. | Red de apoyo |
| CIPER | CIPER Chile | Chile, investigacion. Miembro GIJN/ICIJ. | Independiente |
| CONNECTAS | CONNECTAS | Latinoamerica, investigaciones colaborativas | Independiente |
| IDLREPORTEROS | IDL-Reporteros | Peru, investigacion. Fundado por Gustavo Gorriti. | Independiente |
| LIGHTHOUSE | Lighthouse Reports | Global, datos + investigacion colaborativa | Independiente |

### Fact-checking
| Codigo | Nombre | Cobertura |
|--------|--------|-----------|
| CHEQUEADO | Chequeado | Argentina, pionero en español. IFCN |
| AFPFACTUAL | AFP Fact Check | Global, 150 especialistas, 24 idiomas. IFCN |
| REUTERSFC | Reuters Fact Check | Global. IFCN |
| FACTCHEQUEADO | Factchequeado | EEUU (comunidad latina), español. IFCN |
| MALDITA | Maldita.es | España + Latinoamerica. IFCN |

### Datos, economia y academia
| Codigo | Nombre | Cobertura | Tipo |
|--------|--------|-----------|------|
| CEPAL | CEPAL (UN) | America Latina, datos economicos | Datos abiertos |
| INDEC | INDEC | Argentina, estadisticas oficiales | Datos abiertos |
| WORLDBANK | World Bank Open Data | Global, 14K indicadores | Datos abiertos |
| OWID | Our World in Data | Global, 14K graficos. CC-BY | Datos abiertos |
| LATINOBAROMETRO | Latinobarometro | 18 paises AL, opinion publica desde 1995 | Datos abiertos |
| GAPMINDER | Gapminder | Global, visualizacion de datos | Datos abiertos |

### Academicos
| Codigo | Nombre | Cobertura | Tipo |
|--------|--------|-----------|------|
| SCIELO | SciELO | 16 paises, revistas academicas AL. Acceso abierto. | Open Access |
| REDALYC | Redalyc | Iberoamerica, diamante OA. 800+ revistas. | Open Access |
| LATINDEX | Latindex | Catalogo de revistas academicas AL. | Directorio |
| CLACSO | CLACSO | 800+ centros miembro en 55 paises. 1868+ publicaciones. | Open Access |
| DIALNET | Dialnet (Univ. La Rioja) | Base bibliografica español | Open Access |
| DOAJ | DOAJ | 3337+ revistas AL indexadas | Directorio |

### Servicios pago (suscripcion)
| Codigo | Nombre | Costo | Cobertura |
|--------|--------|-------|-----------|
| REUTERSCONNECT | Reuters Connect | Enterprise | Global, 165 paises, 12 idiomas |
| BLOOMBERG | Bloomberg News | ~$32K/terminal | Financiero global |
| DOWJONES | Dow Jones Newswires | Enterprise | WSJ, Barron's, MarketWatch |
| FACTIVA | Factiva (Dow Jones) | ~$2K-3.5K/user/anual | 36K+ fuentes, 45+ anos archivo |
| LEXISNEXIS | LexisNexis / Nexis | ~$2.5K-4.5K/user/anual | 45K+ recursos legales+noticias |
| APWIRE | AP Subscription | Enterprise | Full wire AP |

### Tema-especificas
| Codigo | Nombre | Cobertura | Tipo |
|--------|--------|-----------|------|
| CARBONBRIEF | Carbon Brief | Clima, ciencia y politica (UK) | Especializada, gratis |
| CLIMATEHOME | Climate Home News | Clima, desarrollo global | Especializada, gratis |
| AMNESTY | Amnesty International | DDHH, 150 paises | DDHH, gratis |
| HRW | Human Rights Watch | DDHH, 100+ paises | DDHH, gratis |
| GLOBALVOICES | Global Voices | Ciudadania global, 167 paises, 40+ idiomas | Ciudadania, gratis |
