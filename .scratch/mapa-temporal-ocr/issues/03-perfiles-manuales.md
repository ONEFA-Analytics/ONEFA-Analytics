# T3: Seleccionar regiones y reutilizar perfiles de marcador

Publicado: https://github.com/ONEFA-Analytics/ONEFA-Analytics/issues/4

Status: ready-for-agent

## Parent

https://github.com/ONEFA-Analytics/ONEFA-Analytics/issues/1

## What to build

Permitir al analista ver una imagen de la transmisión en memoria, seleccionar manualmente las regiones del marcador y de sus campos, guardar su configuración y reutilizarla para producir ambos CSV en otra ejecución compatible. El perfil representa un diseño de marcador, no una emisora completa por defecto.

## Acceptance criteria

- [ ] El analista puede acceder a una imagen con marcador de la fuente remota y seleccionar manualmente la región general, el reloj del partido y las regiones opcionales de reloj de jugada, down y distancia.
- [ ] La imagen de previsualización permanece en memoria. Solo se persiste la configuración, no capturas ni recortes.
- [ ] El perfil identifica diseño/versión, geometría de referencia, regiones y parámetros de muestreo/validación, y puede guardarse y reutilizarse sin repetir la selección.
- [ ] Las regiones opcionales pueden omitirse explícitamente; su ausencia no invalida un reloj del partido legible.
- [ ] Antes de ejecutar se detectan regiones fuera de límites y geometrías incompatibles. Un cambio de diseño requiere adaptación manual; no se promete detección automática de cualquier cambio de gráfico.
- [ ] Una misma emisora puede tener varios perfiles. Un perfil nuevo no se presenta como validado por compartir emisora con otro.
- [ ] Un cambio explícito de perfil no fusiona intervalos a través de su límite, y cada fila conserva el perfil que sustentó sus lecturas.
- [ ] Se demuestra seleccionar un perfil, ejecutar el procesamiento remoto y obtener ambos CSV con identidad correcta, sin necesidad de desarrollar un editor de jugadas.
- [ ] Las pruebas verifican selección/configuración reutilizable, rechazo de regiones incompatibles, campos opcionales ausentes y resultados de la entrada pública usando imágenes controladas.

## Blocked by

- https://github.com/ONEFA-Analytics/ONEFA-Analytics/issues/3 — T2: Procesar YouTube en memoria con tiempos de origen y resultados parciales explícitos

## Routing

executor: antigravity
complexity: m
reviewer: none
fallback: codex
risk: low
