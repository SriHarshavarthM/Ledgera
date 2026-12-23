from fastapi import APIRouter

from app.api import auth, budgets, categories, dashboard, profile, reports, transactions

api_router = APIRouter(prefix="/api/v1")
api_router.include_router(auth.router)
api_router.include_router(profile.router)
api_router.include_router(categories.router)
api_router.include_router(transactions.router)
api_router.include_router(budgets.router)
api_router.include_router(dashboard.router)
api_router.include_router(reports.router)
