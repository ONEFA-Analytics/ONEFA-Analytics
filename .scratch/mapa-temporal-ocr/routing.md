# Asignación de tickets del mapa temporal OCR

Publicación aprobada por el usuario. Routing verificado sin cambios en requisitos, estado ni dependencias.

| Ticket | Ejecutor | Complejidad | Riesgo | Revisor | Fallback | Bloqueado por |
| --- | --- | --- | --- | --- | --- | --- |
| [T1 / #2](https://github.com/ONEFA-Analytics/ONEFA-Analytics/issues/2) | codex | l | medium | none | none | Ninguno |
| [T2 / #3](https://github.com/ONEFA-Analytics/ONEFA-Analytics/issues/3) | codex | l | medium | none | none | #2 |
| [T3 / #4](https://github.com/ONEFA-Analytics/ONEFA-Analytics/issues/4) | antigravity | m | low | none | codex | #3 |
| [T4 / #5](https://github.com/ONEFA-Analytics/ONEFA-Analytics/issues/5) | codex | m | medium | none | none | #2 |
| [T5 / #6](https://github.com/ONEFA-Analytics/ONEFA-Analytics/issues/6) | antigravity | m | medium | none | codex | #2 |
| [T6 / #7](https://github.com/ONEFA-Analytics/ONEFA-Analytics/issues/7) | antigravity | m | low | none | codex | #3 |
| [T7 / #8](https://github.com/ONEFA-Analytics/ONEFA-Analytics/issues/8) | codex | m | medium | none | none | #5, #6 |
| [T8 / #9](https://github.com/ONEFA-Analytics/ONEFA-Analytics/issues/9) | antigravity | m | medium | none | codex | #4, #7, #8 |

## Motivos

- **T1:** Define la entrada pública, el flujo completo y sus contratos iniciales.
- **T2:** Integra adquisición remota, tiempos del medio, memoria acotada y fallos de acceso aún no resueltos de extremo a extremo.
- **T3:** Añade selección manual y persistencia de perfiles sobre el contrato existente, con requisitos definidos.
- **T4:** Debe resolver inferencia temporal, incertidumbre y límites ante lecturas ambiguas.
- **T5:** Extiende el flujo existente con campos, estados y anotaciones auxiliares de comportamiento definido.
- **T6:** Integra el catálogo con la ejecución existente y verifica identidad, normalización y partes.
- **T7:** Define el contrato de referencia y las reglas de comparación temporal y de cobertura que sustentan la evaluación.
- **T8:** Coordina catálogo, perfiles y evaluación ya implementados, preservando la revisión humana y sus pendientes.

No se asignó qwen7b: ninguna entrega se limita a un cambio pequeño y determinista de uno o dos archivos.
Se aplicaron los revisores y fallbacks normales de la habilidad, sin excepciones.

Primer ticket disponible: [T1 / #2](https://github.com/ONEFA-Analytics/ONEFA-Analytics/issues/2).
Los ejecutores son metadatos de planificación; no se ha iniciado la implementación.
