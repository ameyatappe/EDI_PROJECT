"""FastAPI entry point for the genuine EDI forecast demonstration."""
from contextlib import asynccontextmanager
import logging
import os

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from backend.request_limits import ForecastRequestLimits
from backend.routes.genuine import router as genuine_router
from backend.services.genuine import (
    MODEL_DIR, REPLAY_DATE, ForecastArchive, ForecastError, GenuineService,
)

logger = logging.getLogger(__name__)


def create_app(*, model_directory=MODEL_DIR, archive=None, enable_legacy=False,
               load_regressor=True, require_history=False, cors_origins=None,
               body_limit=131072, rate_limit=240):
    @asynccontextmanager
    async def lifespan(app):
        app.state.genuine_service = None
        app.state.replay_ready = False
        try:
            app.state.genuine_service = GenuineService(model_directory, archive, load_regressor=load_regressor)
        except Exception:
            logger.exception("Approved genuine model bundle failed readiness checks")
        if app.state.genuine_service is not None:
            try:
                app.state.genuine_service.archive.get("replay", REPLAY_DATE)
                app.state.replay_ready = True
            except ForecastError as error:
                logger.warning("Default genuine replay unavailable: %s", error)
        if enable_legacy:
            from backend.database import Base, engine as db_engine
            from backend.services.geojson_service import geojson_service
            from backend.services.inference import engine

            try:
                Base.metadata.create_all(bind=db_engine)
                engine.load_models(str(MODEL_DIR.parents[1] / "backend" / "models"))
                geojson_service.load_grid(str(MODEL_DIR.parents[1] / "backend" / "grid_cache.json"))
            except Exception:
                logger.exception("Legacy SIH demo initialization failed")
        yield

    app = FastAPI(
        title="Forecast Bust Detection — EDI Demonstration",
        description="Five-city ECMWF IFS forecast bust estimates relative to ERA5 reanalysis.",
        version="2.0.0", lifespan=lifespan,
    )
    app.state.require_history = require_history
    app.add_middleware(ForecastRequestLimits, body_limit=body_limit, rate_limit=rate_limit)
    app.add_middleware(CORSMiddleware, allow_origins=["*"] if cors_origins is None else cors_origins,
                       allow_credentials=False,
                       allow_methods=["*"], allow_headers=["*"], expose_headers=["Retry-After"])
    app.include_router(genuine_router)

    @app.exception_handler(ForecastError)
    async def forecast_error(request: Request, error: ForecastError):
        return JSONResponse(status_code=error.status, content={
            "detail": {"code": error.code, "message": str(error)},
        })

    @app.exception_handler(RequestValidationError)
    async def invalid_request(request: Request, error: RequestValidationError):
        return JSONResponse(status_code=422, content={"detail": [
            {key: item[key] for key in ("loc", "msg", "type")} for item in error.errors()
        ]})

    @app.exception_handler(Exception)
    async def unexpected_error(request: Request, error: Exception):
        return JSONResponse(status_code=500, content={
            "detail": {"code": "internal_error", "message": "The forecast service could not complete the request."},
        })

    @app.get("/")
    def root():
        return {"message": "Forecast Bust Detection API", "docs": "/docs", "health": "/api/health"}

    if enable_legacy:
        from backend.routes.analytics import analytics_router
        from backend.routes.history import history_router
        from backend.routes.map_routes import map_router
        from backend.routes.predict import predict_router

        for legacy in (predict_router, map_router, history_router, analytics_router):
            app.include_router(legacy, prefix="/legacy", tags=["Legacy SIH synthetic demo"])

        @app.middleware("http")
        async def label_legacy(request: Request, call_next):
            response = await call_next(request)
            if request.url.path.startswith("/legacy/"):
                response.headers["X-Forecast-Data-Scope"] = "legacy-synthetic-demo"
            return response

    return app


app = create_app(
    archive=ForecastArchive(offline=os.getenv("FORECAST_MODE", "offline").lower() != "live"),
    enable_legacy=os.getenv("ENABLE_LEGACY_DEMO") == "1",
    load_regressor=os.getenv("LOAD_EXPERIMENTAL_REGRESSOR", "1") == "1",
    require_history=os.getenv("REQUIRE_HISTORICAL_ASSETS") == "1",
    body_limit=int(os.getenv("FORECAST_BODY_LIMIT_BYTES", "131072")),
    rate_limit=int(os.getenv("FORECAST_REQUESTS_PER_MINUTE", "240")),
    cors_origins=[origin.strip() for origin in os.getenv("CORS_ORIGINS", "*").split(",") if origin.strip()],
)


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("backend.main:app", host="127.0.0.1", port=8000)
