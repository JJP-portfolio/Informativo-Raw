# Newsletter Semanal — InformativoRaw

## Formato visual

Texto conversacional, para humanos, no para IAs. Sin estructuras robóticas ni decoración artificial.

```
📰 InformativoRaw — Newsletter Semanal
[fecha o semana]

Resumen Semanal

[Párrafo de apertura: 2-4 líneas con el contexto de la semana,
qué dominó la agenda, tono conversacional]

📌 Lo que sigue
[Cuerpo fluido, párrafos cortos de 3-4 líneas máximo.
Sin separadores, sin estructuras rígidas ni IDs.]

🔍 Verificación
[Una afirmación verificable contrastada con datos reales.
Siempre con fuentes citadas al final.]

📖 Contexto
[Una noticia con mirada larga: causas, antecedentes.]

🧩 Ensamble
[Dos o más noticias separadas que encajan en un mismo cuadro.]

📡 Adelanto
[Lo que viene la semana siguiente: concreto, con fechas.]

—
📢 InformativoRaw
🔗 t.me/INFORMATIVORAW

Reproduzca esta información, compártala, reenvíela,
póngala a circular. La información es un derecho,
no un privilegio.
```

**Reglas visuales:**
- Sin separadores gruesos (no ━━━, no ═══, no líneas)
- Sin IDs de artículos, referencias internas ni códigos de backend
- Emojis como única jerarquía visual 📌🔍📖🧩📡
- Párrafos cortos (máximo 3-4 líneas cada uno)
- Tono conversacional, no de boletín institucional
- Fuentes al final de cada ítem en paréntesis: `(Fuentes: CLARIN, PAGINA12, NA)`
- Sin límite de caracteres (el límite lo pone el lector, ~500-1500 palabras recomendado)
- No parece HTML de los 90: sin tablas, sin colores, sin tipografías raras
- **No incluir IDs de base de datos ni metadatos internos en el texto final**

## Las 5 secciones

| Sección | Qué es |
|---------|--------|
| **📌 Lo que sigue** | Temas que van a marcar la semana que viene. Noticias con cabos sueltos. |
| **🔍 Verificación** | Una afirmación verificable contrastada con datos reales de la semana. |
| **📖 Contexto** | Una noticia con mirada larga: causas, antecedentes, hilado fino. |
| **🧩 Ensamble** | Dos o más noticias separadas que encajan en un mismo cuadro. |
| **📡 Adelanto** | Lo que viene: fechas concretas, legislación, movilizaciones. |

No todas las semanas tienen que tener las 5 secciones. Rotan según la semana y el criterio editorial.

## REGLAS ANTI-ALUCINACIÓN (obligatorias, no negociables)

Cada ítem del newsletter debe cumplir TODAS estas reglas:

1. **Todo dato citado debe existir en la base de datos o en una fuente verificable.**
   - Si el preview de un artículo está vacío, NO inventar su contenido.
   - Si no hay datos sobre un tema, no poner "según fuentes" o "según expertos".

2. **Cada fuente citada en el newsletter debe corresponder a un artículo real.**
   - No inventar fuentes. Si CLARIN no publicó algo, no citar CLARIN.
   - No poner "varios medios coinciden" si no se verificó medio por medio.

3. **Distinguir entre:**
   - **Dato del artículo:** "Clarín informó que la inversión cayó 11,6%"
   - **Análisis propio:** "La pregunta que queda flotando es si alcanza con el RIGI"
   - **Nunca mezclar ambos como si el análisis fuera dato.**

4. **No inventar cifras.**
   - Si el artículo dice "más de 4.000 puestos", no decir "4.500 puestos".
   - Si el artículo dice "11,6%", no decir "casi 12%".

5. **No inventar declaraciones textuales.**
   - Si se entrecomilla a alguien, debe ser textual del artículo.
   - No poner entrecomillados "armados" basados en paráfrasis.

6. **Transparencia de fuentes.**
   - Cada afirmación importante debe terminar con `(Fuente: CÓDIGO)`.
   - Si son varias fuentes: `(Fuentes: CLARIN, PAGINA12, NA)`.

7. **Si no hay datos: no forzar.**
   - Mejor tener 4 secciones bien fundamentadas que 5 secciones con una inventada.

## De dónde sale el contenido

El newsletter se alimenta:
- **Principalmente:** de los pasquines diarios (lun-vie), que ya tienen datos curados
- **Secundariamente:** de consultas directas a la BD con `query.py` para buscar datos específicos

El indicador principal es la **repetición entre fuentes**:
- **3+ medios** cubren lo mismo → candidata al newsletter
- **Encuadres distintos** → va a Ensamble
- **Evolucionó en la semana** → va a Verificación
- **Un medio no lo cubrió** → también es dato (omisión selectiva)

## Flujo de producción (sábado)

### Paso a paso

```
1. DATA → Recuperar artículos de la semana
   python3 query.py -j -n 500

2. ANALIZAR → Identificar temas con 3+ fuentes
   Usar Python para contar cobertura, NO el LLM

3. SELECCIONAR → Elegir los temas para cada sección

4. REDACTAR → Escribir en formato conversacional
   - Sin IDs internos
   - Cada dato con su fuente al final
   - Respetando reglas anti-alucinación

5. REVISAR → Mostrar borrador al humano

6. ARCHIVAR → Guardar con save_newsletter.py
   cat newsletter.txt | .venv/bin/python save_newsletter.py --tipo newsletter-bip --fecha $(date +%Y-%m-%d)

7. ENVIAR → Publicar vía mail
```

### Ahorro de tokens y automatización

1. **No regenerar lo que ya está en la BD.**
   - Los pasquines diarios ya tienen los datos curados.
   - Usar `pasquin_data.py --date YYYY-MM-DD --json` para recuperar cada día.
   - No pedirle al LLM que re-analice noticias desde cero.

2. **Pre-filtro automático antes del LLM.**
   - Identificar temas con 3+ fuentes con Python, no con el LLM.
   - Solo pasar al LLM los temas ya preseleccionados.

3. **Una sola query masiva.**
   - `python3 query.py -j -n 500` sin filtro, filtrar después con Python.
   - Evita 10 queries separadas.

4. **Cache de clasificaciones.**
   - `cache_manager.py` ya cachea clasificaciones.
   - No reclasificar artículos ya procesados.

5. **Plantilla mental, no template fijo.**
   - El formato conversacional se adapta solo.
   - El LLM ya sabe la estructura después de leer este doc.

### Pipeline sugerido (futuro cron para sábado)

```bash
#!/bin/bash
# Ejecutar desde la raíz del repositorio

echo "📡 Obteniendo datos de la semana..."
.venv/bin/python query.py -j -n 500 > /tmp/newsletter_data.json

echo "📝 Borrador listo para redactar (manual por ahora)"
echo "   Usar: cat /tmp/newsletter_data.json | <procesamiento>"
echo "   Archivar: cat newsletter.txt | .venv/bin/python save_newsletter.py --tipo newsletter-bip --fecha \$(date +%Y-%m-%d)"
```

## Herramientas para envío

| Opción | Pros | Contras |
|--------|------|---------|
| **Buttondown** (recomendado) | Markdown nativo, rendering limpio, API, gratis 100 subs | USD 9/mes después |
| mail + ssmtp | Simple, gratis | Sin tracking, texto plano |
| SendGrid | API potente, 100 emails/día gratis | Overkill |

## Checklist semanal

- [ ] Pasquines archivados (lun-vie)?
- [ ] Identificados temas con 3+ fuentes?
- [ ] Sección Verificación con dato verificable y fuentes concretas?
- [ ] Borrador generado sin IDs internos?
- [ ] Revisado por humano?
- [ ] Archivado con save_newsletter.py?
- [ ] Enviado por mail?

## Historia del formato

- **26/06/2026:** Formato definido. Texto conversacional, sin separadores, sin estructuras robóticas.
  Emojis como única jerarquía. Sin límite de caracteres. Tono de mail personal, no de boletín.
  Reglas anti-alucinación establecidas. IDs de BD excluidos del texto final.
