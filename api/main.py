"""Point d'entrée de l'API Chrysus (servi par Vercel via api/vercel.json, ou `uvicorn main:app`)."""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

import events
import markets
import nations
import settings

app = FastAPI(title="Chrysus API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=[settings.FRONTEND_ORIGIN],
    allow_methods=["GET"],
    allow_headers=["*"],
)

for module in (markets, nations, events):
    app.include_router(module.router)
