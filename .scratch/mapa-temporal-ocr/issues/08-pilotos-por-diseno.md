# T8: Registrar diseños del catálogo y ejecutar su validación mediante pilotos

Publicado: https://github.com/ONEFA-Analytics/ONEFA-Analytics/issues/9

Status: ready-for-agent

## Parent

https://github.com/ONEFA-Analytics/ONEFA-Analytics/issues/1

## What to build

Completar el flujo del analista desde el catálogo hasta la selección de un piloto, su configuración manual, procesamiento y evaluación por diseño de marcador. Empezar por el piloto ESPN acordado y permitir repetir ese mismo recorrido para los diseños encontrados en las demás transmisiones. La revisión completa la realiza una persona: el sistema registra su alcance y resultados, sin simularla ni declarar automáticamente validadas emisoras enteras.

## Acceptance criteria

- [ ] El catálogo se organiza inicialmente por emisora y permite registrar diseños/versiones distintos, asociar un perfil y escoger un partido piloto por diseño identificado. No se supone que cuatro emisoras equivalen a cuatro diseños.
- [ ] El primer piloto es la transmisión UANL–TEC MTY elegida por el usuario: https://www.youtube.com/watch?v=mBAEOHhuNo8. Se procesa desde el comienzo con tiempos relativos correctos.
- [ ] El recorrido permite seleccionar regiones manualmente, procesar la fuente completa sin persistir multimedia y generar los dos CSV con identidad, configuración y alcance trazables.
- [ ] Se puede aportar la referencia manual completa del piloto y obtener la evaluación de T7. Las instrucciones de revisión permiten cubrir presencia/legibilidad, relojes y cambios de estado sin pedir un inventario de snaps.
- [ ] La experiencia es reutilizable para las transmisiones de Canal Once, UANL, Claro Sports y ESPN, con nuevos perfiles cuando se identifiquen variantes. Cada diseño mantiene su propio piloto y estado de evaluación.
- [ ] Los diseños pendientes de inspección o de revisión humana permanecen identificados como pendientes. Ejecutar software o leer metadatos no los convierte en validados.
- [ ] Una evaluación completa exige la referencia humana de todo el piloto y un procesamiento cuyo alcance cubra esa fuente. Si esa referencia no está disponible, se reporta la dependencia humana y no se afirma que la validación empírica terminó.
- [ ] El piloto ESPN produce evidencia real del alcance efectivamente procesado, de la legibilidad obtenida y de sus limitaciones. Un fallo de acceso o lectura se registra como tal, sin sustituirlo por una demostración sintética.
- [ ] Las pruebas controladas demuestran dos diseños de una misma emisora con estados de evaluación independientes y el recorrido catálogo → perfil → ambos CSV → evaluación cuando se aporta referencia.
- [ ] Se documenta cómo repetir el piloto por diseño y distinguir funcionalidad implementada de calidad empírica pendiente. La finalización funcional de esta entrega no se usa para afirmar que ya se revisaron manualmente todos los diseños del catálogo.

## Blocked by

- https://github.com/ONEFA-Analytics/ONEFA-Analytics/issues/4 — T3: Seleccionar regiones y reutilizar perfiles de marcador
- https://github.com/ONEFA-Analytics/ONEFA-Analytics/issues/7 — T6: Ejecutar el análisis desde MatchLinks conservando partidos y partes
- https://github.com/ONEFA-Analytics/ONEFA-Analytics/issues/8 — T7: Comparar ambos CSV con una referencia manual de piloto

## Routing

executor: antigravity
complexity: m
reviewer: none
fallback: codex
risk: medium
