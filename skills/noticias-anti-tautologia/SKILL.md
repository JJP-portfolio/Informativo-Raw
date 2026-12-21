---
name: noticias-anti-tautologia
description: Reglas para evitar titulares tautologicos u obvios en noticias. Usar cuando revises o redactes titulares para asegurar que sean unicos y aporten informacion especifica.
---

# noticias-anti-tautologia

## TLDR
- Un titular es tautologico si seria valido para 10 noticias distintas de la misma categoria
- El titular debe transmitir el **dato clave** que diferencia esta noticia de otras similares
- Si no tiene nombre propio, cifra o especificidad unica, probablemente es tautologico

## EXPAND

### Regla de oro
El titular debe transmitir el **dato clave** que **diferencia** esta noticia de otras similares.
Si el titular seria valido para 10 noticias distintas de la misma categoria, es tautologico.

### Checklist rapida
- [ ] Tiene dato numerico o nombre propio especifico
- [ ] No podria aplicarse a otra noticia similar
- [ ] Responde "que paso" y no "que suele pasar"
- [ ] Sin referencia temporal (hoy/ayer/esta semana), sigue teniendo sentido unico

### Ejemplos comparativos

| Incorrecto (tautologico) | Correcto (especifico) |
|--------------------------|----------------------|
| "Eleccion en Peru define presidente" | "Peru: Sanchez y Fujimori separados por 30 mil votos" |
| "Gobierno toma decision importante" | "Gobierno congela salarios de jueces hasta 2027" |
| "Diputados votaron proyecto de ley" | "Diputados rechazan proyecto de IVA al 25% tras protesta sindical" |
| "Economia sufre crisis de precios" | "Inflacion llega a 285% interanual; canasta basica aumento 45%" |
| "Presidente hace promesa sobre el futuro" | "Presidente promete crear 500 mil empleos en 2026 mediante Plan Federal" |
| "Clima extremo afecta a la poblacion" | "Ola de calor en Cordoba: 40°C y cortes de luz en 12 barrios" |
| "Investigacion revela nuevos datos" | "Investigacion de la UBA: el 60% de los medicos sufre burnout" |
| "Futbolista argentino brilla en el exterior" | "Julian Alvarez: segundo maximo goleador de la Premier 2025-26" |
| "Empresa anuncia cambios en su estructura" | "Mercado Libre elimina 200 puestos gerenciales y achica estructura" |

## FULL

### Que es una tautologia en titulares?
Un titular es **tautologico** cuando transmite informacion obvia o circular que se cumpliria para cualquier noticia de la misma categoria.

### Contexto
Usar este skill especialmente en el paso de revision del pipeline `/pasquin` y `/picadito`. El revisor debe verificar titular por titular contra la checklist.
