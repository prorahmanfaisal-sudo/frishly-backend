from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.api.routes.auth import router as auth_router
from app.api.routes.auth_password import (
    router as auth_password_router,
)
from app.api.routes.food_inventory import (
    router as food_inventory_router,
)
from app.api.routes.dashboard import (
    router as dashboard_router,
)


from app.api.routes.food_usage import router as food_usage_router
from app.api.routes.analytics import router as analytics_router


app = FastAPI(
    title="Frishly API",
    description=(
        "Image-Based Organic Food Waste "
        "Management Application for University Students"
    ),
    version="1.0.0",
)


app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:3000",
        "http://127.0.0.1:3000",
    ],
    allow_credentials=False,
    allow_methods=[
        "GET",
        "POST",
        "PUT",
        "PATCH",
        "DELETE",
        "OPTIONS",
    ],
    allow_headers=["Authorization", "Content-Type"],
)


app.include_router(auth_router)
app.include_router(auth_password_router)
app.include_router(food_inventory_router)
app.include_router(dashboard_router)
app.include_router(food_usage_router)
app.include_router(analytics_router)


@app.get("/", tags=["System"])
def root():
    return {
        "application": "Frishly",
        "message": "Welcome to Frishly API",
        "status": "running",
    }


@app.get("/health", tags=["System"])
def health_check():
    return {
        "status": "healthy",
        "service": "Frishly Backend API",
    }
