---
name: geo-noticias-argentina
description: "Division politica de Argentina, ISO 3166-2, partidos del Conurbano Bonaerense y localidades. Para clasificar geograficamente noticias."
---

# Clasificacion Geografica de Noticias — Argentina

## TLDR
- Argentina: 23 provincias + CABA, cada una con codigo ISO 3166-2 (`AR-B`, `AR-C`, etc.)
- AMBA dividido en 3 zonas: Norte, Oeste (nuestra zona), Sur
- 5 niveles de resolucion geografica: mundo → pais → provincia → partido → localidad

## EXPAND

### Provincias argentinas (ISO 3166-2)
| Provincia | ISO | Capital |
|-----------|-----|---------|
| Buenos Aires | `AR-B` | La Plata |
| CABA | `AR-C` | — |
| Catamarca | `AR-K` | San Fernando del Valle |
| Chaco | `AR-H` | Resistencia |
| Chubut | `AR-U` | Rawson |
| Cordoba | `AR-X` | Cordoba |
| Corrientes | `AR-W` | Corrientes |
| Entre Rios | `AR-E` | Parana |
| Formosa | `AR-P` | Formosa |
| Jujuy | `AR-Y` | San Salvador |
| La Pampa | `AR-L` | Santa Rosa |
| La Rioja | `AR-F` | La Rioja |
| Mendoza | `AR-M` | Mendoza |
| Misiones | `AR-N` | Posadas |
| Neuquen | `AR-Q` | Neuquen |
| Rio Negro | `AR-R` | Viedma |
| Salta | `AR-A` | Salta |
| San Juan | `AR-J` | San Juan |
| San Luis | `AR-D` | San Luis |
| Santa Cruz | `AR-Z` | Rio Gallegos |
| Santa Fe | `AR-S` | Santa Fe |
| Santiago del Estero | `AR-G` | Santiago del Estero |
| Tierra del Fuego | `AR-V` | Ushuaia |
| Tucuman | `AR-T` | San Miguel |

### Zona Oeste (AMBA) — partidos y localidades
| Partido | Localidades principales |
|---------|------------------------|
| **Moron** | Moron (cabecera), Castelar, Haedo, Villa Sarmiento, El Palomar |
| **Ituzaingo** | Ituzaingo (cabecera) |
| **Hurlingham** | Hurlingham (cabecera), Villa Tesei, William C. Morris |
| **Merlo** | Merlo (cabecera), Pontevedra, San Antonio de Padua |
| **Moreno** | Moreno (cabecera), Paso del Rey, La Reja |
| **Tres de Febrero** | Caseros (cabecera), Ciudadela, El Libertador |
| **La Matanza** | San Justo (cabecera), Ramos Mejia, Lomas del Mirador, Gonzalez Catan |
| **General Rodriguez** | General Rodriguez |
| **Marcos Paz** | Marcos Paz |

### Logica de resolucion geografica
```
1. Buscar localidad en texto → nivel=localidad
2. Buscar partido en texto → nivel=partido
3. Buscar provincia en texto → nivel=provincia
4. Usar default de la fuente → nivel segun tipo de fuente
```

## FULL

### Conurbano Bonaerense completo
**Zona Norte:** Vicente Lopez, San Isidro, San Martin, Tigre, San Fernando, Escobar, Pilar, Olivos, Martinez, Acassuso.
**Zona Sur:** Lanus, Avellaneda, Lomas de Zamora, Almirante Brown, Quilmes, Berazategui, Florencio Varela.

### Partidos relevantes de PBA (interior)
General Pueyrredon (Mar del Plata), Partido de la Costa, Pinamar, Villa Gesell, La Plata, Bahia Blanca, Tandil, Pergamino, Junin, San Nicolas.

### Como se usa en el sistema
El clasificador geografico (`classifier/geo.py`):
1. **Por fuente**: cada fuente tiene nivel geografico default (NA → pais, AP/EFE → mundo, VIVIELOESTE → partido)
2. **Por keyword**: busca en titulo+preview nombres de localidades, partidos, provincias
3. **Jerarquia**: localidad > partido > provincia > pais > mundo

### Fuentes locales integradas (`TIER_ZO`)
| Fuente | Cobertura |
|--------|-----------|
| ELCACTUS | Moron, Ituzaingo, Hurlingham, Merlo |
| EL1DIGITAL | La Matanza y Zona Oeste (UNLaM) |
| NOFICCIONWEB | La Matanza y Zona Oeste |
| UNMEDIO | Moron y zona |
| VIVIELOESTE | Zona Oeste GBA |
| ANTICIPOS | Moron, Hurlingham, Ituzaingo |
| ZOESTE | Castelar, Moron |
| PRIMPLANO | Castelar, Moron, Merlo, Ituzaingo |
| DIOESTE | Moron, Ituzaingo, Merlo |
| LACIUDAD | Ituzaingo, Moron, Merlo, Hurlingham |
| ITUZAINGODIGITAL | Ituzaingo y Zona Oeste |
| ANDIGITAL | PBA, Ramos Mejia, La Matanza |
| ZONANORTE | Zona Norte y Tres de Febrero |
| OESTENOTI | Merlo, Ituzaingo, Hurlingham (pausada) |
