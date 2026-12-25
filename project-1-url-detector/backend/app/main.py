from contextlib import asynccontextmanager
from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware

from app.config import APP_TITLE, APP_VERSION, SERVER_NODE
from app.database import mongo_service
from app.model_service import url_model_service
from app.schemas import HealthResponse, PredictRequest, PredictResponse


@asynccontextmanager
async def lifespan(app: FastAPI):
    url_model_service.load()
    mongo_service.connect()
    yield
    mongo_service.close()


app = FastAPI(title=APP_TITLE, version=APP_VERSION, lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/")
def root():
    return {
        "service": APP_TITLE,
        "version": APP_VERSION,
        "docs": "/docs",
        "health": "/api/health",
    }


@app.get("/api/health", response_model=HealthResponse)
def health_check():
    return HealthResponse(
        status="ok" if url_model_service.loaded else "degraded",
        node=SERVER_NODE,
        model_loaded=url_model_service.loaded,
        model_name=url_model_service.metadata.get("model_name"),
        db_connected=mongo_service.is_alive(),
    )


@app.get("/api/model-info")
def get_model_info():
    if not url_model_service.loaded:
        raise HTTPException(status_code=503, detail="Model henüz hazır değil.")
    return url_model_service.metadata


@app.post("/api/predict", response_model=PredictResponse)
def predict_url(payload: PredictRequest):
    if not url_model_service.loaded:
        raise HTTPException(status_code=503, detail="Model henüz yüklenmedi.")

    try:
        result = url_model_service.predict(payload.url)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Tahmin sırasında hata oluştu: {exc}")

    saved = mongo_service.save_scan(result)
    result["saved_to_db"] = saved
    return PredictResponse(**result)


@app.get("/api/history")
def get_history(limit: int = Query(default=15, ge=1, le=100)):
    return {
        "count": limit,
        "db_connected": mongo_service.is_alive(),
        "items": mongo_service.get_recent_scans(limit=limit),
    }


@app.get("/api/stats")
def get_stats():
    return mongo_service.get_stats()