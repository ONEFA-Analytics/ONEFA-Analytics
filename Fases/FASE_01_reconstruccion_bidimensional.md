# Fase 1 — Reconstrucción bidimensional de las jugadas

## Intención principal

Se quiere convertir el **video de una jugada de la ONEFA** en una representación vista desde arriba, sobre un plano que corresponda al campo de fútbol americano. En lugar de depender únicamente de la grabación, se busca conocer, a lo largo de la jugada, en qué lugar del campo se encuentra cada jugador que logra observarse y cómo se desplaza.

Esta fase representa el vínculo entre el material audiovisual y todas las interpretaciones tácticas posteriores. El objetivo es **generar coordenadas y trayectorias propias desde video ONEFA**, no limitarse a visualizar coordenadas ya disponibles en un dataset externo.

## Qué debería permitir observar el resultado

Interesa disponer de una vista espacial de una jugada en instantes individuales, como fotografías tácticas de momentos relevantes, y también de una representación de su desarrollo continuo. Se imagina una visualización bidimensional que muestre puntos sobre el campo y sus recorridos, de manera que sea posible analizar tanto la alineación antes de iniciar la acción como los desplazamientos posteriores.

La idea de «trayectoria» no se reduce a la ubicación en un fotograma: debe haber continuidad temporal suficiente para interpretar que se está observando a un mismo jugador a lo largo de la jugada. La referencia espacial debe tener sentido futbolístico, independientemente de dónde haya colocado la cámara al jugador dentro de la imagen.

## Restricciones que no se deben olvidar

Un jugador puede quedar tapado por otros, salir del encuadre o aparecer únicamente en una parte de la jugada. También puede cambiar la vista de la cámara mientras continúa la acción. Es fundamental conservar la diferencia entre posiciones realmente observadas, estimaciones inciertas y fragmentos sin información.

El problema no termina en dibujar puntos visualmente convincentes: si las posiciones o las identidades de los jugadores son incorrectas, los análisis de rutas y conceptos ofensivos posteriores también lo serán. La viabilidad deberá valorarse a partir de videos concretos de la ONEFA y no de una suposición de que todos los partidos tienen cámara táctica.

## Conexión con las siguientes fases

La información espacial resultante debería poder utilizarse para estudiar dónde se alinean los jugadores, qué movimientos ejecutan, qué rutas parecen seguir y cómo se relacionan sus acciones dentro de una jugada. Por sí sola, esta fase **no pretende nombrar una formación, un concepto ofensivo o una jugada de Madden**.

## Alcance aún abierto

Todavía no se ha seleccionado la forma de extraer las posiciones, mantener la identidad de los jugadores, construir el plano, medir la calidad ni mostrar las animaciones. Esas son decisiones técnicas pendientes de investigar, no instrucciones implícitas de este documento.
