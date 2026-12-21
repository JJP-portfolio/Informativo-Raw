---
name: periodismo-revolucionario
description: "Periodismo revolucionario y comunicacion popular en Argentina y America Latina: Masetti (Prensa Latina), Walsh (Operacion Masacre, ANCLA, Cadena Informativa), Mario Kaplun (El comunicador popular) y AMARC-ALC (El cantar de las hormigas, 2006). Marco operativo de agenda propia, fuentes comunitarias, blindspots y formato de guion radial (picadito)."
---

# Periodismo Revolucionario y Comunicacion Popular — Marco Operativo y Tradicion

## TLDR
- Tradicion argentina y latinoamericana: Masetti (Prensa Latina, 1959), Walsh (*Operacion Masacre*, 1957; ANCLA, 1976; Cadena Informativa, 1977), Mario Kaplun (*El comunicador popular*, 1985) y AMARC-ALC / Interconexiones (*El cantar de las hormigas*, 2006)
- Aplica en el pipeline como criterio de agenda propia vs. ruido comercial (AMARC Cap. 2), protagonismo de sujetos colectivos y citas directas en HITL #3 (AMARC Cap. 3) y combate a la censura por omision con dato verificable sin panfleto (Kaplun + Walsh). Para pesos de scoring, ventanas y filtros exactos ver `docs/EDITORIAL.md` (SSOT)
- 2 formatos de salida propios: Picadito radial (3-5 min guion) y ANCLA (cable factual seco). Para pasquin Telegram/WhatsApp, usar siempre `formatear_pasquin.py` / `formatear_whatsapp.py`
- Verificar siempre contra la BD (`runtime/noticias.db`) — NO inventar datos ni citas
- Bibliografia: 15 referencias de periodismo revolucionario/alternativo + 13 de radios comunitarias (ver `docs/NOTICIAS_BIBLIO.md`)

## EXPAND

### Marco editorial en el pipeline (resumen — detalle en `docs/EDITORIAL.md`)

| Pilar | Principio editorial | Aplicacion practica |
|-------|---------------------|---------------------|
| ***El cantar de las hormigas* — Cap. 2 (*En el medio del ruido*)** (AMARC-ALC, 2006) | Distinguir **agenda propia y procesos sociales** del **ruido comercial 24/7**. | Ventana diferenciada 96h/48h (`--days 0`) y descarte de ruido comercial en `filter_engine.py`. |
| ***El cantar de las hormigas* — Cap. 3 (*Ni solos ni mal acompanados*)** (AMARC-ALC, 2006) | Romper el monopolio de voceros oficiales dando protagonismo a **fuentes comunitarias, cooperativas, sindicales y vecinales**. | En **HITL #3**: conservar y jerarquizar citas directas de trabajadores, cooperativas, asambleas y organizaciones vecinales. |
| **Mario Kaplun (*El comunicador popular*) + Rodolfo Walsh (ANCLA / *Operacion Masacre*)** | Combatir la **censura por omision** con investigacion verificable y lenguaje claro, **nunca panfleto**. | Priorizacion de blindspots en el ranking y redaccion a dato crudo (5W+H, sin consignas). |

### Reglas de redaccion para radio (picadito)
| Regla | Mal -> Bien |
|-------|-------------|
| Voz activa | "Fue aprobado por el Congreso" -> "El Congreso aprobo" |
| Frases 20-25 palabras max | Dos lineas de corrido maximo |
| Palabras cortas (2-3 silabas) | "trabajadores" -> "obreros" |
| Pasado > presente | "El juez dictamino" > "El juez dictamina" |
| Cargo + nombre | "El intendente de Moron, Pablo Mansilla" |
| Cifras redondeadas | "$1.473.289" -> "casi un millon y medio" |
| NO empezar con "Cuando" | "Ayer por la manana..." -> mejor empezar con Que o Quien |

### Verificacion post-generacion
Cada noticia generada debe tener match en BD (`runtime/noticias.db`). NO reemplazar con sinonimos que alteren el hecho ni inferir datos inexistentes. Si se incluyen citas directas de sujetos colectivos o voceros comunitarios (HITL #3), deben ser textuales del articulo o verificadas por cruce en `query.py`. Si no hay preview, limitarse al titulo. Si un dato parece dudoso, verificar antes de incluir.

## FULL

### Tradicion argentina y latinoamericana

#### Jorge Ricardo Masetti (1929–1964)
- Fundo **Prensa Latina** (1959), primera agencia latinoamericana de noticias
- Primer periodista argentino en entrevistar a Fidel Castro y al Che en Sierra Maestra (1958)
- Frase: *"El periodismo tiene que ser objetivo, pero nunca imparcial, porque no se puede ser imparcial entre el bien y el mal"*
- Libro: *Los que luchan y los que lloran* (prologado por Rodolfo Walsh)
- Murio como guerrillero en la selva de Oran, Salta

#### Rodolfo Walsh (1927–1977)
- Autor de ***Operacion Masacre*** (1957): funda el periodismo de investigacion con prueba documental verificable frente al cerco mediatico y la censura estatal
- Fundo **ANCLA** (1976): 4 periodistas, 4 maquinas, 1 mimeografo, papel biblia, ~200 cables
- **Cadena Informativa** (1977): formato ultrabreve, diseñado para copiarse a mano
- **Carta abierta a la Junta Militar** (24 marzo 1977)
- Frase emblematica: *"Reproduzca esta informacion, hagala circular por los medios a su alcance: a mano, a maquina, a mimeografo, oralmente. Mandela a sus amigos: nueve de cada diez las estaran esperando. Millones quieren ser informados. El terror se basa en la incomunicacion. Rompa el aislamiento."*

#### AMARC-ALC (*El cantar de las hormigas*, 2006) y Mario Kaplun (*El comunicador popular*, 1985)
- ***El cantar de las hormigas*** (AMARC-ALC / Interconexiones, 2006) sistematiza la practica periodistica de las radios y medios comunitarios latinoamericanos:
  - **Cap. 2 — *En el medio del ruido***: advierte contra la agenda impuesta por la industria comercial 24/7 y propone construir **agenda propia centrada en procesos sociales** (cooperativismo, economia popular, trabajo, bienes comunes, DDHH, servicios publicos y territorio).
  - **Cap. 3 — *Ni solos ni mal acompanados***: plantea disputar el monopolio de voceros oficiales o empresarios incorporando como protagonistas a **fuentes comunitarias, cooperativas, sindicales y vecinales**.
- **Mario Kaplun** (*El comunicador popular*, 1985) formula una comunicacion popular dialogica, clara y rigurosa: informar desde y con la comunidad sin caer en el panfleto. Articulado con el metodo verificable de **Rodolfo Walsh** (*Operacion Masacre* / ANCLA), sustenta la cobertura de temas silenciados por el mainstream siempre con datos comprobables y lenguaje directo (ver implementacion en `docs/EDITORIAL.md`).

#### Prensa Latina
- Fundada 16 junio 1959 por iniciativa de Fidel Castro y el Che
- Primer director: Jorge Ricardo Masetti
- Redactores fundadores: Rodolfo Walsh, Gabriel Garcia Marquez, Rogelio Garcia Lupo
- Hoy: ~40 paises, ~400 cables diarios

#### Pasquin (tradicion latinoamericana)
- Escrito anonimo, breve, critico, en verso o prosa
- Se fijaba en lugares publicos o circulaba de mano en mano
- Dos tonos: **critico** (directo, satirico) y **mesurado** (pasivo pero combativo)
- Version moderna: texto reenviable por WhatsApp

### Formato 1: Guion radial "Picadito" (detalle)

Estructura:
```
CORTINA DE APERTURA [musica, 10s, sube y baja a fondo]
LOCUTOR: Saludo + presentacion + titular del dia

NOTICIA 1 (~30-40s)
  ARRANQUE: Frase que capta atencion (declaracion, dato impactante, pregunta)
  LEAD: Que + Quien + Donde + Cuando (solo lo esencial)
  NARRACION: Como + Por que (3-4 oraciones)
  CIERRE: Reiteracion del dato clave o info movilizadora

CORTINA DE TRANSICION [2-3s]
NOTICIA 2 (~30-40s) ...
CORTINA DE CIERRE [musica, 10s]
LOCUTOR: Despedida + anticipo
```

### Formato 2: ANCLA (cable factual)

```
TITULO EN MAYUSCULA: Cuerpo del hecho. Datos duros.
Fuente: [fuente real]. [Dia] de [mes] de [ano]. ANCLA.
```

### Bibliografia: Periodismo revolucionario

1. **Vinelli, Natalia — "ANCLA. Una experiencia de comunicacion clandestina orientada por Rodolfo Walsh"** — Estudio completo de ANCLA. [desaparecidos.org](http://www.desaparecidos.org/nuncamas/web/investig/ancla/ancla_04.htm)
2. **Vinelli, Natalia — "ANCLA, Rodolfo Walsh y la Cadena Informativa"** (Punto de Encuentro, 2015)
3. **Seoane, Maria — "Prensa Latina: Che, Masetti, Walsh"** (Editorial Octubre, 2020)
4. **Vaca Narvaja, Hernan — "Masetti: El periodista de la revolucion"** (2017)
5. **Tesis UNLP — "Jorge Ricardo Masetti, de la cronica de la revolucion cubana..."** (2016) [SEDICI](http://sedici.unlp.edu.ar/handle/10915/52612)
6. **Downing, John D.H. — "Radical media: comunicacion rebelde y movimientos sociales"** (UNQ, 2021) [Archive.org](https://ia802908.us.archive.org/14/items/radical-media-comunicacion-rebelde-y-movimientos-sociales/Radical%20media-Comunicaci%C3%B3n%20rebelde%20y%20movimientos%20sociales-John%20Downing.pdf)
7. **Villamayor & Vinelli (comp.) — "Comunicacion popular y alternativa"** (Mil Campanas, 2023)
8. **Parodi, Canteros, Fink & LP — "Manual de periodismo popular y feminista"** (Chirimbote)
9. **"Prensa para la revolucion: comunicacion politica y de masas en el PRT-ERP y Montoneros"** (2016) [Traficantes](https://dev.traficantes.net/libros/prensa-para-la-revoluci%C3%B3n)

### Bibliografia: Radios comunitarias

**Manuales practicos:**
1. **Vazquez — "Radio para todos y todas"** (UNLP, 2021) [SEDICI](http://sedici.unlp.edu.ar/handle/10915/129684)
2. **Balan/Jaimes — "Manual de comunicacion comunitaria"** (2000/2002)
3. **Garcia Gago/Bekerman — "Radios pospandemia"** (DW Akademie, 2021) [PDF DW](https://static.dw.com/downloads/55748928/DWA-Radios%20in%20the%20post%20pandemic%20world_ES_WEB_Low.pdf)
4. **FARCO — "Manual de estilo" + "Cada radio es un mundo"** [farco.org.ar](https://www.farco.org.ar/formacion-material/)
5. **AMARC-ALC / Interconexiones — "El cantar de las hormigas" (2006)** — Marco operativo del pipeline (Cap. 2 *En el medio del ruido* y Cap. 3 *Ni solos ni mal acompanados*). [Yumpu](https://www.yumpu.com/es/document/view/12316633/el-cantar-de-las-hormigas-amarc)

**Investigacion Argentina:**
6. **Jaimes & Villamayor — "Hacer radios cooperativas"** (UNQ, 2021) [PDF UNQ](http://unidaddepublicaciones.web.unq.edu.ar/libros/hacer-radios-cooperativas-universidad-organizaciones-y-territorio-en-el-camino-de-una-comunicacion-democratica/)
7. **Kejval, Larisa — "Truchas"** (Prometeo, 2009)
8. **Kejval, Larisa — "Libertad de antena"** (Punto de Encuentro, 2018)
9. **CPR — "Como sea"** (2017) [cpr.lat](https://cpr.lat/como-sea-indice-de-contenidos-de-la-investigacion/)

**Perspectiva latinoamericana:**
10. **Repoll & Ortega — "Radio comunitaria: participacion ciudadana sin limites"** (CLACSO, 2020) [PDF CLACSO](http://biblioteca.clacso.edu.ar/gsdl/collect/mx/mx-024/index/assoc/D15834.dir/Radio-Comunitaria.pdf)
11. **"Radios comunitarias en America Latina..."** — *Historia Actual* (2021)

### Nuevas referencias desde NOTICIAS_BIBLIO.md (2026)

#### Periodismo alternativo y comunicacion popular

10. **Atton, Chris & Hamilton, James F. — *Alternative Journalism*** (SAGE, 2008)
    Analisis global del periodismo alternativo: practicas historicas, presiones politico-economicas, contextos. Marco internacional para situar ANRed/Lavaca/FM En Transito.

11. **Bailey, Olga; Cammaerts, Bart & Carpentier, Nico — *Understanding Alternative Media*** (Open University Press, 2008)
    4 enfoques: servicio a la comunidad, sociedad civil, rizomatico, contra-hegemonico. Permite clasificar cada fuente del proyecto segun que tipo de alternativa es.

12. **Suzina, Ana Cristina (ed.) — *The Evolution of Popular Communication in Latin America*** (Palgrave, 2021)
    Comunicacion popular como epistemologia del Sur: tradicion teorica y practica de resistencia. Situa el pipeline tecnico del proyecto en la tradicion politica de comunicacion popular latinoamericana.

13. **Nanni, Sara (ed.) — *Alternative News Reporting in Brazil*** (Palgrave, 2023)
    Iniciativas progresistas sin fines de lucro en el mercado mediatico mas grande de AL. Lecciones paralelas al ecosistema argentino: financiamiento, distribucion digital, contra-censura.

14. **Silverman, Craig — *Verification Handbook: For Disinformation and Media Manipulation*** (3rd ed., EJC, 2020)
    Guia definitiva de verificacion digital: busqueda inversa, geolocalizacion, OSINT, debunking coordinado. Base metodologica para la verificacion post-generacion del pasquin (two-pass).

15. **Downing, John D.H. — *Radical Media: The Political Experience of Alternative Communication*** (2nd ed., SAGE, 2001)
    Edicion completa del estudio comparativo global de medios radicales (la edicion UNLP 2021 en la bibliografia principal es traduccion parcial). Incluye prensa anarquista, samizdat sovietico, radio comunitaria latinoamericana.

#### Radios comunitarias — ampliacion

12. **ALER — *Radios comunitarias en America Latina*** (varios anos)
    Documentacion de practicas, marcos legales y produccion de radios populares en toda la region. FM En Transito es parte de este movimiento continental.

13. **Kaplun, Mario — *El comunicador popular*** (1985)
    Radio educativa participativa, formatos populares y claridad sin panfleto. Articulado con AMARC y Walsh para el picadito radial y la redaccion HITL #3 del pasquin.

### Relacion con skills existentes
| Skill | Conexion |
|-------|----------|
| `pipeline-pasquin` | Aplica `--perfil comunitario`, blindspots (+18 pts) y criterio AMARC/Kaplun/Walsh en HITL #3 |
| `noticias-fuentes` | Mapa actualizado de `TIER_COMUNITARIAS`, `TIER_ZO`, Sur Global y tiers operativos |
| `comunicacion-latinoamericana` | Base teorica del Sur (Freire, Beltran, Fals Borda, Kaplun, Mattelart, Ford) |
| `periodismo-basico` | Fundamentos de noticia, 5W+H — base para pasquin, picadito y cable ANCLA |
| `categorizacion-iptc` | Clasificacion tematica para seleccionar noticias |
| `geo-noticias-argentina` | Geografia para el "donde" y delimitacion de `PROVINCIAL_AMBA` / `ZONA OESTE` |
| `ecosistema-medios-arg` | Analisis de discursos para desmontar encuadres hegemonicos a dato crudo |
