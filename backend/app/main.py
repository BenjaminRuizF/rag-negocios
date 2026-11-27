from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api import chat, config, documents, health, workspaces

app = FastAPI(title="Asistente RAG de negocios")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_methods=["GET", "POST", "DELETE"],
    allow_headers=["Content-Type", "Authorization"],
)

app.include_router(health.router)
app.include_router(workspaces.router)
app.include_router(config.router)
app.include_router(documents.router)
app.include_router(chat.router)
