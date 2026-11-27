# Mapa temporal del marcador y los relojes de transmisiones ONEFA mediante OCR

Estado: alcance y enfoque de pruebas confirmados por el usuario. Publicada como [issue #1](https://github.com/ONEFA-Analytics/ONEFA-Analytics/issues/1) con la etiqueta `ready-for-agent`.

## Problem Statement

El analista necesita localizar tramos de una transmisión de ONEFA para revisar y separar manualmente las jugadas, sin guardar el partido completo ni clips en disco. Actualmente dispone de un catálogo de enlaces de YouTube y de una propuesta de OCR que todavía plantea clasificar candidatos a jugada y extraer clips.

El resultado requerido es más concreto: saber cuándo se ve el marcador y cuándo el reloj del partido está corriendo, detenido o no puede determinarse. Si dos o más jugadas transcurren dentro de un tramo continuo con el reloj corriendo, el analista necesita recibir ese tramo completo y dividirlo por su cuenta. El reloj puede seguir avanzando entre jugadas; sus lecturas no identifican por sí solas el snap, el final de una acción ni el tipo de jugada.

Las transmisiones utilizan marcadores diferentes. Una configuración que funciona para un diseño no debe considerarse validada para otras emisoras, temporadas o variantes del mismo marcador.

## Solution

Procesar transmisiones terminadas y disponibles en YouTube mediante transferencia a un búfer temporal en memoria. El analista selecciona manualmente las regiones del marcador y utiliza un perfil correspondiente a su diseño. El sistema muestrea imágenes, obtiene lecturas mediante OCR preentrenado, valida su coherencia temporal y exporta dos archivos:

- `ocr_frames.csv`: una fila por frame muestreado, con sus lecturas, validez y estado estimado de los relojes.
- `intervalos_revision.csv`: tramos consecutivos del video que muestran la visibilidad del marcador y el estado del reloj del partido, conservando también las señales disponibles del reloj de jugada y de down/distancia.

Se incluyen los tramos con reloj corriendo, detenido y desconocido. La falta de evidencia queda identificada como `insufficient_info`; no se interpreta como ausencia de jugadas. Los tramos continuos no se dividen automáticamente por posibles jugadas. El analista vuelve a la transmisión original usando los tiempos del CSV y realiza la separación manual cuando la necesita.

Un partido piloto por diseño de marcador se revisa completo para evaluar las lecturas y las transiciones. Se eliminan los objetivos anteriores de encontrar el 90 % de las jugadas y limitar la revisión a 30 minutos: no corresponden al producto finalmente acordado.

## User Stories

1. Como analista, quiero seleccionar una transmisión terminada de YouTube, para analizar un partido que ya está disponible completo.
2. Como analista, quiero utilizar el catálogo MatchLinks, para conservar la relación entre partido, emisora y fuente.
3. Como analista, quiero que se limpien espacios y parámetros de inicio de los enlaces, para analizar el video desde su comienzo y mantener tiempos reproducibles.
4. Como analista, quiero distinguir el partido de cada video que lo compone, para manejar transmisiones publicadas en varias partes sin confundir sus tiempos.
5. Como analista, quiero procesar el video en un búfer temporal, para evitar almacenar partidos, clips o colecciones de frames.
6. Como analista, quiero que el procesamiento libere las imágenes ya consumidas, para que la memoria no crezca con la duración del partido.
7. Como analista, quiero seleccionar manualmente las regiones del marcador, para adaptar la lectura a cada diseño de transmisión.
8. Como analista, quiero reutilizar perfiles de marcador identificables, para evitar repetir una configuración cuando el diseño es compatible.
9. Como analista, quiero distinguir variantes de marcador de una misma emisora, para no aplicar silenciosamente un perfil incompatible.
10. Como analista, quiero identificar un partido piloto por diseño, para comprobar su configuración antes de usarla en otros partidos.
11. Como analista, quiero una fila por frame muestreado, para auditar las lecturas que sustentan los intervalos.
12. Como analista, quiero conservar el texto OCR junto con su interpretación y validez, para reconocer errores de lectura.
13. Como analista, quiero conocer la visibilidad del marcador independientemente del éxito del OCR, para distinguir un gráfico ausente de un gráfico ilegible.
14. Como analista, quiero saber cuándo el reloj del partido corre, se detiene o queda desconocido, para orientarme en la transmisión.
15. Como analista, quiero registrar el reloj de jugada cuando aparezca, para disponer de una señal adicional durante la revisión.
16. Como analista, quiero conservar down y distancia cuando sean legibles, para consultar contexto sin convertirlo en una clasificación automática de jugadas.
17. Como analista, quiero que los campos opcionales puedan faltar, para analizar transmisiones que no muestran toda esa información.
18. Como analista, quiero que una lectura aislada incoherente no genere falsas transiciones, para evitar intervalos fragmentados por errores del OCR.
19. Como analista, quiero recibir el inicio y el fin de cada tramo, para abrir la zona correspondiente del video original.
20. Como analista, quiero conservar los tramos con reloj detenido, para poder revisarlos aunque no haya disminución visible del tiempo.
21. Como analista, quiero que los periodos sin información suficiente queden explícitos, para decidir si necesito revisarlos.
22. Como analista, quiero que un tramo continuo con varias jugadas permanezca unido, para separarlas manualmente según lo que observe.
23. Como analista, quiero localizar posibles reinicios del reloj de jugada y cambios de down dentro de un tramo, para utilizarlos como ayudas de revisión sin imponer cortes.
24. Como analista, quiero que los resultados no aseguren que existe una jugada por cada fila, para interpretar correctamente lo que el sistema observó.
25. Como analista, quiero conservar todos los intervalos, para no perder información por una cuota de minutos o por filtros de tipo de jugada.
26. Como analista, quiero identificar la fuente y el perfil de cada resultado, para poder revisar o repetir el análisis.
27. Como analista, quiero reconocer cuándo un análisis quedó incompleto, para no confundir un fallo de acceso con un partido completamente procesado.
28. Como revisor, quiero comparar los resultados de cada piloto con una revisión completa del partido, para medir errores que no aparecen al revisar únicamente intervalos seleccionados.
29. Como revisor, quiero medir las lecturas de ambos relojes por separado, para distinguir sus problemas de reconocimiento.
30. Como revisor, quiero evaluar los cambios de estado y la cobertura de lecturas válidas, para saber si el mapa temporal es útil para ese diseño de marcador.
31. Como mantenedor, quiero probar el flujo completo contra sus CSV observables, para poder modificar la implementación interna sin cambiar el comportamiento acordado.
32. Como mantenedor, quiero separar las pruebas deterministas de los pilotos reales, para no presentar datos sintéticos ni un acceso parcial a YouTube como evidencia de precisión del OCR.

## Implementation Decisions

### Contrato y relación con el código existente

- La unidad de salida es un intervalo de observación del marcador y del reloj, no una jugada confirmada. `running` significa que el tiempo restante disminuye de forma plausible; no significa que haya acción deportiva durante todo el tramo.
- Proporcionar una única entrada pública de procesamiento que reciba la fuente seleccionada, su identidad de partido/video, el perfil manual del marcador y el destino de los dos CSV. Debe devolver también un estado de ejecución y el alcance temporal efectivamente procesado. La sintaxis concreta de la interfaz es una decisión de implementación.
- Mantener separada esta entrada del procesamiento de tracking existente, que exige un archivo local, trabaja a la frecuencia nativa y genera video anotado y otros artefactos. No ejecutar ese flujo para obtener estos CSV.
- Las responsabilidades internas necesarias son adquisición y decodificación en memoria, aplicación del perfil y OCR, validación temporal y consolidación/exportación. Su organización no debe obligar al usuario ni a las pruebas a conocer cada módulo interno.
- Reutilizar las convenciones existentes de tiempos de origen, exportaciones deterministas y distinción entre observación, inferencia e información faltante cuando sean compatibles. No exigir un hash del archivo completo ni introducir dependencias de tracking o modelos de jugadores para esta función.

### Fuentes, perfiles y memoria

- La fuente de producción es una transmisión terminada de YouTube. El catálogo aporta equipo local, visitante, identificador del partido, fecha, emisora y enlace; también se debe poder ejecutar el piloto seleccionado a partir de su enlace.
- Normalizar enlaces sin heredar posiciones de reproducción o parámetros de playlist. Conservar una URL canónica y el identificador de video; no persistir URLs temporales firmadas como identificador de la fuente.
- Mantener separados el identificador de partido y el de video. Para partidos divididos en partes, generar resultados distinguibles por video y conservar tiempos relativos a cada fuente. No fabricar un eje continuo entre partes sin un alineamiento explícito.
- Usar la emisora como agrupación inicial, no como garantía de un único diseño. Cada perfil debe identificar su diseño/versión, geometría de referencia, regiones manuales y parámetros de muestreo y validación necesarios para reproducir sus resultados.
- La selección manual debe permitir reconocer la región del marcador y delimitar el reloj del partido, el reloj de jugada y down/distancia cuando existan. La interfaz concreta de selección no se fija en esta especificación.
- Verificar que la geometría del perfil corresponde a las imágenes procesadas. Un cambio de tamaño o diseño incompatible necesita adaptación manual; no se acepta leer silenciosamente otra zona como si fuera el mismo marcador.
- Procesar video, imágenes y recortes en memoria acotada, liberándolos progresivamente. No guardar el partido, fragmentos multimedia, capturas ni recortes como efecto del procesamiento. La persistencia de configuración y los dos CSV no constituyen almacenamiento de video.
- Transferir bytes del video sigue siendo necesario. No prometer que muestrear a pocos FPS reduce proporcionalmente el tráfico de red ni que la memoria puede contener el partido completo.
- Usar inicialmente 2 frames por segundo como configuración de partida de la propuesta. La tasa y los parámetros de estabilización deben ser explícitos y ajustables durante el piloto; no se promete precisión de límites superior a la evidencia temporal disponible.
- Conservar las marcas temporales del medio. No calcular el tiempo de origen a partir de la duración real de las peticiones de red ni del tiempo de ejecución del OCR.
- Un error de acceso o decodificación debe producir un resultado incompleto o fallido reconocible. Se pueden conservar las filas ya obtenidas como resultados parciales explícitos, pero no afirmar cobertura del resto del partido ni inventar lecturas para completarlo.

### Lecturas y reglas temporales

- Utilizar OCR preentrenado; no entrenar una red neuronal propia en esta fase. FFmpeg, un transporte HTTP en memoria y un motor como Tesseract o PaddleOCR son opciones compatibles, no una selección de motor ya validada.
- Distinguir presencia del marcador de legibilidad de sus campos. Un marcador puede estar visible y tener un reloj ilegible. Cuando ni siquiera pueda establecerse su presencia, conservar el estado desconocido en lugar de afirmar ausencia.
- Validar formatos, rangos y coherencia temporal. Guardar el texto bruto aunque su conversión se rechace; un dato faltante se representa vacío, nunca como cero observado.
- Estimar el reloj del partido como `running`, `stopped` o `unknown` usando varias muestras. Dos lecturas iguales a 2 FPS no bastan por sí solas para afirmar una detención: el gráfico puede actualizarse una vez por segundo.
- Confirmar las transiciones con evidencia suficiente y filtrar errores aislados. Los periodos realmente ambiguos permanecen desconocidos; no prolongar silenciosamente un estado conocido sobre huecos de lectura.
- Ante saltos incoherentes, correcciones del reloj, cambios de periodo o discontinuidades de la fuente, evitar inferir una jugada o continuidad inexistente. No se exige un clasificador automático de la causa del salto.
- Analizar el reloj de jugada por separado: `counting_down`, `stable`, `possible_reset`, `not_visible` o `unknown`. Su ausencia no invalida una lectura fiable del reloj del partido.
- Registrar down y distancia como contexto opcional. Los reinicios del reloj de jugada y los cambios de contexto son señales auxiliares, no confirmaciones de snap o final de jugada.
- El mapa describe lo que muestra la transmisión. No verifica que el gráfico refleje correctamente el estado arbitral ni identifica automáticamente repeticiones televisivas.

### Contrato de los dos CSV

- Ambos CSV deben ser legibles con herramientas estándar, tener encabezados estables, orden temporal determinista, valores faltantes explícitos y campos de identificación de fuente y perfil. Aplicar escape CSV correcto a los textos y anotaciones.
- Identidad común mínima: `match_id`, `video_id`, `source_url`, `broadcast` y `profile_id`. El perfil identificado debe conservar sus parámetros para reproducir el análisis.
- `ocr_frames.csv` conserva una fila por frame efectivamente muestreado. Campos de observación: `video_time_s`, `scoreboard_visible`, `game_clock_raw`, `game_clock_s`, `game_clock_valid`, `game_clock_state`, `play_clock_raw`, `play_clock_s`, `play_clock_valid`, `play_clock_state`, `down`, `distance` y `ocr_confidence`.
- `scoreboard_visible` admite `true`, `false` y vacío cuando no se puede determinar. `ocr_confidence` debe documentar qué representa; si el motor no proporciona un indicador utilizable queda vacío. No presentarlo como una probabilidad calibrada de acierto ni usarlo para sustituir los indicadores de validez por campo.
- `intervalos_revision.csv` conserva una fila por tramo consolidado. Campos mínimos: `start_s`, `end_s`, `scoreboard_visible`, `game_clock_start`, `game_clock_end`, `game_clock_state`, `play_clock_start`, `play_clock_end`, `play_clock_state`, `play_clock_reset_count`, `down_start`, `down_end`, `distance_start`, `distance_end`, `classification`, `reason` y `notes`, además de la identidad común.
- `game_clock_start` y `game_clock_end` conservan la primera y última lectura válida, en formato de reloj. El resto de campos de inicio/final conserva las primeras y últimas lecturas válidas de su variable; si no hay lecturas válidas, queda vacío.
- En los intervalos, `classification` distingue `clock_interval` de `insufficient_info`. La etiqueta anterior `candidate` deja de representar el propósito del producto. `insufficient_info` indica que no se pudo establecer el estado del reloj del partido; `reason` explica, cuando se sabe, si faltó el marcador, falló el OCR o hubo una discontinuidad.
- La ausencia de reloj de jugada o down/distancia, por sí sola, no convierte un intervalo con reloj del partido conocido en `insufficient_info`.
- Consolidar tramos consecutivos por visibilidad del marcador y estado estabilizado del reloj del partido, manteniendo la identidad del perfil. No fusionar tramos separados por información desconocida ni por un cambio de fuente o perfil.
- Los intervalos usan inicio inclusivo y fin exclusivo, con duración positiva y límites expresados en segundos del video de origen. Deben cubrir sin solapamientos ni huecos silenciosos el alcance temporal declarado como procesado. Cualquier tramo conocido sin evidencia suficiente se conserva explícitamente como desconocido.
- `game_clock_state` no utiliza `mixed` en el CSV de intervalos: un cambio confirmado de ese estado establece un límite. `play_clock_state` sí puede ser `mixed`, porque sus variaciones no dividen el tramo principal.
- No dividir un intervalo únicamente porque cambie el down o se reinicie el reloj de jugada. Conservar esos eventos con su tiempo de origen en una anotación estructurada dentro del mismo CSV, además del contador de posibles reinicios, para que el analista pueda localizarlos. No se necesita un tercer CSV de eventos.
- Un tramo con reloj corriendo que abarque varias jugadas permanece completo. No añadir automáticamente `snap_time_s`, `play_end_time_s` o `valid_play`, ni presentar cada intervalo como una jugada confirmada. La edición y separación manual posterior pertenecen al flujo del analista.
- No filtrar por jugada ofensiva, equipos especiales, pausa, repetición ni duración acumulada. No limitar la cantidad de intervalos ni la duración total de los resultados a 30 minutos.

## Testing Decisions

El usuario confirmó probar el flujo completo mediante un único contrato público: fuente y perfil del marcador → ambos CSV y estado de ejecución. Las pruebas deben comprobar comportamiento observable, no el número de llamadas entre funciones, los detalles del suavizado ni la estructura privada de los módulos.

- Preferir pruebas de integración sobre esa entrada pública. Usar fuentes y secuencias controladas en memoria para que las pruebas ordinarias no dependan de la disponibilidad de YouTube. Sustituir dependencias externas cuando sea necesario sin convertir sus detalles internos en el contrato de prueba.
- Comprobar adquisición, aplicación del perfil, procesamiento temporal y exportación conjuntamente. Afirmar sobre las filas y los tiempos exportados, la conservación de datos faltantes, los estados de salida y la ausencia de persistencia multimedia.
- La implementación existente aporta precedentes de pruebas con pytest sobre la entrada de ejecución, exportaciones CSV deterministas, conservación de tiempos de video y estados de evaluación explícitos. Su lector actual requiere archivos locales: no constituye una prueba existente de adquisición remota ni de OCR del marcador.
- Las pruebas controladas establecen corrección del contrato. Las pruebas con un motor OCR real y los pilotos revisados establecen calidad de lectura; no mezclar esas evidencias ni afirmar precisión deportiva a partir de fixtures sintéticos.
- Incluir un reloj descendente estable que atraviesa varios cambios de down y reinicios del reloj de jugada: debe producir un único tramo `running` si la visibilidad y la continuidad del reloj del partido se mantienen.
- Incluir reloj detenido, reanudación, marcador ausente, marcador presente pero ilegible, errores OCR aislados, campos opcionales ausentes y recuperación después de un hueco. Confirmar que las lecturas de 2 FPS no confunden una actualización por segundo con detenciones sucesivas.
- Incluir saltos o correcciones del reloj y discontinuidades de fuente. Verificar que no se producen interpretaciones automáticas de jugada ni continuidad artificial a través de evidencia desconocida.
- Incluir un video sin marcador legible: debe conservar el mapa de información insuficiente del alcance procesado, sin inventar valores y sin eliminar el video del resultado.
- Incluir varios perfiles, cambios incompatibles de geometría, enlaces con parámetros de reproducción, tiempos que no coinciden con el tiempo de ejecución y partidos divididos en partes. Comprobar identidad y tiempos relativos correctos.
- Incluir fallos de red o decodificación a mitad del procesamiento. El resultado debe indicar que es parcial o fallido y no aparentar cobertura completa.
- Verificar orden, tipos, escape CSV, tratamiento de vacíos y correspondencia entre lecturas e intervalos. Verificar inicio inclusivo/fin exclusivo, continuidad del alcance procesado y anotaciones temporales de eventos auxiliares.
- Verificar que el procesamiento no crea archivos de video, imágenes ni recortes, y que el consumo de memoria para la adquisición no crece con la duración total del partido. El presupuesto concreto de memoria se documentará en la implementación; no se acordó una cifra.
- Ejecutar un piloto por diseño de marcador, con revisión manual del partido completo. La revisión debe anotar presencia/legibilidad, lecturas de referencia y transiciones, no necesita construir un inventario exhaustivo de jugadas para calcular recall.
- Medir por perfil la exactitud de lectura del reloj del partido y del reloj de jugada por separado; cobertura de lecturas válidas y de estados desconocidos; confusiones entre `running`, `stopped` y `unknown`; errores temporales de las transiciones; y fragmentaciones o fusiones incorrectas de intervalos. Reportar también las condiciones y resolución procesadas.
- No se acordaron umbrales numéricos de aceptación para esas métricas. Registrar los resultados del piloto y las limitaciones de cada perfil, sin sustituirlos por el antiguo 90 % de jugadas ni declarar precisión validada a partir de una sola imagen.

## Out of Scope

- Procesamiento en vivo y garantías de latencia durante el partido.
- Almacenar el video completo, clips, capturas o recortes del marcador.
- Extraer, transcodificar o exportar clips confirmados.
- Detectar automáticamente snaps, finales de acción, número de jugadas o límites exactos de cada jugada.
- Clasificar jugadas ofensivas, equipos especiales, acciones anuladas o conceptos tácticos.
- Separar automáticamente acción deportiva y preparación entre jugadas.
- Garantizar que toda omisión de una jugada aparezca como `insufficient_info`.
- Identificar automáticamente todas las repeticiones televisivas o verificar el reloj oficial del campo.
- Localizar automáticamente el marcador o entrenar una red neuronal propia.
- Tracking de jugadores o balón, reconstrucción bidimensional, identidad de jugadores e integración táctica con el play-by-play.
- Construir un editor de jugadas o una aplicación de revisión de video.
- Usar recall de jugadas del 90 % o un máximo de 30 minutos de revisión como criterios de aceptación.
- Garantizar acceso permanente a las fuentes externas o precisión del OCR antes de evaluar cada perfil.

## Further Notes

- Esta especificación sustituye, para esta función, el alcance de la [propuesta preliminar de segmentación mediante OCR](propuesta_OCR_segmentacion_jugadas_ONEFA.md). El documento preliminar conserva decisiones anteriores sobre candidatos y extracción de clips que ya no son requisitos del alcance acordado.
- El catálogo inspeccionado contiene 94 enlaces únicos: Canal Once, 39; UANL, 22; Claro Sports, 20; ESPN, 13. Abarca 2022–2026. Son cuatro agrupaciones de emisora, no cuatro diseños de marcador ya comprobados.
- Dos partidos están divididos en partes. Hay enlaces con espacios finales y parámetros de reproducción. Estos son casos reales para la normalización y la trazabilidad, no motivos para editar destructivamente el catálogo.
- El primer piloto elegido es [UANL–TEC MTY, ONEFA 2025](https://www.youtube.com/watch?v=mBAEOHhuNo8), identificado como ESPN en el catálogo. Los metadatos consultados indican una transmisión concluida de 10 680 segundos, es decir, 2 h 58 min. El enlace del catálogo incluye un parámetro de inicio que no debe convertirse en el inicio del análisis.
- La exploración logró recibir un fragmento inicial de 2 MiB por HTTP y decodificar un frame de 640 × 360 en memoria mediante FFmpeg, sin cookies, credenciales ni archivos de video. Se utilizó un extractor con runtime JavaScript y un transporte HTTP que conservaba los encabezados públicos necesarios. Otros intentos de acceso devolvieron HTTP 403.
- Esa comprobación demuestra acceso y decodificación de un fragmento inicial, no lectura sostenida del partido, precisión temporal completa ni calidad del OCR. La imagen inspeccionada no mostraba el marcador de partido. La resolución adecuada y la legibilidad deben establecerse en el piloto.
- No se ha implementado el sistema ni ejecutado los pilotos de calidad al redactar esta especificación. Las decisiones técnicas aquí detalladas concretan el contrato acordado; el motor OCR, la interfaz de selección y los parámetros finales se determinarán durante la implementación y su evaluación.
