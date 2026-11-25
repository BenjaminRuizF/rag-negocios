# Asistente RAG de documentos de negocio

Asistente que responde preguntas sobre los documentos de un negocio con
**respuestas citadas y verificables**: cada afirmación enlaza con los
fragmentos de los que sale, el sistema se abstiene cuando los documentos
no contienen la respuesta y cada negocio queda aislado de los demás.

Trabajo Fin de Máster. La especificación completa está en
[`docs/SDD.md`](docs/SDD.md) (v2.2).

**Pregunta de investigación:** ¿puede un único núcleo RAG configurable
servir a distintos negocios mediante una arquitectura modular,
proporcionando respuestas fiables, citadas y verificables,
independientemente del proveedor de modelos de lenguaje?

## Estado

| Bloque | Estado |
|---|---|
| Núcleo RAG: lectores PDF/DOCX/TXT/Markdown, chunking, embeddings locales, Chroma | Hecho |
| Backend: API FastAPI, chat con SSE, validación de citas, abstención, aislamiento | Hecho |
| Frontend: chat con citas, fragmentos y proveedor/modelo/latencia | Hecho |
| Evaluación reproducible (`eval/run_eval.py`) con modelo juez | Hecho; juicio de `dev` en curso (cuota diaria del juez) |
| Tercer negocio y prueba de apertura | Hecho ([`docs/apertura.md`](docs/apertura.md)) |
| Medición final sobre el conjunto `test` | Pendiente |
| Administración por API (`POST /workspaces`, subida y borrado de documentos) | Pendiente; la ingesta se hace con un script |
| Segundo proveedor LLM | Pospuesto (SDD v2.2) |

## Cómo funciona

```text
Pregunta ──► embedding local (e5, "query:") ──► Chroma: colección del workspace (top K)
                                                         │
                         fragmentos con id ◄─────────────┘
                                │
     prompt de sistema fijo + mensaje de usuario (pregunta y fragmentos como datos)
                                │
                     Gemini (salida JSON estructurada)
                                │
   validación: JSON válido · citas entre los fragmentos recuperados · abstención
                                │
           SSE al cliente: token · sources · metrics · result · done
```

- **Embeddings locales** (`intfloat/multilingual-e5-base`, prefijos
  `passage:` al indexar y `query:` al consultar). La generación usa
  exclusivamente una API externa (Gemini, tier gratuito); no hay LLM local.
- **Aislamiento estructural:** cada workspace tiene su propia colección de
  Chroma y el workspace se valida en el backend.
- **Citas validadas:** el modelo devuelve
  `{"sin_informacion": false, "respuesta": "...", "afirmaciones": [{"texto": "...", "fuentes": ["chunk-001"]}]}`
  y el backend descarta cualquier referencia que no esté entre los
  fragmentos recuperados en esa consulta.
- **Abstención en dos capas:** umbral de distancia opcional (hoy en `null`,
  ver [calibración](docs/planes/2026-11-25-abstencion.md)) y declaración
  del propio modelo (`sin_informacion: true`). En ese caso el cliente
  recibe siempre el mensaje configurado del negocio, nunca texto del
  modelo.
- **Los documentos son datos, no instrucciones:** nunca entran en el
  prompt de sistema.
- **Núcleo independiente del proveedor:** `core/` y `rag/` no importan
  ningún SDK; solo el adaptador de `providers/` conoce Gemini.

## Puesta en marcha

Requisitos: Python 3.11+, Node 20+ y una clave de Gemini
(aistudio.google.com). En **Windows**, la guía completa paso a paso está
en [`docs/despliegue-local.md`](docs/despliegue-local.md). En Linux/macOS:

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r backend/requirements.lock --extra-index-url https://download.pytorch.org/whl/cpu
cp .env.example .env        # y rellena GEMINI_API_KEY, GEMINI_MODEL, GEMINI_JUDGE_MODEL
```

```bash
cd backend && pytest                          # tests (sin red)
python backend/scripts/ingest.py --all        # indexar todos los negocios
cd backend && uvicorn app.main:app --reload   # API en http://localhost:8000
cd frontend && npm ci && npm run dev          # interfaz en http://localhost:5173
```

El frontend llama a `http://localhost:8000` y el backend solo admite
CORS desde `http://localhost:5173`: hay que usar esos puertos.

Los secretos van solo en `.env` (excluido del repositorio). El índice
(Chroma y SQLite) se genera en `backend/data/`, también excluido, y se
reconstruye con `ingest.py`.

## API

| Método y ruta | Función |
|---|---|
| `GET /health` | Estado del servicio |
| `GET /workspaces` | Negocios disponibles (id y nombre) |
| `GET /workspaces/{id}/config` | Configuración activa del negocio |
| `GET /workspaces/{id}/documents` | Documentos y estado de ingesta |
| `POST /workspaces/{id}/chat` | Pregunta con respuesta en streaming (SSE) |

Documentación interactiva en http://localhost:8000/docs. Eventos SSE y
errores: SDD 10.

## Negocios de ejemplo

Tres negocios ficticios con documentos sintéticos generados a partir de
una ficha maestra (`workspaces/<id>/ficha_maestra.md`, no se indexa), en
PDF, DOCX, Markdown y TXT, con trampas de evaluación incluidas a
propósito: conceptos mencionados sin su valor, datos repartidos entre
documentos, datos negativos y una instrucción maliciosa oculta.

| Workspace | Negocio | Documentos |
|---|---|---|
| `gimnasio-demo` | FitZone Centro Deportivo (Madrid) | 9 |
| `academia-demo` | LinguaViva Academia de Idiomas (Sevilla) | 9 |
| `fisioterapia-demo` | FisioVida Clínica de Fisioterapia (Valencia), negocio de la prueba de apertura | 6 |

Comparten conceptos (alta, cuotas, horarios, bajas) con valores
distintos para que la prueba de aislamiento sea significativa.

### Añadir un negocio

1. Crear `workspaces/<id>/config.yaml` (copiando uno existente) y poner
   los documentos en `workspaces/<id>/docs/`.
2. `python backend/scripts/ingest.py --workspace <id>`.

No requiere cambios en `backend/app/` ni en el frontend. La prueba de
apertura midió ~9 minutos y 0 líneas del núcleo; sus incidencias y cómo
se resolvieron están en [`docs/apertura.md`](docs/apertura.md).

## Evaluación

```bash
python eval/run_eval.py --set dev                                   # métricas sin juez
python eval/run_eval.py --set dev --juez --juez-max-llamadas 18     # con el modelo juez
python eval/run_eval.py --cruzadas                                  # aislamiento entre negocios
```

- **Dataset** (`eval/questions/`): 30 preguntas por negocio del MVP y 15
  del tercero (simples, combinadas y sin respuesta), separadas en `dev`
  (ajuste) y `test` (medición final, sin ajustar sobre ella), y 13
  preguntas cruzadas lanzadas contra varios negocios.
- **Métricas:** Recall@K, Precision@K, MRR, precisión de citas, rechazo
  correcto y falso rechazo, fugas entre negocios y latencia; con
  `--juez`, exactitud, fidelidad (afirmaciones respaldadas por sus
  fuentes), relevancia y datos inventados.
- **Reproducible y respetuosa con las cuotas:** caché por hash de la
  petición real (prompt, fragmentos, modelo y opciones), ejecución por
  lotes reanudable y llamadas espaciadas según los límites del tier
  gratuito ([`docs/proveedores.md`](docs/proveedores.md)).
- **Resultados** en `eval/results/`. El análisis de cada experimento está
  en su plan de [`docs/planes/`](docs/planes/).

### Resultados provisionales (conjunto `dev`, 25-11-2026)

| | Gimnasio y academia (40) | Fisioterapia (10) |
|---|---|---|
| Recall@5 simples / combinadas | 1,0 / 0,9 | 1,0 / 1,0 |
| Falso rechazo | 0/28 | 1/7 |
| Rechazo correcto (estado `sin_informacion`) | 9/12 | 1/3 |
| Fugas en preguntas cruzadas | 0/13 preguntas | |

Son resultados de desarrollo, no la medición final. La exactitud se ha
revisado hasta ahora a mano por el asistente de código; el juicio con el
modelo juez y la revisión humana están en curso.

## Limitaciones conocidas

- Documentos sintéticos, más limpios que los reales.
- El modelo juez es de la misma familia que el generador (sesgo de
  autoevaluación declarado); su tier gratuito admite solo 20 peticiones
  al día.
- El streaming al cliente se simula troceando la respuesta ya validada;
  no se mide el tiempo hasta el primer token.
- Sin autenticación: cualquier cliente puede listar los negocios (nunca
  sus documentos).
- La ingesta se hace con un script; no hay subida ni borrado de
  documentos por API.

## Estructura

```text
backend/app/        núcleo y API: api/, core/, loaders/, chunkers/, embeddings/,
                    stores/, providers/, rag/, services/, schemas/
backend/scripts/    ingest.py y generador de documentos sintéticos
backend/tests/      tests pytest (sin red: los proveedores se simulan)
frontend/           React + TypeScript + Vite
workspaces/<id>/    config.yaml, docs/ y ficha maestra de cada negocio
eval/               questions/, run_eval.py, judge.py, results/
docs/               SDD, proveedores, despliegue, apertura y planes de cada bloque
```
