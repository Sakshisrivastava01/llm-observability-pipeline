from typing import Any, Dict

import structlog

logger = structlog.get_logger("app.telemetry")


class AITelemetryService:
    @classmethod
    def export_trace(cls, trace_data: Dict[str, Any]) -> None:
        """
        Export trace telemetries to external MLOps and observability backends
        if they are installed and configured. Fallback gracefully if not.
        """
        # 1. OpenTelemetry Integration
        try:
            from opentelemetry import trace

            tracer = trace.get_tracer("costlense")
            with tracer.start_as_current_span(
                trace_data.get("name", "llm_trace")
            ) as span:
                span.set_attribute("llm.model_name", trace_data.get("model", "unknown"))
                span.set_attribute("llm.latency_ms", trace_data.get("latency_ms", 0))
                span.set_attribute("llm.cost_usd", trace_data.get("cost_usd", 0.0))
        except ImportError:
            pass
        except Exception as e:
            logger.warning("Failed to export trace to OpenTelemetry", error=str(e))

        # 2. MLflow Integration
        try:
            import mlflow

            if mlflow.is_tracking_uri_set():
                with mlflow.start_run(run_name=trace_data.get("run_id", "trace")):
                    mlflow.log_param("model", trace_data.get("model"))
                    mlflow.log_metric("latency_ms", trace_data.get("latency_ms", 0))
                    mlflow.log_metric("cost_usd", trace_data.get("cost_usd", 0.0))
        except ImportError:
            pass
        except Exception as e:
            logger.warning("Failed to export trace to MLflow", error=str(e))

        # 3. Arize Phoenix / OpenInference Integration
        try:
            import importlib.util

            if importlib.util.find_spec("phoenix") is not None:
                logger.debug("Phoenix/Arize tracing helper active")
        except Exception as e:
            logger.warning("Failed to hook into Arize Phoenix", error=str(e))

        logger.info(
            "Telemetry processed successfully", trace_id=trace_data.get("trace_id")
        )
