import os
from dotenv import load_dotenv
from sentence_transformers import SentenceTransformer

load_dotenv("../.env")
model = SentenceTransformer(os.environ["EMBEDDINGS_MODEL"])

passages = [
    "passage: La cuota mensual del gimnasio es de 40 euros.",
    "passage: La matrícula de la academia cuesta 60 euros.",
]
query = "query: ¿Cuánto cuesta el gimnasio al mes?"

p = model.encode(passages, normalize_embeddings=True)
q = model.encode([query], normalize_embeddings=True)[0]
print("Dimensión:", len(q))
for text, vec in zip(passages, p):
    print(f"{float(q @ vec):.3f}  {text}")
