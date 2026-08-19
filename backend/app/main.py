import logging
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.routes import tasks, status, doc_parser, voice

# Configure structured logging for Sentinel AI
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)

# Ye hamara FastAPI "app" object hai — sara backend isi ke around banega
app = FastAPI(
    title="Sentinel AI",
    description="Resilient Offline-First AI Infrastructure",
    version="0.1.0",
)

# CORS = Cross-Origin Resource Sharing
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Plug in the routes (tasks, status, doc_parser, voice)
app.include_router(tasks.router)
app.include_router(status.router)
app.include_router(doc_parser.router)
app.include_router(voice.router)


@app.get("/health")
def health_check():
    return {"status": "ok"}