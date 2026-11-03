# Fase 5 — Registro de jugadas y contexto de partido

## Intención principal

Se quiere crear un **historial consultable de las jugadas de partidos de la ONEFA** que conecte lo sucedido en el campo con el contexto competitivo de cada acción. Ya no se trataría solamente de ver rutas o reconocer un concepto, sino de saber **qué jugada se observó, quién la ejecutó, en qué situación y con qué resultado**.

## Qué se desea entender de cada jugada

Interesa registrar a los equipos ofensivo y defensivo; el encuentro y momento en que ocurrió la jugada; la situación del partido, incluida oportunidad, distancia, posición del balón y marcador cuando esa información pueda recuperarse; la descripción táctica producida en otras fases; y el resultado observado, como avance, retroceso, anotación, pérdida de balón o cambio de posesión, cuando aplique.

También debería conservarse el vínculo con el fragmento de video y con la representación espacial de la jugada, para poder revisar posteriormente si una interpretación fue correcta.

## Particularidades de ONEFA

No debe suponerse que exista una base pública completa de play-by-play con los mismos detalles disponibles para la NFL. Parte de la información puede aparecer en la transmisión, crónicas, estadísticas o registros institucionales, pero otras variables quizá no se puedan recuperar de forma fiable. Se espera que la disponibilidad cambie entre partidos y temporadas.

Un registro incompleto, pero transparente, es preferible a uno que invente valores no observados. Es importante conservar la distinción entre contexto confirmado, información inferida y datos faltantes.

## Relación con la fase de playbooks

La acumulación de estas jugadas permitirá responder preguntas que las coordenadas por sí solas no contestan: qué conceptos se utilizaron en determinadas oportunidades, con cierta distancia por avanzar, en distintas posiciones de campo o con ventajas y desventajas en el marcador, y qué resultados obtuvieron.

## Alcance aún abierto

Todavía no se ha elegido una estructura de almacenamiento, una fuente principal de contexto, un nivel de automatización ni una forma definitiva de tratar errores o información ausente. Este documento solo establece el propósito del registro y su relación con el resto del proyecto.
