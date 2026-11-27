# T1: Generar los dos CSV para un marcador fijo

Publicado: https://github.com/ONEFA-Analytics/ONEFA-Analytics/issues/2

Status: ready-for-agent

## Parent

https://github.com/ONEFA-Analytics/ONEFA-Analytics/issues/1

## What to build

Una primera entrega completa que procese una secuencia de video controlada en memoria, aplique un perfil de regiones definido manualmente, lea el reloj del partido mediante OCR preentrenado y genere ambos CSV con tramos corriendo, detenidos y desconocidos. Debe poder demostrarse a través de la misma entrada pública que utilizarán las siguientes entregas, sin ejecutar el tracking existente ni almacenar imágenes o video. La fuente controlada permite verificar el producto antes de conectar YouTube; no se presenta como evidencia de precisión sobre transmisiones reales.

## Acceptance criteria

- [ ] Existe una entrada pública que recibe fuente, identidad del partido/video, perfil manual y destino, y devuelve estado de ejecución y alcance temporal procesado.
- [ ] El flujo incluye imágenes temporizadas, aplicación de regiones, un motor OCR preentrenado, validación básica del reloj, consolidación y exportación; no se limita a escribir CSV a partir de filas ya preparadas.
- [ ] El perfil mínimo identifica diseño/versión, geometría y regiones seleccionadas manualmente mediante configuración explícita. La interfaz interactiva se incorpora en T3.
- [ ] Se generan `ocr_frames.csv` e `intervalos_revision.csv` con todos los encabezados acordados en el padre, identidad de fuente/perfil y valores vacíos explícitos para campos auxiliares aún no implementados.
- [ ] Las lecturas conservan texto bruto, segundos interpretados, validez y confianza documentada o vacía. La visibilidad del marcador no se confunde automáticamente con el éxito del OCR.
- [ ] Se demuestran una secuencia descendente limpia, una detención sostenida y una zona sin información suficiente, con estados `running`, `stopped` y `unknown`; no se declara una detención solo por dos lecturas iguales a 2 FPS.
- [ ] Los intervalos usan inicio inclusivo y fin exclusivo, están ordenados y cubren el alcance procesado sin solapamientos ni huecos silenciosos. Distinguen `clock_interval` e `insufficient_info`.
- [ ] El muestreo inicial de 2 FPS y los parámetros de estabilización son configurables. Los tiempos provienen del medio, no del tiempo que tarda la ejecución.
- [ ] Un tramo continuo no se interpreta como una única jugada ni se filtra por tipo de acción, recall o cuota de minutos.
- [ ] Las pruebas ejercitan la entrada pública con fuentes controladas en memoria y verifican los dos CSV, sus estados y que no se guarden videos, imágenes o recortes. Se distingue la evidencia con OCR real de las pruebas con dependencias sustituidas.
- [ ] El procesamiento permanece independiente del pipeline de tracking y no introduce requisitos de modelos de jugadores ni refactorizaciones amplias del código existente.

## Blocked by

None (can start immediately).

## Routing

executor: codex
complexity: l
reviewer: none
fallback: none
risk: medium
