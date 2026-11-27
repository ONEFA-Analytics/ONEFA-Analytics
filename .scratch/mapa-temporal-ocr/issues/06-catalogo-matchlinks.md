# T6: Ejecutar el análisis desde MatchLinks conservando partidos y partes

Publicado: https://github.com/ONEFA-Analytics/ONEFA-Analytics/issues/7

Status: ready-for-agent

## Parent

https://github.com/ONEFA-Analytics/ONEFA-Analytics/issues/1

## What to build

Permitir al analista seleccionar una fuente del catálogo MatchLinks y procesarla con un perfil elegido, obteniendo ambos CSV vinculados a su partido, emisora y video. Debe manejar enlaces con parámetros y partidos publicados en varias partes sin modificar destructivamente el catálogo ni confundir sus ejes temporales.

## Acceptance criteria

- [ ] Se puede consultar y seleccionar un registro del catálogo con equipos, identificador, fecha, emisora y enlace, y ejecutar el procesamiento hasta ambos CSV.
- [ ] Se conserva la identidad de partido y la identidad de cada video por separado. Las partes de un mismo partido quedan relacionadas sin inventar tiempos continuos entre videos.
- [ ] Los espacios finales, parámetros de reproducción y playlist se normalizan usando la misma política que la entrada directa de YouTube.
- [ ] Los resultados de fuentes diferentes son distinguibles y no se sobrescriben silenciosamente. Cada CSV conserva URL canónica, identificador de video, partido, emisora y perfil.
- [ ] La emisora sirve para organizar fuentes, no para asignar automáticamente un único diseño ni marcar un perfil como validado.
- [ ] El catálogo original permanece intacto; cualquier dato inválido impide o identifica de manera explícita la ejecución afectada sin fabricar una fuente alternativa.
- [ ] Las pruebas de extremo a extremo seleccionan registros representativos, incluidos enlaces con espacios/parámetros y un partido dividido en dos partes, y comprueban la identidad y los tiempos exportados.
- [ ] No se incorpora como requisito procesar los 94 videos automáticamente ni desarrollar un planificador distribuido.

## Blocked by

- https://github.com/ONEFA-Analytics/ONEFA-Analytics/issues/3 — T2: Procesar YouTube en memoria con tiempos de origen y resultados parciales explícitos

## Routing

executor: antigravity
complexity: m
reviewer: none
fallback: codex
risk: low
