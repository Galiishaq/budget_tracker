from fastapi import FastAPI

from budget.entrypoints.routers import auth

app = FastAPI(title="Budget Tracker", version="0.1.0")

app.include_router(auth.router)
