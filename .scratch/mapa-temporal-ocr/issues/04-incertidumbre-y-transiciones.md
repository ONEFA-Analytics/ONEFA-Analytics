# T4: Conservar un mapa temporal fiable ante lecturas ambiguas y discontinuidades

Publicado: https://github.com/ONEFA-Analytics/ONEFA-Analytics/issues/5

Status: ready-for-agent

## Parent

https://github.com/ONEFA-Analytics/ONEFA-Analytics/issues/1

## What to build

Mejorar el flujo completo de lecturas e intervalos para que el analista distinga reloj corriendo, detenido y desconocido aun cuando haya ruido OCR, marcador oculto, correcciones o saltos de reloj. Los tramos de información insuficiente deben conservarse y los errores aislados no deben fragmentar artificialmente el mapa.

## Acceptance criteria

- [ ] El texto OCR bruto se conserva aunque la interpretación se rechace; los formatos/rangos inválidos quedan explícitos y los datos faltantes no se convierten en ceros.
- [ ] La visibilidad del marcador se distingue de la legibilidad del reloj: visible pero ilegible, ausente y presencia desconocida tienen representaciones observables distintas.
- [ ] Se confirman transiciones con varias muestras y se documentan los parámetros. Dos observaciones iguales a 2 FPS no implican automáticamente un estado detenido.
- [ ] Una lectura aislada incoherente no genera falsos intervalos, mientras que los huecos realmente ambiguos quedan `unknown` e `insufficient_info` con una razón cuando se conoce.
- [ ] No se prolongan estados conocidos ni se unen intervalos a través de huecos desconocidos. La recuperación después de un hueco inicia un tramo sustentado por nuevas lecturas.
- [ ] Saltos incoherentes, correcciones y cambios de periodo no se interpretan automáticamente como jugadas ni como continuidad válida. No se exige clasificar la causa arbitral del cambio.
- [ ] Se conservan todos los tramos, incluidos los detenidos y los de videos sin marcador legible, sin cuotas de duración.
- [ ] Los intervalos reflejan estados homogéneos del reloj del partido, con límites positivos, ordenados, sin solapamientos ni huecos silenciosos dentro del alcance procesado.
- [ ] Las pruebas pasan por la entrada pública y comparan ambos CSV para ruido aislado, marcador oculto/ilegible, reloj detenido/reanudado, saltos y recuperación. No se verifican detalles privados del algoritmo.

## Blocked by

- https://github.com/ONEFA-Analytics/ONEFA-Analytics/issues/2 — T1: Generar los dos CSV para un marcador fijo

## Routing

executor: codex
complexity: m
reviewer: none
fallback: none
risk: medium
