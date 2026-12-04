# Auditoría comparativa de PDF Smart a Markdown · v1 y v2

- Actualizado: el 2026-12-03 02:46
- Rol de ejecución: auditoría técnica y cotejo de escaneos con Markdown
- Autor: Sam (asistenta IA del Sr. Wolfan)

**Dictamen propuesto.** Seguir con v2 como motor candidato y conservar v1 para comparación hasta corregir el orden de lectura y los ejercicios que pierden espacios de respuesta.

## Base y alcance

Auditoría de implementación bajo refinamiento-multiagente V7. La mesa de diciembre sobre el diseño de v2 es un antecedente. Esta mesa evalúa los dos conversores ejecutables. Sam realizó el contraste y la síntesis. La independencia respecto de la autoría del código queda sin verificar. La auditoría documenta resultados y propuestas.

- Referencia de aceptación: [especificación consolidada, §5](pdf_smart_a_md_02_consolidado.md). Huellas SHA-256 de la CLI, paquete y pruebas, agregados en orden de ruta relativa con separadores NUL: v1 `5e450f9d84b93051a0df0bda6881cec625f873ff946c2d92f7d9a5b375bb823f`, v2 `eb85542be369d63bfc8b96535081d8d05893581aa11386315bf81f1957809d4c`.
- Misma entrada para las dos versiones: 11 PDF de la carpeta de v1. Se ejecutó cada CLI con `--solo-md --progreso silencio` y un destino aparte. Se cotejaron los números de los índices con recortes de ambos extremos del pie de cada escaneo. El CSV adjunto identifica PDF y posición física de la hoja. La comparación de contenido se limita a las fichas y páginas citadas.
- Se ejecutaron las suites incluidas: 6 pruebas de v1 y 7 de v2 aprobadas. V2 prueba la reconciliación con datos sintéticos y el ensamblado con coordenadas construidas. Las ejecuciones de CLI con escaneos reales añaden una comprobación que esas pruebas unitarias no cubren.

## Ronda 1 · Contraste de Sam

### H01 · Numeración

| Resultado frente al pie impreso | v1 | v2 |
| --- | ---: | ---: |
| Hojas con valor arábigo asignado (209 hojas) | 173 | 209 |
| Coincidencias en páginas arábigas (208 hojas) | 172 | 207 |
| Valores asignados que contradicen el pie | 1 | 2 |
| Hojas sin número arábigo asignado | 36 | 0 |

Detalle individual en el [cotejo de las 209 hojas](comparativa_v1_v2_pies_de_pagina.csv). Una hoja lleva el número romano ix y las otras 208, números arábigos. En la hoja 5 de `haven't.pdf`, v1 leyó 2 y v2 leyó 38 directamente. En el PDF de dos hojas llamado `2.pdf`, v1 acertó la página 14 y v2 leyó 114. En la primera hoja de Classroom Language, al faltar lectura directa, v2 prolongó hacia atrás la secuencia 3, 5, 7 y asignó 1 al pie ix. En este libro se mezclan preliminares y páginas arábigas.

- Métodos v1. digito_restaurado (1), pastilla_aislada (66), sin_numero (36), tira_invertida (106).
- Métodos v2. pastilla_aislada (179), serie_inferida (7), tira_invertida (23).

### H02 · Tablas, ejemplos y texto de los tres patrones

En ejecuciones independientes de cada página con ambas CLI se obtuvieron estos resultados. La distancia cuenta inserciones, supresiones y sustituciones de palabras frente al MD patrón, incluidas cabeceras y palabras en tablas. Se pasaron las letras a minúscula, se normalizaron apóstrofos y se excluyeron marcas GFM y puntuación. Por ello los checks se evaluaron aparte. Esta métrica mide coincidencia con la referencia editorial, no toda la fidelidad visual ni la precisión OCR de las 209 hojas.

| Entrada y longitud del patrón | Ediciones v1 | Ediciones v2 | Comprobación de estructura |
| --- | ---: | ---: | --- |
| 002.pdf, página impresa 38, 218 palabras | 74 | 11 | V2 genera 9 × 3 casillas y empareja 1/4, 2/5 y 3/6. La instrucción termina en «Then» y pierde «compare with a partner». |
| 010.pdf, 227 palabras | 45 | 0 | Recupera los 11 términos y los ejemplos impresos en las dos columnas. |
| 011.pdf, 161 palabras | 48 | 0 | Recupera las cuatro fichas, las 19 casillas vacías y el único ejemplo marcado. |

La distancia agregada baja de 167/606 a 11/606 en referencias conocidas durante el desarrollo. Las diferencias en signos y saltos de línea quedan fuera del cómputo.

### H03 · Regresión del orden de lectura y los huecos

- **159.** El artículo empieza con el párrafo 1 y sigue con el 2 sobre Christian Bale. V1 conserva esa transición. V2 introduce «10-day military boot camp» entre ambos; la frase pertenece al párrafo 3. El ensamblador reconoce columnas pero vuelve a ordenar bloques según su altura vertical. [Escaneo](../salida/a2/pdf/159.pdf) · [Ordenamiento final](../../pdf-smart-a-md-v2/pdf_smart_a_md_v2/pasadas/pasada4_ensamblador_md.py#L696).
- **161.** El PDF contiene un diálogo A/B para completar pronombres relativos. V1 conserva huecos como «I like films _____ have a strong message». En v2, «have a strong message» queda pegado a la intervención anterior e «I like films» aparece mezclado con la siguiente pregunta. El estudiante pierde la posición donde debe responder. [Escaneo](../salida/a2/pdf/161.pdf).

### H04 · Una tabla detectada no garantiza que el ejercicio esté completo

En la 012, v2 reconstruye las ocho opiniones frente a las cuatro personas. Más abajo, la tabla de entrevistas se convierte en un renglón con tres nombres de columna y otro con tres preguntas. Faltan las filas 4 y 5 que debe completar el alumno. En la misma página se ve una marca en «playing soccer» bajo Nami que el MD deja vacía. El código restringe los ejemplos marcados a la primera fila. La naturaleza de una marca individual debe cotejarse con una referencia antes de clasificarla como lápiz. [Escaneo](../salida/a2/pdf/012.pdf) · [Regla de marcas](../../pdf-smart-a-md-v2/pdf_smart_a_md_v2/pasadas/pasada2_geometria_visual.py#L202).

### H05 · El filtro de lápiz tiene un alcance mayor al acordado

El diseño limita el descarte a zonas de respuesta. El código calcula el percentil de gris de cada línea OCR y descarta cualquier línea con percentil 2 superior a 168. La condición se aplica también fuera de las líneas de respuesta. Hay riesgo de perder texto impreso tenue. Esta lectura del código no determina la causa particular del recorte de la página 38. [Filtro](../../pdf-smart-a-md-v2/pdf_smart_a_md_v2/pasadas/pasada3_ocr_diferencial.py#L99).

## Ronda 2 · Síntesis de Sam

| ID | Resolución | Consecuencia y criterio de salida propuesto |
| --- | --- | --- |
| H01 | Aceptado | Conservar lectura cruda, final y método. Incorporar como regresiones los desaciertos que identifica el CSV. Exigir que la hoja romana conserve su condición de preliminar. |
| H02 | Aceptado dentro de la muestra | Mantener las tres fichas y exigir también instrucciones completas. Evaluar páginas ajenas a la calibración antes de proyectar resultados al libro. |
| H03 | Aceptado, prioritario | Mantener el orden dentro de cada columna y los turnos con sus huecos. En 159, reconstruir la secuencia íntegra de los párrafos 1–4. En 161, verificar cada turno A/B y la ubicación de los espacios de respuesta. |
| H04 | Aceptado en parte | La pérdida de la tabla 7A está comprobada. Usar sus cinco filas y tres compañeros como prueba. Curar las marcas dudosas antes de usar la 012 para medir limpieza de manuscritos. |
| H05 | Aceptado como diferencia de implementación | Aplicar el filtro dentro de zonas identificadas o medir el efecto del filtro global sobre impresos tenues fuera de ellas. |

Estado de la revisión: contraste y síntesis realizados. La aceptación de v2 como sustituto general queda abierta hasta resolver las regresiones pedagógicas y repetir el cotejo. No se midió la fidelidad textual página por página de todo el libro.
