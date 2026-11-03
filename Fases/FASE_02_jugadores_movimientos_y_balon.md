# Fase 2 — Reconocimiento de jugadores, movimientos y balón

## Intención principal

Una vez que exista una representación espacial de una jugada, se quiere **atribuir significado futbolístico a los movimientos y posiciones observados**. La fase busca ir más allá de saber que un punto se movió de un lugar a otro: interesa comprender a qué equipo pertenece, cuál parece ser el papel del jugador en la formación y qué hizo durante la acción.

## Qué información interesa comprender

Se quiere diferenciar a los integrantes de la ofensiva y la defensiva, reconocer posiciones o roles futbolísticos y entender cómo las ubicaciones previas al inicio de la jugada se relacionan con el movimiento posterior. También interesa interpretar rutas de receptores, desplazamientos de corredores y quarterbacks y actividades de jugadores que no salen a recibir pases.

Conviene distinguir conceptualmente entre **la posición habitual de un jugador**, **el lugar donde se alinea en una jugada** y **la acción que ejecuta durante esa jugada**. No siempre son equivalentes. El sistema deberá poder expresar incertidumbre cuando los movimientos sean compatibles con varias interpretaciones.

Un elemento especialmente importante es el **balón**. Se desea comprender su localización cuando sea visible y, cuando el material lo permita, los eventos o cambios de posesión relevantes. El interés no se limita a identificar quién termina con el balón: esto ayudará a distinguir mejor carreras, pases, amagos, pantallas y otras variantes cuyo diseño depende de varias acciones simultáneas.

## Límites de lo observable

En numerosas secuencias el balón estará oculto, y algunos movimientos estarán fuera del encuadre. Por eso no puede asumirse que toda interpretación sobre posesión o tipo de jugada se obtendrá con certeza. Tampoco debe confundirse el resultado de una jugada con lo que probablemente se diseñó: una acción que termina como carrera podría provenir de un diseño de pase.

## Conexión con las siguientes fases

Esta interpretación de los movimientos es una fuente central de información para comparar jugadas reales con referencias tácticas y reconocer conceptos completos. El propósito final no es producir clasificaciones individuales aisladas, sino contribuir a una descripción coherente de **la jugada como conjunto**.

## Alcance aún abierto

No se ha decidido cuáles serán las categorías definitivas, cómo se inferirán roles o movimientos, ni qué información será suficientemente observable en los videos de ONEFA. El chat dedicado a esta fase deberá explorar primero esos problemas sin asumir modelos o reglas ya elegidos.
