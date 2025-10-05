Este repositorio contiene la canalización que ya está implementada para construir un léxico a partir de referencias (izq/der), puntuar documentos y re-anclar las puntuaciones.

A continuación se describe carpeta por carpeta lo que hay en el proyecto y, para cada script/archivo relevante, el output que genera cuando se ejecuta la canalización.

Raíz del proyecto
- `build_lexicon.py`  
	- Qué hace: construye el léxico a partir de `Programas/izq` y `Programas/der` usando los métodos implementados (`wordscores` y `share_diff`). Aplica filtros y una stop-policy si está presente.
	- Output principal (escrito en la carpeta `outputs/`):
		- `lexicon_scores.csv` — léxico (columnas: word, score, method, nL, nR, pL, pR, ...).
		- `background_freq.csv` — frecuencias de fondo por palabra.
		- `lexicon_filter_stats.json` — estadísticas de filtrado aplicadas (conteos removidos/aceptados).
		- `params.json` — parámetros y metadatos usados en la ejecución.

- `score_docs.py`  
	- Qué hace: puntúa documentos (referencia y target) usando un léxico CSV (lee la columna `score`). Calcula matched tokens y coverage; puede aplicar limpieza previa con `--clean`.
	- Output típico:
		- `doc_scores_raw.csv` — puntuaciones crudas por documento (doc, ideo_score, matched_tokens, coverage, flag_low_coverage, total_tokens).
		- En la canalización se generan separadamente: `doc_scores_izq.csv`, `doc_scores_der.csv` (referencia) y `doc_scores_raw.csv` (targets temporales).

- `rescale_scores.py`  
	- Qué hace: re-ancla / re-escal a las puntuaciones crudas usando las referencias izq/der. Calcula S_L y S_R y produce la columna `ideo_rescaled`.
	- Output:
		- `doc_scores_rescaled.csv` — incluye columnas S_L, S_R, ideo_rescaled, zscore_within_target y las columnas originales.

- `audit_top_contributors.py`  
	- Qué hace: para cada documento target genera listados de los top contribuyentes (palabras con mayor contribución positiva y negativa).
	- Output:
		- `outputs/contributors/<doc>_top_pos.csv` y `outputs/contributors/<doc>_top_neg.csv` — CSV con los términos que más contribuyen al score del documento.

- `run_pipeline.py`  
	- Qué hace: orquesta la ejecución en orden. Llama a `build_lexicon.py`, luego a `score_docs.py` (para cada lado y para targets), luego a `rescale_scores.py` y finalmente a `audit_top_contributors.py`. Genera un reporte resumen.
	- Output adicional que genera al final:
		- `REPORT.json` y `REPORT.md` — resumen con top-terms, estadísticas de escala y tabla de documentos.

- `clean_text_utils.py`  
	- Qué hace: utilidades de limpieza (fix_hyphenation, strip_headers_footers, drop_tables_bullets, deduplicate_lines) que se invocan desde `score_docs.py` cuando se pasa `--clean`.
	- Output: ninguna salida directa; sus efectos se reflejan en resultados de `score_docs.py` cuando se usan.

- `stop_policy_minimal.txt` (archivo en raíz)
	- Qué hace: lista mínima de stopwords que `build_lexicon.py` carga automáticamente si existe y excluye del vocabulario.

Carpeta `Programas/` (corpus)
- Contiene tres subcarpetas: `izq/`, `der/`, y `target/` con los textos (.txt) usados como fuente. No se generan outputs directamente aquí, pero los contenidos alimentan `build_lexicon.py` y `score_docs.py`.

Carpeta `outputs/` (artefactos)
- Al ejecutar la canalización completa, aquí aparecen los archivos que generan los pasos anteriores. Resumen rápido:
	- `lexicon_scores.csv` (por `build_lexicon.py`)
	- `background_freq.csv` (por `build_lexicon.py`)
	- `lexicon_filter_stats.json` (por `build_lexicon.py`)
	- `params.json` (por `build_lexicon.py`)
	- `doc_scores_izq.csv`, `doc_scores_der.csv`, `doc_scores_raw.csv` (por `score_docs.py` llamadas desde `run_pipeline.py`)
	- `doc_scores_rescaled.csv` (por `rescale_scores.py`)
	- `contributors/` (CSV por target; por `audit_top_contributors.py`)
	- `REPORT.json`, `REPORT.md` (por `run_pipeline.py`)

Uso (ejemplo breve)
```powershell
python run_pipeline.py --corpus Programas --outdir outputs --alpha 0.1 --min_df 8 --max_df_prop 0.02 --clean
```

Esto ejecuta en orden los scripts descritos arriba y escribe los artefactos en `outputs/`.

Si quieres que reordene la descripción (por ejemplo agrupando solo scripts o solo outputs), dímelo y lo ajusto.

Listado completo de scripts y archivos en el repositorio (qué hacen y qué outputs generan)

- `build_lexicon.py`  (raíz)
	- Qué hace: Construye el léxico a partir de `Programas/izq` y `Programas/der` usando los métodos implementados (`wordscores` y `share_diff`). Aplica filtros y stoplist si existe.
	- Outputs: `outputs/lexicon_scores.csv`, `outputs/background_freq.csv`, `outputs/lexicon_filter_stats.json`, `outputs/params.json`.

- `score_docs.py`  (raíz)
	- Qué hace: Carga un léxico CSV (columna `score`) y puntúa documentos en una carpeta (referencias o targets). Opcionalmente aplica limpieza con `--clean`.
	- Outputs: `outputs/doc_scores_izq.csv`, `outputs/doc_scores_der.csv`, `outputs/doc_scores_raw.csv` (según cómo se invoque desde `run_pipeline.py`).

- `rescale_scores.py`  (raíz)
	- Qué hace: Re-ancla / re-escalado de puntuaciones usando referencias izq/der. Calcula S_L y S_R (usa preferentemente pL/pR del lexicon). Ajusta orientación y produce `ideo_rescaled`.
	- Outputs: `outputs/doc_scores_rescaled.csv`.

- `audit_top_contributors.py`  (raíz)
	- Qué hace: Para cada documento target calcula y guarda los top 50 contribuyentes positivos y negativos.
	- Outputs: `outputs/contributors/<doc>_top_pos.csv`, `outputs/contributors/<doc>_top_neg.csv`.

- `run_pipeline.py`  (raíz)
	- Qué hace: Orquesta la ejecución: invoca `build_lexicon.py`, `score_docs.py` (refs y target), `rescale_scores.py` y `audit_top_contributors.py`. Genera además `REPORT.json` y `REPORT.md` con resumen de la ejecución.
	- Outputs adicionales: `outputs/REPORT.json`, `outputs/REPORT.md`.

- `clean_text_utils.py`  (raíz)
	- Qué hace: Funciones auxiliares para limpieza de textos (quitar hyphenation, deduplicar líneas, eliminar tablas/bullets, recortar headers/footers). Usado por `score_docs.py` y `audit_top_contributors.py` cuando se pasa `--clean`.
	- Outputs: ninguno directo; su efecto se refleja en los outputs de `score_docs.py` y `audit_top_contributors.py`.

- `compute_corr.py`  (raíz) — diagnóstico opcional
	- Qué hace: Si existen `outputs/doc_scores_rescaled.csv` y `outputs/centroid_similarity.csv` calcula la correlación Pearson entre `ideo_rescaled` y `cos_diff` y guarda `outputs/corr_stats.json`.
	- Outputs (si se ejecuta): `outputs/corr_stats.json`.

- `compute_centroid_similarity.py` (no obligatorio/en optionals)  
	- Nota: si existe en el repo (diagnósticos), produce `outputs/centroid_similarity.csv` (este script es opt-in y puede requerir paquetes extra). Si no está presente no se genera.

Archivos de outputs y reportes (detalles)
- `outputs/lexicon_scores.csv`: léxico final; columnas típicas: `word,score,method,nL,nR,pL,pR,z`.
- `outputs/background_freq.csv`: cuenta total por palabra en referencias.
- `outputs/lexicon_filter_stats.json`: estadística de cuántos términos fueron removidos por cada filtro (min_length, stop_policy, min_doc_prop, etc.).
- `outputs/params.json`: parámetros usados en la ejecución y resumen (min_df, max_df_prop, N_L/N_R, D_L/D_R, token_pattern, removal_pct).
- `outputs/doc_scores_*.csv`: puntuaciones crudas por documento (campos: doc, ideo_score, matched_tokens, coverage, flag_low_coverage, total_tokens).
- `outputs/doc_scores_rescaled.csv`: puntuaciones reescaladas con campos adicionales `S_L`, `S_R`, `ideo_rescaled`, `zscore_within_target`.
- `outputs/contributors/*`: archivos `<doc>_top_pos.csv` y `<doc>_top_neg.csv` con las columnas `word,pwj,s_w,contrib,rank`.
- `outputs/REPORT.json` y `outputs/REPORT.md`: resumen de la ejecución; `REPORT.md` contiene top-5 palabras y una tabla de documentos.
- `outputs/centroid_similarity.csv` (diagnóstico, opcional): diferencias de centroides por doc, si se calcula.
- `outputs/corr_stats.json` (diagnóstico): correlación entre `ideo_rescaled` y `centroid_similarity` (si se ejecuta `compute_corr.py`).

Notas finales
- El README documenta únicamente scripts y archivos presentes en este repositorio y los outputs que efectivamente generan cuando se ejecuta la canalización. No incluye implementaciones externas ni supuestos no presentes en el árbol de código.

Si quieres, puedo:
- agregar un diagrama ASCII con la secuencia exacta de archivos y scripts (p. ej. `build_lexicon.py -> outputs/lexicon_scores.csv -> score_docs.py -> outputs/doc_scores_raw.csv -> rescale_scores.py -> outputs/doc_scores_rescaled.csv`).
- generar una pequeña sección de troubleshooting (errores comunes y cómo solucionarlos en Windows / OneDrive).
- añadir un ejemplo de las cabeceras CSV para cada output (si quieres que pegue las primeras líneas de los archivos actuales).

## Cómo ejecutar la canalización y ajustar resultados

A continuación se explica cómo correr el pipeline completo o sus pasos por separado, qué parámetros puedes ajustar y cómo afectan los resultados (ruido, cobertura, tamaño del léxico, re-anchado).

### Ejecuciones típicas (PowerShell)

Ejecutar la canalización completa (con limpieza previa):

```powershell
python run_pipeline.py --corpus Programas --outdir outputs --alpha 0.1 --min_df 8 --max_df_prop 0.02 --clean
```

Ejecutar solo el constructor de léxico (por si quieres experimentar con filtros / min_df sin volver a puntuar docs todavía):

```powershell
python build_lexicon.py --corpus Programas --outdir outputs --min_df 8 --max_df_prop 0.02 --method share_diff
```

Puntuar documentos usando un léxico ya generado (ejecuta `score_docs.py` sobre la carpeta `Programas/target`):

```powershell
python score_docs.py --lexicon outputs/lexicon_scores.csv --corpus Programas/target --outdir outputs --clean
```

Re-escalar / re-anclar las puntuaciones (usa el léxico y archivos de `score_docs.py`):

```powershell
python rescale_scores.py --lexicon outputs/lexicon_scores.csv --doc_scores outputs/doc_scores_raw.csv --outdir outputs
```

Auditar contribuyentes por documento (genera `outputs/contributors/<doc>_top_pos.csv` y `_top_neg.csv`):

```powershell
python audit_top_contributors.py --doc_scores outputs/doc_scores_raw.csv --lexicon outputs/lexicon_scores.csv --outdir outputs
```

Nota: `run_pipeline.py` orquesta los pasos anteriores y pasa por defecto varios de estos argumentos (por ejemplo `--min_df`, `--max_df_prop`, `--alpha`, `--clean`). Revisa `run_pipeline.py` si quieres ver la lista exacta de flags expuestos.

### Parámetros importantes y su efecto

- `--min_df` (entero): número mínimo de documentos en los que debe aparecer una palabra para incluirla en el léxico. Bajar `min_df` aumenta el tamaño del léxico pero también puede introducir términos ruidosos y tokens fragmentados; subirlo reduce ruido y tamaño del léxico.
- `--max_df_prop` (float, p. ej. 0.02): proporción máxima de documentos (sobre el total de documentos de referencia) en los que aparece una palabra para que se permita; valores bajos eliminan términos muy frecuentes (stopwords específicos del corpus).
- `--method` (string): método para construir puntajes; actualmente implementados: `wordscores` y `share_diff`. (La variante de `log-odds + prior` no está integrada en el builder en esta versión; el pipeline acepta cualquier `lexicon_scores.csv` con una columna `score` si prefieres generar el léxico externamente y luego usar `score_docs.py` / `rescale_scores.py`).
- `--alpha` (float): fuerza de regularización / prior usada por los métodos de construcción cuando aplican pseudocounts. Valores más altos suavizan las diferencias entre lados (reduce extremos); 0.1 es un valor conservador común.
- `--min_length` / heurísticas de filtrado (variables internas en `build_lexicon.py`): longitud mínima del token (hemos aplicado filtros post-tokenización: mínimo recomendado 4–5 caracteres para evitar fragmentos). Puedes cambiar este umbral si observas tokens truncados en el top del léxico.
- `--stop_policy` (ruta a archivo de stopwords): si especificas una lista de stopwords personalizada (archivo de texto con un token por línea), `build_lexicon.py` la cargará (si no, intenta leer `stop_policy_minimal.txt` si existe). Añadir manualmente términos problemáticos (p. ej. fragmentos) aquí es una forma rápida de limpiar resultados.
- `--clean` (flag para `score_docs.py` y `run_pipeline.py`): aplica las funciones de `clean_text_utils.py` (unión de guiones, eliminación de tablas/bullets, normalización unicode, eliminación de líneas duplicadas). Recomendado si los documentos tienen artefactos de OCR o formato.

### Cómo variar los resultados (reglas prácticas)

- Reducir ruido y tokens fragmentados:
	- Aumenta `--min_df` o sube el umbral de longitud mínima en `build_lexicon.py` (p. ej. >=5 o >=6 para corpus limpios).
	- Añade tokens truncados/manuales a `stop_policy_minimal.txt` y vuelve a generar el léxico.
	- Ejecuta con `--clean` para mejorar el texto antes de tokenizar.

- Aumentar cobertura (más tokens del léxico encontrados en targets):
	- Baja `--min_df` (incluir palabras menos frecuentes) y/o reduce `min_length` para capturar formas flexivas.
	- Mejora la limpieza de los documentos (menos pérdida por hyphenation, mejor normalización unicode). Revisa/edita `clean_text_utils.py`.
	- Fusiona variantes ortográficas en el léxico (por ejemplo, normalizar acentos) o generar el léxico sobre texto ya normalizado.

- Hacer el léxico más conservador (menos extremos):
	- Incrementa `--alpha` para suavizar diferencias (reduce puntuaciones extremas).
	- Aumenta `--min_df` y reduce `--max_df_prop` para eliminar términos poco representativos o demasiado frecuentes.

### Interpretación rápida de outputs relevantes

- `outputs/lexicon_scores.csv`: columna `score` — valor ideológico del término (mayor positivo → más asociado a la derecha, mayor negativo → más asociado a la izquierda) — depende del `method` usado.
- `outputs/lexicon_filter_stats.json`: resumen de cuántos términos fueron removidos por cada filtro (útil para depurar por qué el léxico quedó pequeño o grande).
- `outputs/doc_scores_raw.csv`: `matched_tokens` y `coverage` (coverage = matched_tokens / total_tokens) muestran cuánto del documento fue evaluado con el léxico; cobertura baja sugiere que el léxico no cubre bien el target o que hay problemas de tokenización/limpieza.
- `outputs/doc_scores_rescaled.csv`: contiene `S_L`, `S_R` y `ideo_rescaled` — la puntuación re-anclada lista para comparar documentos.

### Recomendaciones prácticas y pasos para depuración rápida

1. Si el top del léxico contiene fragmentos (p. ej. `desarrol`, `polí`, `reci`):
	 - Añade esos tokens a `stop_policy_minimal.txt` y vuelve a correr `build_lexicon.py`.
	 - Considera aumentar el `min_length` dentro de `build_lexicon.py` a 5 o 6.
	 - Revisa la salida `outputs/lexicon_filter_stats.json` para ver qué filtros están eliminando más términos.

2. Si la cobertura de targets es baja (<0.3):
	 - Baja `--min_df` (p. ej. 8→5) y vuelve a generar el léxico.
	 - Asegúrate de que `--clean` produce buenos tokens (inspecciona una muestra de tokens).

3. Si quieres usar `log-odds + prior` explícitamente:
	 - Nota: el builder en esta versión no implementa `log-odds + prior` internamente. Puedes generar un léxico externo con tu método preferido (con columnas `word,score`) y luego usar `score_docs.py` y `rescale_scores.py` sin modificaciones.

Si quieres, implemento `log-odds + prior` directamente en `build_lexicon.py` y te doy ejemplos reproducibles y tests rápidos (toma ~30–60min según el detalle). Dime si lo haces y lo agrego.

## Cabeceras de los CSV en `outputs/`

Abajo pego las primeras líneas (cabeceras) de los CSV más relevantes que están actualmente en `outputs/`, junto a una breve descripción de cada uno.

- `outputs/lexicon_scores.csv` (léxico generado)

```csv
word,score,method,nL,nR,pL,pR,z
```

Descripción: contiene la lista de términos con su puntuación ideológica (`score`) y estadísticas por lado (`nL/nR`: recuentos; `pL/pR`: proporciones; `z`: z-score si aplica). El `method` indica `wordscores` o `share_diff`.

- `outputs/background_freq.csv` (frecuencias de fondo)

```csv
word,bg_count
```

Descripción: cuenta total de ocurrencias por palabra en el corpus de referencia (útil para priors y análisis de cobertura).

- `outputs/doc_scores_izq.csv` / `outputs/doc_scores_der.csv` / `outputs/doc_scores_raw.csv` (puntuaciones por documento)

```csv
doc,ideo_score,matched_tokens,coverage,flag_low_coverage,total_tokens
```

Descripción: `ideo_score` es la puntuación cruda (media ponderada por frecuencia de la columna `score` del léxico); `matched_tokens` es número de tokens del doc que aparecen en el léxico; `coverage` = matched_tokens / total_tokens; `flag_low_coverage` indica documentos con cobertura baja.

- `outputs/doc_scores_rescaled.csv` (puntuaciones re-ancladas)

```csv
doc,ideo_score,matched_tokens,coverage,flag_low_coverage,total_tokens,S_L,S_R,ideo_rescaled,zscore_within_target
```

Descripción: incluye `S_L` y `S_R` (valores de anclaje para lado izquierdo/derecho calculados desde el léxico) y la columna `ideo_rescaled` con la puntuación reescalada.

- `outputs/contributors/<doc>_top_pos.csv` y `<doc>_top_neg.csv` (contribuyentes por documento)

```csv
word,pwj,s_w,contrib,rank
```

Descripción: `pwj` es la proporción de presencia del término en el documento ponderada, `s_w` es el score del término, `contrib` es la contribución al score del documento, `rank` es la posición en el top.

Si quieres que incluya las primeras 3–5 líneas reales (valores) de cada archivo además de las cabeceras, lo puedo hacer también; dime si quieres los valores actuales pegados en el README.

Archivos y scripts presentes en la raíz del repositorio
- `build_lexicon.py`
- `score_docs.py`
- `rescale_scores.py`
- `run_pipeline.py`
- `audit_top_contributors.py`
- `clean_text_utils.py`
- `compute_corr.py`
- `compute_centroid_similarity.py` (puede no estar presente en todas las versiones)
- `rescale_scores.py`
- `requirements.txt`
- `stop_policy_minimal.txt` (si existe)

Contenido actual de `Programas/` (archivos de texto usados como corpus)
- Programas/der/
	- Briones_2021.txt
	- Desbordes_2021.txt
	- Kast_2021.txt
	- Kast_felipe_2017.txt
	- Lavin_2021.txt
	- Matthei_2013.txt
	- Pinera_2017.txt
	- Programa_Gobierno_Allamand.txt
	- Programa_Gobierno_Golborne.txt
	- Programa_Gobierno_Kaiser.txt
	- Sichel_2021.txt

- Programas/izq/
	- Boric_2021.txt
	- Goic_2017.txt
	- Jadue_2017.txt
	- MEO_2021.txt
	- Programa_Gobierno_Bachelet.txt
	- Programa_Gobierno_Guillier.txt
	- Programa_Gobierno_Mayol.txt
	- Programa_Gobierno_Narvaez.txt
	- Programa_Gobierno_Velasco.txt
	- Provoste_2021.txt
	- Sanchez_2017.txt

- Programas/target/
	- Jara_2025.txt
	- Programa_Gobierno_Artes.txt
	- Programa_Gobierno_Kaiser.txt
	- Programa_Gobierno_Matthei.txt

Contenido actual de la carpeta `outputs/` (artefactos generados por la canalización)
- background_freq.csv
- contributors/  (archivos CSV por documento target, p. ej. `Jara_2025.txt_top_pos.csv`)
- doc_scores_der.csv
- doc_scores_izq.csv
- doc_scores_raw.csv
- doc_scores_rescaled.csv
- lexicon_filter_stats.json
- lexicon_scores.csv
- params.json
- REPORT.json
- REPORT.md
- temp_target_all/  (copia temporal de los targets usada por `run_pipeline.py`)

Notas finales y siguiente paso
- He añadido listados explícitos de los programas `.py` en la raíz, los textos en `Programas/` y los archivos presentes actualmente en `outputs/`.
- Si quieres, puedo también añadir las primeras líneas (cabeceras) de cada CSV en `outputs/` o un pequeño diagrama de flujo de la canalización.