# Línea editorial — InformativoRaw

InformativoRaw es un pasquín de noticias de orientación **comunitaria, popular y democrática**. Su objetivo es informar con datos verificables, priorizando voces y fuentes del ecosistema de medios alternativos y comunitarios. Este documento es la fuente única de verdad (SSOT) sobre criterios editoriales, marco teórico operativo, scoring y filtros de ruido.

### Principios
- **Dato crudo y lenguaje claro**: los hechos se presentan con datos verificables y redacción accesible, sin adjetivación partidaria ni panfleto. Los sesgos de fuente se reformulan a lenguaje factual.
- **Pluralidad estructural**: se evita que una fuente o grupo empresario domine la edición. Máximo 2 artículos por grupo económico mainstream (Infobae: máximo 1).
- **Prioridad comunitaria y territorial (`--perfil comunitario` por defecto)**: la edición diaria se construye desde abajo hacia arriba: ~65–70% de noticias provenientes de medios comunitarios/cooperativos/sindicales argentinos (`TIER_COMUNITARIAS`), medios locales de Zona Oeste (`TIER_ZO`) y agencias/medios del Sur Global, manteniendo el mainstream acotado a **3–4 notas de contraste institucional**.
- **Agenda propia y procesos sociales**: se privilegian procesos sociales sostenidos por encima del ruido comercial 24/7 (cooperativismo, economía popular/social, conflictos laborales y previsionales, bienes comunes/ambiente, DDHH/memoria/género, salud/educación pública, hábitat/tarifas/transporte y agenda de Zona Oeste).

## Marco operativo editorial (AMARC, Kaplún y Walsh)

La línea editorial no es declarativa: está traducida en reglas concretas de selección, ventanas temporales, puntuación y redacción apoyadas en tres pilares de la comunicación popular latinoamericana:

### 1. *El cantar de las hormigas* (AMARC-ALC / Interconexiones, 2006)
- **Cap. 2 — *En el medio del ruido***: distingue la **agenda propia y los procesos sociales** (cooperativismo, economía popular y social, conflictos laborales y previsionales, bienes comunes y ambiente, DDHH/memoria/género, salud y educación pública, hábitat/tarifas/transporte, Zona Oeste) del **ruido comercial** (inmediatez 24/7, policial doméstico, chimento de interna partidaria sin política pública, autoayuda genérica, guías SEO de consumo).
  - **Regla temporal operativa (`--days 0`)**: los procesos sociales no caducan en 12 horas. Por eso las fuentes comunitarias, cooperativas, de Zona Oeste y del Sur Global operan con una ventana de **96 horas (4 días)**, mientras que las fuentes de coyuntura y mainstream operan con **48 horas**.
- **Cap. 3 — *Ni solos ni mal acompañados***: cuestiona el monopolio de voceros oficiales o hegemónicos y coloca en el centro a **fuentes comunitarias, cooperativas, sindicales y vecinales**.
  - **Regla de protagonismo**: se valoran expresamente las **citas directas y sujetos colectivos reales** (cooperativas, sindicatos, asambleas, organizaciones territoriales y vecinales) tanto en el ranking automático (`score_noticiabilidad_comunitaria`) como en la redacción editorial humana del checkpoint **HITL #3**.

### 2. Mario Kaplún (*El comunicador popular*) y Rodolfo Walsh (ANCLA / *Operación Masacre*)
- **Combate a la censura por omisión**: siguiendo el periodismo riguroso de Walsh y la pedagogía comunicacional de Kaplún, el silencio de los grandes medios también es dato. El pipeline detecta y prioriza **blindspots** —temas cubiertos por medios comunitarios o del Sur Global e ignorados por el mainstream—, otorgándoles **+18 puntos** en el scoring automático.
- **Rigor sin panfleto**: tomar partido por las voces populares no habilita consignas vacías ni adjetivación militante. Todo ítem debe sostenerse en **dato verificable, atribución precisa y lenguaje claro**.

## Pirámide operativa y selección del pipeline (`pasquin_data.py`)

La selección de candidatos (`pasquin_data.py` + `pasquin_selection.py`) operacionaliza esta línea editorial mediante cinco mecanismos:

1. **Perfiles editoriales (`--perfil`)**:
   - **`--perfil comunitario` (por defecto)**: ~65–70% comunitarias/cooperativas AR + Zona Oeste + Sur Global; mainstream acotado a 3–4 notas de contraste institucional. (`--alt-first` se mantiene como alias compatible de este perfil).
   - **`--perfil equilibrado`** y **`--perfil cables`**: disponibles como opciones explícitas para ediciones comparativas o de coyuntura internacional intensa.
   - **`--days 0`**: aplica la ventana diferenciada **96h procesos / 48h coyuntura**.
2. **Scoring positivo `score_noticiabilidad_comunitaria` (escala 0–100)**:
   - **Base estructural de fuente (0..+16)**: prioriza medios comunitarios/cooperativos AR (+16), Sur Global (`SUR_GLOBAL_SOURCES`, +14), Zona Oeste (+13) y fact-checking (+10) frente a cables (+4/+6) y mainstream concentrado (+2).
   - **Procesos sociales (0..+32)**: premia cobertura de los ejes de agenda propia (cooperativismo y economía popular/social, trabajo y previsión, bienes comunes y ambiente, DDHH/memoria/género, salud y educación pública, hábitat/tarifas/transporte).
   - **Protagonismo popular (0..+20)**: bonifica notas con acción colectiva, sujetos populares, actores organizados (sindicatos, cooperativas, asambleas, organizaciones vecinales), pueblos/territorios y citas textuales con verbo declarativo.
   - **Blindspot (+18 pts)**: bonifica temas cubiertos por medios comunitarios/Sur Global ausentes en el mainstream (anulado si hay penalizaciones fuertes de ruido ≤ −15).
   - **Calidad anti-sesgo de longitud (−12..+14)**: evalúa completitud del copete, cifras concretas y oraciones cerradas sin premiar automáticamente textos más extensos del mainstream.
   - **Penalizaciones de ruido (−55..0)**: descuenta puntaje ante señales de policial doméstico, autoayuda, guía de compra SEO, lifestyle, soft news/clickbait, interna partidaria vacía, propaganda o posible texto IA.
3. **Eliminación del crowd-out SQL (`ROW_NUMBER()` por fuente)**: la consulta a SQLite particiona por fuente para impedir que medios de altísimo volumen diario acaparen el `LIMIT` y desplacen a redacciones comunitarias o locales de menor frecuencia de publicación.
4. **Rotación diversa sin sesgo alfabético (MMR ligero)**: la selección final combina `score_noticiabilidad_comunitaria` con frescura suave acotada (+0..+4 en 96h), límite y penalización por grupo económico, penalización por solapamiento temático (Jaccard de términos) y desempate determinista diario, eliminando el sesgo alfabético entre fuentes.
5. **Limpieza editorial automática**: remoción de datelines ALL-CAPS (`BRASILIA.– `, `CÓRDOBA.- `, etc.) en titulares y copetes, y restricción geográfica estricta de `PROVINCIAL_AMBA`.

## Criterios de inclusión

### Prioridad alta (agenda propia y procesos sociales)
- Cooperativismo y economía popular/social
- Conflictos laborales, sindicales y previsionales (salarios, empleo, jubilaciones)
- Bienes comunes, ambiente y territorio
- Derechos humanos, memoria y género
- Salud y educación pública
- Hábitat, tarifas y transporte público
- Cobertura de Zona Oeste del GBA (Morón, Ituzaingó, Merlo, Hurlingham, La Matanza, Moreno, Tres de Febrero, etc.)
- Decisiones de Gobierno nacional con impacto público (leyes, decretos, políticas públicas)
- Conflictos internacionales y geopolítica con perspectiva del Sur Global

### Prioridad media
- Cultura y educación no urgentes (con hecho noticioso concreto)
- Ciencia y salud pública
- Deportes (solo si hay un hecho noticioso concreto con participación argentina, no agenda)
- Clima (va exclusivamente en el segundo mensaje vía SMN, no como sección de noticias)

### Excluido (ruido comercial — no pasa el filtro)
El motor de filtrado (`filter_engine.py` / `pasquin_data.py`) descarta explícitamente el ruido comercial:
- **Autoayuda genérica (`es_autoayuda()`)**: consejos de superación personal, coaching emocional o bienestar comercial sin hecho público.
- **Guías SEO de consumo (`es_guia_compra_seo()`)**: comparativas comerciales, listicles de productos/ofertas y notas SEO de compras (**aplicado también a `TIER_ZO`**).
- **Policial doméstico (`es_policial_domestico()`)**: crónica roja y hechos delictivos aislados sin trascendencia estructural, **con excepción explícita para violencia institucional, gatillo fácil, femicidios y protesta social**.
- **Interna partidaria vacía (`es_interna_partidaria_vacia()`)**: chimentos de rosca o disputas palaciegas sin política pública ni impacto social verificable.
- Farándula, chimentos, celebridades y publinotas/gacetillas comerciales.
- Religión: santoral, milagros, beatificaciones.
- Ciencia especulativa de fuente única (SpaceX, cripto, IA "revolucionaria").
- Efemérides sin dato noticioso ("Día de..." sin hecho concreto).
- Títulos genéricos o plantilla ("Escriben hoy", "PAMI", horóscopo) y datelines ALL-CAPS residuales (`BRASILIA.– `, `CÓRDOBA.- `).

## Tratamiento de fuentes

| Fuente | Tipo | Tratamiento |
|--------|------|-------------|
| FARCO / RADIOGRAFICA / FMENTRANSITO | Comunitario / radio popular (`TIER_COMUNITARIAS`) | Priorizar, sostener agenda propia y voces territoriales |
| TIEMPOAR / INFONEWS / LAVACA / ANSOL / ANRED / LATINTA / ELGRITODELSUR / ENFANTTERRIBLE / TIERRAVIVA / LATFEM | Cooperativo / autogestivo (`TIER_COMUNITARIAS`) | Priorizar, preservar citas directas y sujetos colectivos sin panfleto |
| CANALABIERTO / INFOGREMIALES / MUNDOGREMIAL | Sindical / laboral (`TIER_COMUNITARIAS`) | Priorizar agenda de trabajo y conflictos gremiales con dato verificable |
| ELCACTUS / EL1DIGITAL / NOFICCIONWEB / UNMEDIO / LACIUDAD / PRIMPLANO | Zona Oeste (`TIER_ZO`) | Priorizar agenda zonal; filtrar guías SEO (`es_guia_compra_seo()`) |
| PRENSALATINA / IPS_NOTICIAS / IPS_EN / PROGRESSIVEINTL / NODAL / RESUMENLAT / REBELION | Sur Global (`SUR_GLOBAL_SOURCES`) | Priorizar en cobertura internacional (ventana 96h); elegibles para blindspot (+18 pts) |
| AP / EFE / NA / BBCMUNDO / FRANCE24 | Agencia / servicio público | Referencia factual de coyuntura; desnaturalizar sesgos del Norte Global |
| INFOBAE | Mainstream (derecha mileísta) | Acotado (máx. 1); titular elogioso al gobierno → dato crudo |
| PAGINA12 / ELDESTAPE / C5N | Mainstream (progresista) | Acotado en contraste institucional; titular catastrófico → dato crudo |
| CRONICA | Mainstream (sensacionalista) | Acotado; titular amarillista → dato crudo |
| LETRAP / ELDIARIOAR / PERFIL | Mainstream (análisis / centro) | Contraste institucional; verificar y separar opinión de dato |
| CLARIN / LANACION | Mainstream (conservador) | Contraste institucional; reformular encuadres partidarios |

## Criterio de economía política en selección de fuentes

Cada artículo incluido en el pasquin proviene de una fuente que opera dentro
de una estructura de propiedad y acumulación. Al seleccionar, considerar:
- **Concentración**: si dos artículos de distintos medios pero del mismo
  grupo empresario cubren el mismo tema, no son dos fuentes distintas.
  Ej.: TN y Clarín son el mismo grupo; Radio Mitre y Canal 13 también.
- **Pluralismo estructural**: priorizar fuentes comunitarias no solo por su
  contenido sino porque su existencia misma contrarresta la concentración.
  Cada FM comunitaria incluida es un voto por la diversidad estructural.
- **Fuentes internacionales**: AP, EFE y Reuters son agencias con lógica
  industrial. No son neutrales — son empresas que venden un producto
  informativo. Priorizar su cobertura factual; reformular encuadres que
  naturalicen la visión del norte global.
- **Ver también**: `docs/NOTICIAS_BIBLIO.md` → Economía Política
  (Mastrini/Becerra, Mosco, Schiller).

## Formato de redacción

### Cada ítem
- Cada artículo lleva solo su emoji (`🔹`) y título en mayúscula, sin numeración.

```
🔹 TITULO EN MAYUSCULA
Cuerpo de 1-3 oraciones completas con datos precisos (5W+H), sin repetir el titular.
```

### Cadena Informativa (al inicio)
Resumen ejecutivo expandido con los titulares relevantes de las secciones principales, separados por pipe (`|`).

### Secciones válidas (orden fijo)
1. NACIONALES — Política nacional, economía, procesos sociales y conflictos de alcance nacional
2. PROVINCIAL_AMBA — Exclusivamente Provincia de Buenos Aires y AMBA (política bonaerense, transporte, servicios y municipios del Conurbano/interior bonaerense). **Las noticias de provincias del interior** (Córdoba, Santa Fe, Mendoza, Tucumán, etc.) quedan excluidas de `PROVINCIAL_AMBA` y clasifican en `NACIONALES` o `GENERAL` según alcance.
3. INTERNACIONALES — Política global, conflictos, relaciones exteriores y Sur Global
4. ZONA OESTE — Noticias locales de Zona Oeste del GBA (Morón, Ituzaingó, Merlo, Hurlingham, La Matanza, Moreno, Tres de Febrero)
5. DEPORTES — Deportes argentinos relevantes
6. VERIFICACION — Fact-checking y verificación de datos
7. GENERAL — Todo lo que no encaja en las secciones anteriores

No existen secciones DDHH, CULTURA, LOCALES ni CLIMA como secciones separadas. Los artículos de DDHH van en NACIONALES o PROVINCIAL_AMBA según alcance geográfico. Cultura va en GENERAL. CLIMA se movió al segundo mensaje (clima nacional vía SMN, no sección de noticias).

### Nota editorial
Si se agrega una nota de la redacción, va al final marcada como `(EDITORIAL)`.

## Segundo Mensaje (Clima + Fuentes + ANCLA) — REGLA DEFINITIVA

El segundo mensaje contiene **clima nacional + fuentes + cierre ANCLA**, en ese orden. Se genera con `formatear_pasquin.py::generar_segundo_mensaje()` y su gemelo `formatear_whatsapp.py::_generar_segundo_mensaje_whatsapp()`.

**No se modifica sin aprobación explícita del editor.**

### Reglas
1. **Orden**: Clima → Fuentes → Cierre ANCLA. Siempre en ese orden.
2. **Clima**: generado por `clima_smn.py` con datos del SMN / fallback traducido al español. 5 regiones (NOA, NEA, Cuyo, Centro, Patagonia) con 2-4 ciudades representativas cada una.
3. **Fuentes siempre entre clima y cierre**. Nunca en el pasquin (primer mensaje).
4. **Formato fuentes**: `📎 FUENTES` seguido de bullets `•` con cada fuente en mayúscula, orden alfabético, sin duplicados.
5. **Separadores**: línea de 37 caracteres `━` entre clima y fuentes, y entre fuentes y cierre ANCLA. Dos separadores en total.
6. **Cierre ANCLA**: header `📢 INFORMATIVORAW` + slogan + canales (Telegram y WhatsApp, siempre ambos) + donación MP + cita Walsh.

## Referencias

Este proyecto se apoya en los siguientes marcos teóricos y skills:
- **Comunicación popular y radios comunitarias** (*El cantar de las hormigas*, AMARC-ALC / Interconexiones, 2006; FARCO; Mario Kaplún, *El comunicador popular*)
- **Periodismo revolucionario** (Rodolfo Walsh — *Operación Masacre*, ANCLA, Cadena Informativa; Jorge Ricardo Masetti — Prensa Latina)
- **Ecosistema de medios argentinos** (análisis de sesgos, framing, operaciones periodísticas)
- **Periodismo básico** (estructura 5W+H para redacción de cada ítem)
- **Taxonomía IPTC** (clasificación temática de noticias)
- **Geografía de noticias argentinas** (división política, partidos del Conurbano)
- **Bibliografía de periodismo** (Saussure, Barthes, Mattelart, Huergo, Walsh, Kaplún, AMARC, FARCO, Downing, Verón, Mosco, Mastrini/Becerra, Schiller, Loreti, Williams, Kapuscinski, Galeano, García Márquez)
- **Economía política de la comunicación** (Mastrini/Becerra y Mosco)
- **Legislación** (Ley 26.522 de Servicios de Comunicación Audiovisual, DNU 267/2015, Ley 27.275 de Acceso a la Información Pública)
