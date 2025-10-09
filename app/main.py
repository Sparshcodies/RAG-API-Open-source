import os
from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware
from app.config import settings
from app.database import init_db
from app.routes import auth_routes, docs_routes, ai_routes

os.makedirs(settings.upload_dir, exist_ok=True)

app = FastAPI(title="RAG Backend API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins.split(",") if settings.cors_origins else ["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.mount("/static", StaticFiles(directory="app"), name="static")

app.include_router(auth_routes.router)
app.include_router(docs_routes.router)
app.include_router(ai_routes.router)

@app.on_event("startup")
async def on_startup():
    await init_db()
    print("✅ Database tables created (if not exist).")

@app.get("/")
def root():
    return {"message": "API is running!"}

@app.get("/health")
async def health():
    return {"status": "ok"}
    
if __name__ == "__main__":
    print("Use the command \'uvicorn app.main:app --host 0.0.0.0 --port 8088 --reload/' to run the service./'")