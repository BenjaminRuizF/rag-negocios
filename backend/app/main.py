from fastapi import FastAPI

from app.api import chat, config, documents, health

app = FastAPI(title="Asistente RAG de negocios")

app.include_router(health.router)
app.include_router(config.router)
app.include_router(documents.router)
app.include_router(chat.router)
