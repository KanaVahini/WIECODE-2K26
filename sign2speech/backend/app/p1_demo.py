
import os
import tempfile

from pathlib import Path
from fastapi.middleware.cors import CORSMiddleware
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from .memory import db


demo_directory = tempfile.TemporaryDirectory(
    prefix="sign2speech_demo_"
)

db.DB_PATH = Path(demo_directory.name) / "demo.db"

os.environ["SIGN2SPEECH_DB_PATH"] = str(db.DB_PATH)

from scripts.seed_db import seed_all

seed_all(skip_vectors=True)

from .api import (
    profile,
    contacts,
    persona,
    consent,
    contexts,
    scenarios,
    replies,
    phrases,
    history,
    learned,
    emergency,
    debug
)


app = FastAPI(
    title="Sign2Speech - Person 1 API",
    description="Local synthetic API testing server",
    version="1.2.0"
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173"
    ],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"]
)



@app.middleware("http")
async def demo_only(request: Request, call_next):

    allowed_hosts = {
        "127.0.0.1",
        "::1",
        "testclient"
    }

    if (
        request.client is None
        or request.client.host not in allowed_hosts
    ):
        return JSONResponse(
            status_code=403,
            content={"detail": "Local demo only"}
        )

    return await call_next(request)


app.include_router(profile.router)
app.include_router(contacts.router)
app.include_router(persona.router)
app.include_router(consent.router)

app.include_router(contexts.router)
app.include_router(scenarios.router)
app.include_router(replies.router)
app.include_router(phrases.router)

app.include_router(history.router)
app.include_router(learned.router)
app.include_router(emergency.router)
app.include_router(debug.router)


@app.get("/")
def root():

    return {
        "project": "Sign2Speech",
        "module": "Person 1",
        "status": "running",
        "mode": "synthetic_demo"
    }


@app.get("/health")
def health():

    return {"status": "healthy"}

