from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.config import settings
from app.database import init_system_db
from app.utils.db_seeder import seed_ecommerce_db

# Import routers
from app.routers.auth import router as auth_router
from app.routers.databases import router as databases_router
from app.routers.query import router as query_router
from app.routers.schema import router as schema_router
from app.routers.analytics import router as analytics_router

app = FastAPI(
    title=settings.PROJECT_NAME,
    description="QueryMind Natural Language to SQL safe execution API",
    version="1.0.0"
)

# Set CORS origins
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # For local development, allow all
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"]
)

# Include routers
app.include_router(auth_router, prefix=f"{settings.API_V1_STR}/auth", tags=["auth"])
app.include_router(databases_router, prefix=f"{settings.API_V1_STR}/databases", tags=["databases"])
app.include_router(query_router, prefix=f"{settings.API_V1_STR}/query", tags=["query"])
app.include_router(schema_router, prefix=f"{settings.API_V1_STR}/schema", tags=["schema"])
app.include_router(analytics_router, prefix=f"{settings.API_V1_STR}/analytics", tags=["analytics"])

@app.on_event("startup")
def startup_event():
    # Initialize the system configurations & history DB tables
    init_system_db()
    
    # Initialize and seed the demo SQLite database
    seed_ecommerce_db("shared_data/ecommerce_sales.db")

@app.get("/health")
def health_check():
    return {"status": "healthy", "service": settings.PROJECT_NAME}
