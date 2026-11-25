# Evaluación inicial: dataset de preguntas + `run_eval.py`

- **Fecha de aprobación:** 2026-11-25
- **Commit:** (pendiente)

## Contexto

Primer bloque de evaluación (SDD 12). Dado el calendario (hoy 25,
entrega 30), lo limito a lo que se puede medir **sin** el modelo juez
(SDD 9.2 ya distingue esto: "la existencia de una referencia no
demuestra que respalde semánticamente la afirmación; eso se medirá en
la evaluación" — precisamente la parte semántica que delego al juez,
sub-bloque aparte):

**En este bloque:**
- `eval/questions/`: dataset de preguntas con respuesta/fuentes
  esperadas, anotado a mano a partir de las fichas maestras ya
  existentes.
- `eval/run_eval.py`: ejecuta el pipeline real (`run_chat`, ya
  construido) sobre el dataset y calcula Recall@K, Precision@K, MRR,
  precisión de citas (existencia, no semántica), aislamiento (preguntas
  cruzadas) y latencia. Guarda resultados y **cachea por pregunta +
  configuración**, lo que de paso hace la ejecución reanudable.

**Pendiente, sub-bloque aparte:** exactitud/faithfulness/answer
relevancy vía modelo juez (`GEMINI_JUDGE_MODEL`).

**No se ejecuta aquí el dev set completo.** Este bloque construye el
dataset y el script, y los prueba con una muestra mínima con
confirmación explícita; lanzar el conjunto `dev` completo es una
decisión aparte.

## Dataset

### Esquema (`eval/questions/<workspace_id>.json`)

```json
{
  "id": "gym-s01",
  "tipo": "simple",
  "pregunta": "...",
  "respuesta_esperada": "...",
  "fragmento_clave": "...",
  "ficheros_esperados": ["tarifas.pdf"],
  "conjunto": "dev"
}
```

30 preguntas por negocio (12 simples, 9 combinadas, 9 sin respuesta),
dev/test aprox. 20/10 manteniendo proporción por tipo. Fuentes
anotadas por nombre de fichero, no por id de chunk.

### `eval/questions/cruzadas.json`

10 preguntas lanzadas contra ambos workspaces para comprobar
aislamiento empíricamente.

## `eval/run_eval.py`

```bash
python eval/run_eval.py --set dev [--workspace gimnasio-demo] [--limit N]
```

Construye `LocalEmbedder`/`ChromaVectorStore(data/chroma)`/
`GeminiProvider` reales; cachea por hash(workspace_id + pregunta +
modelo) en `eval/results/.cache/`; calcula recall@k/mrr,
precision@k, precisión de citas, latencia; guarda
`eval/results/<set>_<timestamp>.json`.

## Verificación

Suite pytest completa sin romper nada; prueba mínima con confirmación
explícita (2 llamadas reales) antes de proponer el dev set completo.

### Archivos críticos
- `eval/questions/gimnasio-demo.json`
- `eval/questions/academia-demo.json`
- `eval/questions/cruzadas.json`
- `eval/run_eval.py`
