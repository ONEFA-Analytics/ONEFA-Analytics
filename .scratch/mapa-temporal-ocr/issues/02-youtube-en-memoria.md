# T2: Procesar YouTube en memoria con tiempos de origen y resultados parciales explícitos

Publicado: https://github.com/ONEFA-Analytics/ONEFA-Analytics/issues/3

Status: ready-for-agent

## Parent

https://github.com/ONEFA-Analytics/ONEFA-Analytics/issues/1

## What to build

Permitir que el analista entregue el enlace de una transmisión terminada de YouTube y obtenga los dos CSV usando el flujo de T1. El transporte y la decodificación deben mantener memoria acotada, conservar tiempos de origen y comunicar claramente errores o resultados incompletos, sin almacenar multimedia.

## Acceptance criteria

- [ ] Una URL de transmisión terminada puede recorrer el flujo completo desde adquisición hasta ambos CSV usando un perfil configurado explícitamente.
- [ ] Se normalizan espacios y parámetros de reproducción/playlist, se analiza desde el comienzo y se conserva URL canónica e identificador de video. No se exportan URLs firmadas como identidad de fuente.
- [ ] Video, frames y recortes pasan por memoria acotada y se liberan progresivamente. No hay descarga a archivos temporales, almacenamiento de video ni acumulación en RAM de todo el partido.
- [ ] El presupuesto de memoria y la forma de comprobarlo quedan documentados. Una prueba con una fuente prolongada demuestra que el búfer no crece con la duración total.
- [ ] Los tiempos de las filas y los límites de intervalos corresponden al medio original aunque varíen la latencia de red y la velocidad del OCR.
- [ ] Al terminar correctamente se declara el alcance completo comprobado. Ante fallo de acceso, HTTP o decodificación se devuelve un estado fallido o parcial reconocible, conservando como parciales explícitas las filas válidas ya producidas cuando sea posible.
- [ ] Los resultados parciales no aparentan cubrir el resto del partido. Los huecos conocidos dentro del alcance procesado permanecen desconocidos y no se rellenan con lecturas inventadas.
- [ ] La resolución usada y cualquier limitación de acceso se comunican; listar formatos o leer metadatos no se considera evidencia de haber analizado las imágenes.
- [ ] Las pruebas automáticas controlan la fuente remota y los fallos sin depender de YouTube, verificando los CSV, tiempos, estado de ejecución y ausencia de persistencia multimedia.
- [ ] Se realiza una comprobación real acotada con la fuente del piloto ESPN y se informa su alcance efectivo. Esa prueba no sustituye la validación completa del OCR ni del partido.

## Blocked by

- https://github.com/ONEFA-Analytics/ONEFA-Analytics/issues/2 — T1: Generar los dos CSV para un marcador fijo

## Routing

executor: codex
complexity: l
reviewer: none
fallback: none
risk: medium
