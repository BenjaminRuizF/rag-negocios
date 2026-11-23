# Embedder local: `intfloat/multilingual-e5-base`

- **Fecha de aprobación:** 2026-11-23
- **Commit:** `33fcc81` — Embedder local con multilingual-e5-base

## Contexto

Con lector de PDF y chunker ya implementados, el siguiente punto de
extensión del SDD (tabla 5.3) es el embedder: `embed(texts) -> vectors`,
"un modelo multilingüe" local para el MVP (decisión ya cerrada en el SDD,
sección 18: `intfloat/multilingual-e5-base`, local, sin API). Esto
desbloquea `stores/chroma.py` (necesita vectores para indexar y para
buscar).

El contrato `Embedder.embed_documents`/`embed_query` ya existe
(`backend/app/core/interfaces/embedder.py`) con dos métodos explícitos
-- no un flag de modo -- precisamente para que el prefijo obligatorio
`passage:`/`query:` (SDD 8.6) no dependa de que el llamador no se
equivoque con un string. No se toca esa interfaz.

Ya existía una prueba manual real de este mismo modelo:
`backend/scripts/smoke_embeddings.py`, que carga
`SentenceTransformer(os.environ["EMBEDDINGS_MODEL"])`, antepone los
prefijos a mano y usa `normalize_embeddings=True`. El modelo ya estaba
descargado en caché local desde esa prueba (hecha durante el setup), así
que cargarlo en tests no requiere red.

Este bloque **no incluye** `core/config.py` (todavía no existe, así que el
nombre del modelo no se lee de `.env`/`config.yaml` aquí; se recibe como
parámetro del constructor, con el valor de la SDD como default) ni
`stores/chroma.py`.

## Diseño

### `backend/app/embeddings/local.py`

```python
class LocalEmbedder(Embedder):
    def __init__(self, model_name: str = "intfloat/multilingual-e5-base") -> None:
        self._model = SentenceTransformer(model_name)

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        prefixed = [f"passage: {t}" for t in texts]
        vectors = self._model.encode(prefixed, normalize_embeddings=True)
        return vectors.tolist()

    def embed_query(self, text: str) -> list[float]:
        vector = self._model.encode([f"query: {text}"], normalize_embeddings=True)[0]
        return vector.tolist()
```

- El modelo se carga una vez en `__init__` (coste de carga es alto; no se
  recarga en cada llamada).
- `normalize_embeddings=True` replica exactamente el script de smoke ya
  validado manualmente -- mismo comportamiento, ahora detrás del contrato.
- Sin manejo de errores especulativo: si `SentenceTransformer` falla al
  cargar el modelo, la excepción de la librería se propaga tal cual (igual
  que el smoke script); no hay un `EmbedderError` definido en el contrato,
  así que no se inventa uno aquí.

`backend/app/embeddings/__init__.py` vacío.

### Tests -- `backend/tests/embeddings/test_local.py`

Dos grupos, por motivos distintos:

1. **Rápidos, con el `SentenceTransformer` sustituido por un doble de
   prueba** (vía `monkeypatch` sobre `app.embeddings.local.SentenceTransformer`):
   verifican la lógica propia -- que `embed_documents` antepone
   `"passage: "` a cada texto y `embed_query` antepone `"query: "`, que se
   llama con `normalize_embeddings=True`, y que la salida es
   `list[list[float]]` / `list[float]` (no arrays de numpy). Cargar el
   modelo real en cada test sería lento sin aportar nada a esta parte de
   la lógica.
2. **Uno real, con el modelo local de verdad** (igual que
   `smoke_embeddings.py`, pero automatizado): carga `LocalEmbedder()` una
   vez por módulo (fixture `scope="module"`), comprueba la dimensión del
   vector (768) y que una pregunta sobre la cuota del gimnasio tiene mayor
   similitud coseno con un fragmento sobre precios del gimnasio que con
   uno de la academia -- mismo criterio que ya se verificó a mano. Esto es
   lo único en el proyecto que prueba de verdad el modelo de embeddings
   configurado, sin red (ya está en caché) aunque sí más lento (carga del
   modelo, ~1-1.5 min si se ejecuta solo) que el resto de la suite.

## Verificación

```bash
cd backend
../.venv/Scripts/python.exe -m pytest tests/embeddings/test_local.py -v
../.venv/Scripts/python.exe -m pytest -q   # suite completa
```

Además, demo manual encadenando `PdfLoader` -> `ParagraphChunker` ->
`LocalEmbedder` sobre `tests/fixtures/sample.pdf`, comprobando la
dimensión (768) de los vectores generados para los chunks reales.

### Archivos críticos
- `backend/app/embeddings/local.py`
- `backend/tests/embeddings/test_local.py`
