# Despliegue en local (Windows)

Pasos para levantar el asistente desde una copia limpia del repositorio.
Probado el 25-11-2026 en Windows 11 con Python 3.12.10 y Node 24.

Todos los comandos son de PowerShell y se ejecutan desde la raíz del
repositorio (`rag-negocios/`) salvo que se indique otra carpeta. En
Linux/macOS los equivalentes están en la sección "Comandos" de
`CLAUDE.md` (`source .venv/bin/activate`, etc.).

## 1. Requisitos

- Python 3.11 o superior. Si no está instalado:

  ```powershell
  winget install --id Python.Python.3.12 -e --scope user
  ```

  Queda en `%LOCALAPPDATA%\Programs\Python\Python312\python.exe`.
- Node 20 o superior con npm (para el frontend).
- Unos 3 GB libres: ~1 GB de dependencias de Python (torch CPU) y ~1,1 GB
  del modelo de embeddings, que se descarga en
  `%USERPROFILE%\.cache\huggingface` la primera vez que se usa.
- Una clave de Gemini creada en aistudio.google.com (tier gratuito).

## 2. Entorno de Python y dependencias

Crea el entorno con el Python instalado. Si lo instalaste con `winget`
como en el paso 1:

```powershell
& "$env:LOCALAPPDATA\Programs\Python\Python312\python.exe" -m venv .venv
```

Si lo tienes instalado de otra forma, usa el lanzador `py` con tu versión
(3.11 o superior; por ejemplo, `py -3.11` si tienes la 3.11):

```powershell
py -3.12 -m venv .venv
```

Después, instala las dependencias:

```powershell
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r backend\requirements.lock --extra-index-url https://download.pytorch.org/whl/cpu
```

`--extra-index-url` es necesario porque el lock fija `torch==2.15.0+cpu`,
que solo está en el índice de PyTorch.

## 3. Fichero `.env`

Copia la plantilla y rellena a mano `GEMINI_API_KEY` y `ADMIN_API_KEY`;
el resto ya viene con su valor (`.env` nunca se sube al repositorio: está
en `.gitignore`):

```powershell
Copy-Item .env.example .env
```

```text
GEMINI_API_KEY=<tu clave>
GEMINI_MODEL=gemini-3.5-flash-lite
GEMINI_JUDGE_MODEL=gemma-4-31b-it
EMBEDDINGS_MODEL=intfloat/multilingual-e5-base
DATA_DIR=./data
ADMIN_API_KEY=<una clave larga y aleatoria inventada por ti>
```

`ADMIN_API_KEY` es la clave de administración de la plataforma (crear
negocios desde la interfaz). Si se deja vacía, la administración queda
deshabilitada. Para generar una, por ejemplo:

```powershell
.\.venv\Scripts\python.exe -c "import secrets; print(secrets.token_urlsafe(32))"
```

Si `DATA_DIR` es relativo, se resuelve siempre contra `backend/`,
desde donde se lance el comando: con `./data`, el índice vive en
`backend/data/`, y lo comparten la API, `eval/run_eval.py` y
`backend/scripts/ingest.py`.

## 4. Tests del backend

```powershell
cd backend
..\.venv\Scripts\python.exe -m pytest -q
cd ..
```

Resultado esperado: todos en verde (209 el 29-11-2026). El test
`test_real_model_embedding_dimension_is_768` descarga el modelo de
embeddings si no está en caché.

## 5. Indexar los documentos

```powershell
.\.venv\Scripts\python.exe backend\scripts\ingest.py --all
```

Se puede lanzar desde cualquier carpeta. Otras opciones:
`--workspace gimnasio-demo` (repetible) para indexar solo algunos, y
`--force` para reindexar aunque los ficheros no hayan cambiado (necesario
si se cambian `tamano_fragmento` o `solape` en el `config.yaml`).

Cada fichero debe aparecer con su número de fragmentos (en total, 13 en
`gimnasio-demo`, 12 en `academia-demo` y 17 en `fisioterapia-demo`). Si se repite sin
cambios, sale "sin cambios (omitido)". Termina con código 1 si algún
fichero falla. Para reindexar desde cero, borra `backend\data\`.

No reindexes con `--force` mientras el backend está arrancado: Chroma no
admite escrituras desde dos procesos a la vez. Detén el backend, indexa y
vuelve a arrancarlo.

## 5b. Claves de acceso de los negocios (usuario de prueba)

Cada negocio se usa con su propia clave: sin ella, la API responde 401 a
su chat y a sus documentos, y la clave de un negocio no sirve para otro.
Para los negocios existentes:

```powershell
.\.venv\Scripts\python.exe backend\scripts\claves.py --all
```

Muestra una clave por negocio **una sola vez** (en la base de datos solo
se guarda su hash): cópialas en un lugar seguro. Volver a ejecutarlo
genera claves nuevas e invalida las anteriores. Los negocios creados
desde la vista de administración reciben su clave al crearse.

## 6. Arrancar el backend

```powershell
cd backend
..\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8000
```

Comprobación: http://localhost:8000/health y
http://localhost:8000/docs (OpenAPI).

## 7. Arrancar el frontend

En otra terminal:

```powershell
cd frontend
npm ci
npm run dev
```

Abre http://localhost:5173: elige el negocio e introduce su clave (paso
5b). Dentro solo existe ese negocio; "Salir" vuelve a la pantalla de
acceso. "Administración de la plataforma" pide la `ADMIN_API_KEY`. El frontend llama a `http://localhost:8000`
(fijo en `src/services/api.ts`) y el backend solo acepta CORS desde
`http://localhost:5173`, así que hay que usar exactamente esos puertos.

## 8. Evaluación (opcional; hace llamadas reales a Gemini)

```powershell
.\.venv\Scripts\python.exe eval\run_eval.py --set dev
.\.venv\Scripts\python.exe eval\run_eval.py --cruzadas
```

Necesita el índice del paso 5. Las respuestas se cachean en
`eval/results/cache/`; las llamadas se espacian 4,5 s para respetar las
15 peticiones/minuto del tier gratuito.

## Problemas conocidos

- **La lista de negocios sale vacía en la pantalla de acceso:** el
  frontend se abrió antes de que el backend estuviera listo. Arranca
  primero el backend (paso 6), espera a "Application startup complete" y
  recarga la página.
- **La primera pregunta tarda varios segundos:** el backend carga el
  modelo de embeddings en la primera consulta (y lo descarga si no está
  en caché). Las siguientes son rápidas.
- **El chat responde "No se pudo procesar la respuesta del asistente." a
  cualquier pregunta:** revisa `GEMINI_API_KEY` en `.env`. Gemini
  devuelve una clave no válida como petición incorrecta (400), y el
  adaptador la trata como error de formato. Tras corregir la clave,
  reinicia el backend.
- Aviso de `huggingface_hub` pidiendo un `HF_TOKEN`: inofensivo; el
  modelo de embeddings es público y se descarga sin token.

- Aviso de `huggingface_hub` sobre symlinks en Windows: inofensivo (la
  caché ocupa algo más). Se silencia con `HF_HUB_DISABLE_SYMLINKS_WARNING=1`.
- `python` en la terminal abre la Microsoft Store si no se ha añadido
  Python al PATH: usa siempre `.\.venv\Scripts\python.exe`.
