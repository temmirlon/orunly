"""FastAPI application factory with CORS, correlation IDs, and unified error handling."""

import uuid
from collections.abc import Awaitable, Callable

from fastapi import FastAPI, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from orunly.api.v1.routes import get_geocoder, get_repository
from orunly.api.v1.routes import router as v1_router
from orunly.api.v1.schemas import ErrorResponse
from orunly.core.config import Settings, get_settings
from orunly.core.constants import API_V1_PREFIX, APP_NAME, APP_VERSION, REQUEST_ID_HEADER
from orunly.core.errors import OrunlyError
from orunly.core.logging import configure_logging, request_id_ctx
from orunly.domain.ports import RegionRepository
from orunly.geo.geocoder import Geocoder, NominatimGeocoder
from orunly.geo.repository import LocalMunichRepository


def create_app(
    settings: Settings | None = None,
    repository: RegionRepository | None = None,
    geocoder: Geocoder | None = None,
) -> FastAPI:
    cfg = settings or get_settings()
    configure_logging(cfg.log_level, cfg.log_dir)

    repo = repository or LocalMunichRepository(cfg.data_dir)
    geo_client = geocoder or NominatimGeocoder()

    application = FastAPI(title=APP_NAME, version=APP_VERSION)
    application.add_middleware(
        CORSMiddleware,
        allow_origins=cfg.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @application.middleware("http")
    async def attach_request_id(
        request: Request,
        call_next: Callable[[Request], Awaitable[Response]],
    ) -> Response:
        req_id = request.headers.get(REQUEST_ID_HEADER) or uuid.uuid4().hex[:12]
        token = request_id_ctx.set(req_id)
        try:
            response = await call_next(request)
            response.headers[REQUEST_ID_HEADER] = req_id
            return response
        finally:
            request_id_ctx.reset(token)

    @application.exception_handler(OrunlyError)
    async def handle_orunly_error(_request: Request, exc: OrunlyError) -> JSONResponse:
        payload = ErrorResponse(
            code=exc.code,
            message_key=exc.message_key,
            details=exc.details,
        )
        return JSONResponse(status_code=exc.status_code, content=payload.model_dump())

    application.dependency_overrides[get_repository] = lambda: repo
    application.dependency_overrides[get_geocoder] = lambda: geo_client
    application.include_router(v1_router, prefix=API_V1_PREFIX)
    return application


app = create_app()
