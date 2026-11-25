# Script de ingesta reproducible

- **Fecha de aprobación:** 2026-11-25
- **Commit:** `53150d8` — Script de ingesta reproducible (backend/scripts/ingest.py)

## Contexto

La auditoría del 25-11 detectó que el índice (Chroma + SQLite) no se
puede reconstruir desde el repositorio: `ingest_workspace` y
`sync_workspace` solo se llamaban desde los tests, y el índice usado en
la evaluación inicial se construyó con un comando puntual que no quedó
registrado. Eso choca con RNF8 (reproducibilidad) y con SDD 8.6 ("el
índice se regenera con el script de ingesta"). Además:

- La ingesta solo marcaba `ERROR` ante `ValueError`/`LoaderError`: un
  fallo de Chroma o del embedder dejaba el documento en `PROCESSING`
  para siempre (estado engañoso; criterio de aceptación 7).
- El chunker se construía con sus valores por defecto, no con
  `tamano_fragmento`/`solape` del `config.yaml`.
- La deduplicación por hash impide reindexar al cambiar los parámetros
  de chunking (necesario para el experimento de tamaño de fragmento).
- `DATA_DIR` se resolvía de forma distinta en la API (relativo al
  directorio de arranque) y en `run_eval.py` (`backend/data` fijo).

## Diseño

1. **`backend/scripts/ingest.py`**

   ```bash
   python backend/scripts/ingest.py --workspace gimnasio-demo [--workspace academia-demo]
   python backend/scripts/ingest.py --all [--force]
   ```

   - Valida cada workspace con la misma función que la API (un id
     inexistente o con path traversal se rechaza antes de indexar nada).
   - Registra el workspace en SQLite (`sync_workspace`).
   - Chunker con `tamano_fragmento` y `solape` del `config.yaml`.
   - `ingest_workspace` sobre `workspaces/<id>/docs/`, una línea por
     fichero (indexado / sin cambios / error).
   - Código de salida distinto de 0 si algún fichero falla.
   - `--force` reindexa aunque el hash no haya cambiado.
   - Lógica en `run_ingestion(...)`, testeable sin red; `main()` solo
     construye `Settings` y el embedder real.

2. **`rag/ingestion.py`**: cualquier excepción durante el proceso deja
   el documento en `ERROR` con el detalle y se relanza; nuevo parámetro
   `force: bool = False` en `ingest_document` e `ingest_workspace`.
   `ingest_workspace` sigue absorbiendo solo `ValueError`/`LoaderError`
   (fallos por fichero); un fallo de infraestructura aborta la ejecución
   tras dejar el documento en `ERROR`.

3. **`core/config.py`**:
   - `workspace_config_path(id)`: validación del id extraída de
     `load_workspace_config` (que pasa a usarla) para reutilizarla.
   - `workspace_docs_dir(id)` y `list_workspace_ids()`.
   - `resolve_data_dir(path)`: un `DATA_DIR` relativo se resuelve
     siempre contra `backend/` (la convención que ya usaban la API y la
     evaluación, así que el índice no cambia de sitio). Lo usan
     `api/deps.py`, `eval/run_eval.py` y el script.

4. **Tests** (`tests/scripts/test_ingest.py`, `tests/rag/test_ingestion.py`,
   `tests/core/test_config.py`): indexado completo; segunda ejecución
   sin cambios; `--force`; workspace inválido; fallo inesperado del
   embedder → `ERROR`; chunking leído del YAML; `resolve_data_dir`.

5. `CLAUDE.md` (comandos) y `docs/despliegue-local.md` (paso 5).

## Fuera de alcance

- Eliminar del índice los documentos borrados de `docs/`.
- Endpoints de subida y borrado (bloque de administración).
- Que el proveedor use el modelo del `config.yaml` (bloque de evaluación,
  junto con la clave de la caché).

## Verificación

Suite pytest completa; reindexar los dos workspaces de verdad con
`--all --force` y comprobar estados y número de fragmentos; revisión con
`revisor-aislamiento` (se toca `rag/` y `api/`).

## Resultado

- Suite: 116 tests en verde (95 previos + 21 nuevos).
- `ingest.py --all` desde la raíz contra el índice real: todo "sin
  cambios", lo que confirma que apunta a `backend/data`. Desde cero en un
  directorio temporal: 13 fragmentos en `gimnasio-demo` y 12 en
  `academia-demo`, idénticos fichero a fichero al índice existente.
  `--workspace no-existe` termina con código 1 sin cargar el embedder.

## Revisión (`revisor-aislamiento`)

Sin fugas entre workspaces ni secretos expuestos. Corregido:

- **Media:** `workspace_config_path` aceptaba ids no canónicos que
  resuelven a la misma carpeta (`GIMNASIO-DEMO`, `gimnasio-demo.`,
  `academia-demo/../gimnasio-demo`) y el script los habría usado tal cual
  para crear colecciones y filas duplicadas. Ahora se exige
  `^[a-z0-9][a-z0-9-]*$`.
- **Baja:** `detalle_error` de un fallo inesperado guardaba el mensaje de
  la excepción (posibles rutas del servidor), expuesto por
  `GET /documents`. Ahora solo guarda el tipo de excepción.

Pendiente (no corregido aquí):

- Excepciones de librería que heredan de `ValueError` se tratan como
  fallo de fichero, no de infraestructura.
- Si `upsert` falla tras borrar fragmentos obsoletos, quedan fragmentos
  antiguos del mismo workspace (sin fuga entre negocios).
- El revisor vio fallar dos veces `test_workspaces_stay_isolated` en la
  suite completa (`InternalError: Nothing found on disk` de Chroma); no
  se reprodujo en 6 ejecuciones posteriores. Vigilar.

### Archivos críticos
- `backend/scripts/ingest.py`
- `backend/app/rag/ingestion.py`
- `backend/app/core/config.py`
- `backend/app/api/deps.py`
- `eval/run_eval.py`
- `backend/tests/scripts/test_ingest.py`
