# T7: Comparar ambos CSV con una referencia manual de piloto

Publicado: https://github.com/ONEFA-Analytics/ONEFA-Analytics/issues/8

Status: ready-for-agent

## Parent

https://github.com/ONEFA-Analytics/ONEFA-Analytics/issues/1

## What to build

Permitir al revisor aportar una referencia manual de lecturas, visibilidad y estados temporales de un piloto, procesar la misma fuente y obtener una evaluación trazable del mapa generado. Esta entrega crea el flujo reutilizable de evaluación; la ejecución y revisión de los partidos reales se realiza en T8 con participación humana explícita.

## Acceptance criteria

- [ ] Existe un contrato documentado para aportar referencia revisada, vinculada al video, perfil, alcance temporal y procedencia de la revisión. No exige un inventario de jugadas ni clips guardados.
- [ ] El flujo enlaza el procesamiento público, ambos CSV y la referencia correspondiente; rechaza o señala referencias de otra fuente y no compara silenciosamente tiempos incompatibles.
- [ ] Se mide por separado la exactitud de lectura del reloj del partido y del reloj de jugada, con denominadores explícitos y sin sustituir datos faltantes por aciertos.
- [ ] Se informa cobertura de lecturas válidas y estados desconocidos, confusión de estados, error temporal de las transiciones y fragmentaciones/fusiones incorrectas de intervalos.
- [ ] Las definiciones de comparación y las tolerancias temporales están documentadas; no se presentan como umbrales de aceptación ya acordados.
- [ ] Los resultados identifican perfil, configuración, resolución y alcance evaluado, diferenciando evidencia sintética, revisión parcial y referencia completa.
- [ ] Una referencia incompleta o ausente no permite declarar validado el partido completo ni la calidad del diseño. Se informa claramente lo que queda pendiente.
- [ ] Se verifican los cálculos con casos controlados de resultados conocidos a través del flujo observable, incluidos datos faltantes, desplazamientos de transiciones y fragmentaciones.
- [ ] No se reintroducen el 90 % de jugadas ni el límite de 30 minutos como métricas o criterios de aprobación.

## Blocked by

- https://github.com/ONEFA-Analytics/ONEFA-Analytics/issues/5 — T4: Conservar un mapa temporal fiable ante lecturas ambiguas y discontinuidades
- https://github.com/ONEFA-Analytics/ONEFA-Analytics/issues/6 — T5: Añadir reloj de jugada y down/distancia sin dividir los tramos principales

## Routing

executor: codex
complexity: m
reviewer: none
fallback: none
risk: medium
