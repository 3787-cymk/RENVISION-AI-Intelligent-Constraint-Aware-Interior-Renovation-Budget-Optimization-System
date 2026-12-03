import os
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from routers import renvision
from database.db_manager import DBManager

app = FastAPI(title="Renvision AI API", description="Interior Renovation & Budget Optimization Engine")

# Allow frontend to connect
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Initialize database on startup
@app.on_event("startup")
def startup_event():
    DBManager.initialize_db()

# Mount local static folder for images (uploads and generated outputs)
static_path = os.path.join(os.path.dirname(__file__), "static")
os.makedirs(static_path, exist_ok=True)
app.mount("/static", StaticFiles(directory=static_path), name="static")

# Include Renvision router
app.include_router(renvision.router, prefix="/api")
