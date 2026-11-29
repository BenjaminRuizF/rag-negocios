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

## Entrega

| Recurso | Enlace |
|---|---|
| Presentación | [Google Slides](https://docs.google.com/presentation/d/14dRtx8bWR9LWhd28drBTwPt5Lql36gvM/edit?usp=sharing) · copia en el repositorio: [`docs/presentacion-tfm.pptx`](docs/presentacion-tfm.pptx) |
| Vídeo de la demo | [Google Drive](https://drive.google.com/file/d/1YguzhXTp2R7anwix6XGM-Jr1DK1PK_o2/view) |
| Despliegue | No hay despliegue público: se ejecuta en local ([puesta en marcha](#puesta-en-marcha) y guía de Windows en [`docs/despliegue-local.md`](docs/despliegue-local.md)) |
| Usuario y contraseña de prueba | Acceso con la clave de cada negocio, generada en local ([cómo obtenerla](#usuario-y-contraseña-de-prueba)) |

## Estado

| Bloque | Estado |
|---|---|
| Núcleo RAG: lectores PDF/DOCX/TXT/Markdown, chunking, embeddings locales, Chroma | Hecho |
| Backend: API FastAPI, chat con SSE, validación de citas, abstención, aislamiento | Hecho |
| Frontend: chat con citas, fragmentos y proveedor/modelo/latencia; panel para crear negocios y subir/borrar documentos | Hecho |
| Administración por API: crear negocios, subir y borrar documentos | Hecho (editar la configuración de un negocio por API queda fuera) |
| Evaluación reproducible (`eval/run_eval.py`) con modelo juez | Hecho |
| Tercer negocio y prueba de apertura | Hecho ([`docs/apertura.md`](docs/apertura.md)) |
| Medición final sobre el conjunto `test` | Hecho ([resultados](#resultados)) |
| Revisión humana de una muestra frente al juez | Hecho: acuerdo 13/13 en exactitud y 16/16 en dato inventado ([plan](docs/planes/2026-11-25-modelo-juez.md#resultado-de-la-revisión-humana-29-11)) |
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
cp .env.example .env        # y rellena GEMINI_API_KEY y ADMIN_API_KEY
```

En `.env` solo hay que rellenar dos valores; el resto ya viene puesto:

- **`GEMINI_API_KEY`:** clave propia de Gemini, gratuita. Se obtiene en
  [aistudio.google.com](https://aistudio.google.com) entrando con una
  cuenta de Google → *Get API key* → *Create API key*.
- **`ADMIN_API_KEY`:** clave de administración de la plataforma. **No te
  la da nadie: te la inventas tú** (una cadena larga y aleatoria) y es la
  que luego pide la vista de administración. Para generar una:
  `python -c "import secrets; print(secrets.token_urlsafe(32))"`. Si se
  deja vacía, la administración queda deshabilitada.

Todos los comandos se lanzan desde la raíz del repositorio:

```bash
(cd backend && pytest)                        # tests (sin red)
python backend/scripts/ingest.py --all        # indexar todos los negocios
python backend/scripts/claves.py --all        # claves de acceso de cada negocio (se muestran una vez)
(cd backend && uvicorn app.main:app --reload) # API en http://localhost:8000
```

Y en otra terminal, también desde la raíz:

```bash
(cd frontend && npm ci && npm run dev)        # interfaz en http://localhost:5173
```

El frontend llama a `http://localhost:8000` y el backend solo admite
CORS desde `http://localhost:5173`: hay que usar esos puertos.

**Despliegue:** no hay despliegue público. El proyecto se ejecuta en
local siguiendo estos pasos (o la guía de Windows), porque necesita una
clave de Gemini propia y el modelo de embeddings se ejecuta en la propia
máquina.

### Usuario y contraseña de prueba

No hay usuarios con contraseña: se entra eligiendo un negocio y
escribiendo su **clave de acceso**. Por seguridad no se publican claves
en el repositorio; se generan en local:

1. `python backend/scripts/claves.py --all` muestra una clave por
   negocio (`gimnasio-demo`, `academia-demo`, `fisioterapia-demo`).
   Solo se muestran una vez; si se pierden, se vuelve a ejecutar y las
   anteriores dejan de valer.
2. En http://localhost:5173 se elige el negocio y se pega su clave.
3. La vista "Administración de la plataforma" pide la `ADMIN_API_KEY`
   que hayas puesto en `.env`.

Los secretos van solo en `.env` (excluido del repositorio). El índice
(Chroma y SQLite) se genera en `backend/data/`, también excluido, y se
reconstruye con `ingest.py`.

## API

| Método y ruta | Función | Acceso |
|---|---|---|
| `GET /health` | Estado del servicio | Público |
| `GET /workspaces` | Negocios disponibles (id y nombre) | Público |
| `POST /workspaces` | Crear un negocio (`config.yaml` por defecto y `docs/` vacío); devuelve su clave una vez | Administrador |
| `GET /workspaces/{id}/config` | Configuración activa del negocio | Clave del negocio |
| `GET /workspaces/{id}/documents` | Documentos y estado de ingesta | Clave del negocio |
| `POST /workspaces/{id}/documents` | Subir e indexar un documento (PDF, DOCX, TXT, Markdown) | Clave del negocio |
| `DELETE /workspaces/{id}/documents/{doc_id}` | Borrar un documento y sus fragmentos | Clave del negocio |
| `POST /workspaces/{id}/chat` | Pregunta con respuesta en streaming (SSE) | Clave del negocio |

**Acceso (SDD 13):** cada negocio tiene su clave
(`Authorization: Bearer <clave>`), validada en el backend contra el
negocio de la URL: la clave de un negocio no da acceso a otro. En la base
de datos solo se guarda su hash. Las claves de los negocios existentes se
generan con `python backend/scripts/claves.py --all`; crear negocios
exige la clave de administración (`ADMIN_API_KEY` en `.env`). La
interfaz pide el negocio y su clave al entrar y, dentro, solo muestra ese
negocio.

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

- **Desde la interfaz:** la vista de administración crea el negocio y
  muestra su clave una vez; entrando con esa clave se suben sus
  documentos, que se indexan al subirlos.
- **Desde ficheros:** crear `workspaces/<id>/config.yaml` (copiando uno
  existente), poner los documentos en `workspaces/<id>/docs/` y ejecutar
  `python backend/scripts/ingest.py --workspace <id>`.

No requiere cambios en `backend/app/` ni en el frontend. La prueba de
apertura midió ~9 minutos y 0 líneas del núcleo; sus incidencias y cómo
se resolvieron están en [`docs/apertura.md`](docs/apertura.md).

## Evaluación

```bash
python eval/run_eval.py --set dev            # métricas sin juez
python eval/run_eval.py --set test --juez     # con el modelo juez (--juez-max-llamadas N para limitar la tanda)
python eval/run_eval.py --cruzadas            # aislamiento entre negocios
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
- **Trazabilidad:** cada fichero de resultados guarda los modelos usados,
  el commit evaluado, si el árbol de trabajo estaba limpio y la
  configuración completa de cada negocio.
- **Resultados** en `eval/results/`. El análisis de cada experimento está
  en su plan de [`docs/planes/`](docs/planes/).

### Resultados

Medición final sobre `test` (commit evaluado `631496b`; generador
`gemini-3.5-flash-lite`, juez `gemma-4-31b-it`), comparada con `dev`.
Análisis completo y fallos clasificados en
[`docs/planes/2026-11-26-medicion-final-test.md`](docs/planes/2026-11-26-medicion-final-test.md).

| Métrica | `dev` (50 preguntas) | `test` (25 preguntas) |
|---|---|---|
| Exactitud (juez), simples | 95 % | **100 %** (8/8) |
| Exactitud (juez), combinadas | 75 % | **38 %** (3/8; 4 parciales, 1 incorrecta) |
| Exactitud (juez), todas las respondibles | 88 % | **69 %** (11/16) |
| Fidelidad: afirmaciones respaldadas por sus fuentes | 98 % | 97 % |
| Dato inventado en preguntas sin respuesta | 0 % | **0 %** (0/8) |
| Dato inventado en preguntas respondibles | 0 % | 6 % (1/16) |
| Falso rechazo | 1/35 | **0/17** |
| Rechazo correcto (estado `sin_informacion`) | 60 % | 75 % |
| Recall@5 simples / combinadas | 1,0 / 0,92 | 0,88 / 0,89 |
| Fugas entre negocios (13 preguntas cruzadas) | 0 | **0** |

- **Se sostiene en `test`:** las preguntas simples, el aislamiento entre
  negocios y que el sistema no invente datos cuando los documentos no
  tienen la respuesta.
- **No generaliza:** las preguntas que combinan varios documentos caen de
  75 % a 38 %. La mayoría de los fallos son de recuperación (no llega el
  segundo dato necesario con K = 5) o respuestas a medias; uno supone una
  condición que el documento no dice. Con 8 combinadas por conjunto, la
  diferencia es orientativa, no estadística.
- Las preguntas sin respuesta que no reciben el estado `sin_informacion`
  reconocen igualmente que falta el dato, sin inventarlo.

## Limitaciones conocidas

- Documentos sintéticos, más limpios que los reales, y conjuntos de
  evaluación pequeños: las diferencias entre `dev` y `test` son
  orientativas.
- El juez es Gemma 4 31B, no un modelo de Gemini como dice el SDD 12.3:
  el candidato de Gemini solo admitía 20 peticiones al día. Al ser de otra
  familia evita el sesgo de autoevaluación, pero es una desviación
  declarada ([`docs/proveedores.md`](docs/proveedores.md)). Una revisión
  humana a ciegas de 20 respuestas de `dev` coincidió con él en 13/13
  casos de exactitud y 16/16 de dato inventado, pero la muestra es
  pequeña y no contenía invenciones: muestra que el juez no da falsas
  alarmas, no que detecte bien una invención.
- Las preguntas que combinan varios documentos son el punto débil
  (38 % de exactitud en `test`).
- El streaming al cliente se simula troceando la respuesta ya validada;
  no se mide el tiempo hasta el primer token.
- Acceso por clave compartida por negocio, sin usuarios ni roles (lo que
  propone el SDD 13; el 3.2 deja fuera la autenticación completa). Sobre
  HTTP en local no protege frente a quien observe la red, y la lista de
  negocios (id y nombre) es pública: es una protección de prototipo.
- Dentro de un negocio, el id de documento es el nombre de fichero sin
  extensión: subir `faq.md` y después `faq.pdf` sustituye al primero.

## Estructura

```text
backend/app/        núcleo y API: api/, core/, loaders/, chunkers/, embeddings/,
                    stores/, providers/, rag/, services/, schemas/
backend/scripts/    ingest.py y generador de documentos sintéticos
backend/tests/      tests pytest (sin red: los proveedores se simulan)
frontend/           React + TypeScript + Vite (chat y panel de administración)
workspaces/<id>/    config.yaml, docs/ y ficha maestra de cada negocio
eval/               questions/, run_eval.py, judge.py, revision_humana.py, results/
docs/               SDD, proveedores, despliegue, apertura y planes de cada bloque
```
