# T5: Añadir reloj de jugada y down/distancia sin dividir los tramos principales

Publicado: https://github.com/ONEFA-Analytics/ONEFA-Analytics/issues/6

Status: ready-for-agent

## Parent

https://github.com/ONEFA-Analytics/ONEFA-Analytics/issues/1

## What to build

Permitir que el analista consulte en ambos CSV las señales auxiliares que aparezcan en las regiones configuradas: reloj de jugada, down y distancia. Sus cambios deben servir para orientarse dentro de un intervalo, sin que el sistema los convierta en límites automáticos de jugada.

## Acceptance criteria

- [ ] El mismo procesamiento obtiene OCR de las regiones auxiliares configuradas, conserva texto bruto y valores válidos y completa los campos correspondientes de ambos CSV.
- [ ] El reloj de jugada distingue `counting_down`, `stable`, `possible_reset`, `not_visible` y `unknown`, con validación temporal separada del reloj del partido.
- [ ] La falta o ilegibilidad de campos auxiliares no cambia a desconocido un estado fiable del reloj del partido.
- [ ] Los intervalos conservan primera y última lectura válida de los campos auxiliares y un contador de posibles reinicios. Los valores sin evidencia quedan vacíos.
- [ ] Se representan eventos auxiliares con su tiempo de origen en una anotación estructurada y documentada dentro del CSV de intervalos. No se crea un tercer CSV de eventos.
- [ ] Cambios de down, distancia o reloj de jugada no dividen por sí solos un tramo continuo del reloj del partido; el estado agregado del reloj de jugada puede ser `mixed`.
- [ ] Los posibles reinicios y cambios de contexto no se etiquetan como snaps, finales de acción ni jugadas confirmadas.
- [ ] Una prueba completa demuestra varios cambios de down y reinicios del reloj de jugada dentro de un único tramo `running`, con anotaciones ubicables y correctas en los CSV.
- [ ] Las pruebas también cubren campos no configurados, gráficos ausentes y errores de lectura, preservando el contrato de salida.

## Blocked by

- https://github.com/ONEFA-Analytics/ONEFA-Analytics/issues/2 — T1: Generar los dos CSV para un marcador fijo

## Routing

executor: antigravity
complexity: m
reviewer: none
fallback: codex
risk: medium
