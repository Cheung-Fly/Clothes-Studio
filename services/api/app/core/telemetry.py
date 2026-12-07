from __future__ import annotations

import structlog
from fastapi import FastAPI

from app.core.config import Settings

logger = structlog.get_logger(__name__)


def setup_telemetry(app: FastAPI, settings: Settings) -> None:
    """按需启用 OpenTelemetry；未安装可选依赖时降级为警告，不影响启动。"""
    if not settings.otel_enabled:
        return

    try:
        from opentelemetry import trace
        from opentelemetry.exporter.otlp.proto.http.trace_exporter import (
            OTLPSpanExporter,
        )
        from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor
        from opentelemetry.instrumentation.httpx import HTTPXClientInstrumentor
        from opentelemetry.instrumentation.sqlalchemy import SQLAlchemyInstrumentor
        from opentelemetry.sdk.resources import SERVICE_NAME, Resource
        from opentelemetry.sdk.trace import TracerProvider
        from opentelemetry.sdk.trace.export import BatchSpanProcessor
    except ImportError:
        logger.warning(
            "otel.disabled",
            reason="optional packages missing, install with `pip install '.[otel]'`",
        )
        return

    resource = Resource.create(
        {SERVICE_NAME: settings.otel_service_name, "deployment.environment": settings.env}
    )
    provider = TracerProvider(resource=resource)
    provider.add_span_processor(
        BatchSpanProcessor(OTLPSpanExporter(endpoint=f"{settings.otel_endpoint}/v1/traces"))
    )
    trace.set_tracer_provider(provider)

    FastAPIInstrumentor.instrument_app(app)
    HTTPXClientInstrumentor().instrument()
    SQLAlchemyInstrumentor().instrument()
    logger.info("otel.enabled", endpoint=settings.otel_endpoint)
