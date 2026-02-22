from fastapi import FastAPI

from budget.entrypoints.routers import auth, budgets, transactions

app = FastAPI(title="Budget Tracker", version="0.1.0")

app.include_router(auth.router)
app.include_router(transactions.router)
app.include_router(budgets.router)
