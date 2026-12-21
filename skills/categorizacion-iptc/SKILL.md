---
name: categorizacion-iptc
description: "Taxonomia IPTC Media Topics para clasificacion de noticias. Las 17 categorias top-level, subcategorias, ejemplos y reglas practicas de clasificacion."
---

# Clasificacion de Noticias — IPTC Media Topics

## TLDR
- La **IPTC Media Topics** es el estandar global de categorias para noticias (~1200 terminos, 13 idiomas)
- Usada por AP, AFP, Reuters, EFE, NA y la mayoria de las agencias mundiales
- 17 categorias top-level con codigos `medtop:XXXXXXXX` — clasificar por el **tema principal** del lead

## EXPAND

### Las 17 categorias top-level

| Codigo | Categoria | Keywords guia |
|--------|-----------|---------------|
| `medtop:01000000` | **Arte, Cultura, Entretenimiento** | Cine, musica, teatro, literatura, moda |
| `medtop:02000000` | **Crimen, Derecho y Justicia** | Delitos, juicios, policia, corrupcion, narcotrafico |
| `medtop:03000000` | **Catastrofes y Accidentes** | Terremotos, inundaciones, incendios, choques |
| `medtop:04000000` | **Economia, Negocios y Finanzas** | Dolar, inflacion, PBI, mercados, empresas |
| `medtop:05000000` | **Educacion** | Escuelas, universidades, docentes, alumnos |
| `medtop:06000000` | **Ambiente** | Clima, ecologia, contaminacion, cambio climatico |
| `medtop:07000000` | **Salud** | Medicina, hospitales, enfermedades, vacunas |
| `medtop:08000000` | **Interes Humano** | Superacion, solidaridad, historias personales |
| `medtop:09000000` | **Trabajo** | Empleo, sindicatos, condiciones laborales |
| `medtop:10000000` | **Estilo de Vida y Ocio** | Viajes, gastronomia, hobbies, bienestar |
| `medtop:11000000` | **Politica** | Gobierno, elecciones, legislacion, diplomacia |
| `medtop:12000000` | **Religion** | Cultos, iglesias, creencias |
| `medtop:13000000` | **Ciencia y Tecnologia** | Investigacion, IA, software, espacio |
| `medtop:14000000` | **Sociedad** | Derechos, desigualdad, movimientos sociales |
| `medtop:15000000` | **Deportes** | Futbol, tenis, olimpiadas |
| `medtop:16000000` | **Conflicto, Guerra y Paz** | Guerras, atentados, defensa, relaciones internacionales |
| `medtop:17000000` | **Clima** | Pronostico, fenomenos meteorologicos |

### Reglas practicas (condensadas)

1. **Leer titulo + lead** — ahi estan las 5W
2. **Identificar el tema principal** — si toca varios, elegir el que domina el primer parrafo
3. **Keywords como guia** — "Milei/decreto/elecciones" → Politica; "dolar/inflacion" → Economia
4. **Distinguir Politica de Sociedad** — Politica = accion de gobierno/partidos; Sociedad = impacto comunitario/derechos
5. **Catastrofes tienen categoria propia** — un choque de trenes NO es "Sociedad"
6. **Internacional vs Local** — el tema define la categoria, no la ubicacion

## FULL

### Subcategorias relevantes para Argentina

**Politica (`medtop:11000000`):** Gobierno nacional/provincial/municipal, procesos electorales, legislacion, partidos politicos, politica exterior.

**Economia (`medtop:04000000`):** Macroeconomia (dolar, inflacion, PBI), finanzas, industria, comercio exterior, trabajo.

**Crimen y Justicia (`medtop:02000000`):** Seguridad urbana, narcotrafico, corrupcion, juicios de lesa humanidad, crimen organizado.

### Como se usa en el sistema
El clasificador (`classifier/topic.py`) usa estas categorias con sistema de keywords:
1. Toma titulo y preview
2. Busca coincidencias de keywords (palabras completas)
3. La categoria con mas matches se asigna
4. Las keywords encontradas se guardan como tags

### Como extender
Para agregar keyword: editar `classifier/topic.py` → lista `keywords` de la categoria. Para nueva categoria: agregar dict a `IPTC_CATEGORIES`.
