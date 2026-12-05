"""État de santé du backend (utile au frontend et à la supervision)."""
from pathlib import Path

from django.conf import settings
from django.db import connection
from django.utils import timezone
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema
from rest_framework.response import Response
from rest_framework.views import APIView


class HealthView(APIView):
    """Vérifie la base de données et la présence des artefacts de modèles (sans les charger)."""

    @extend_schema(tags=["Système"], responses=OpenApiTypes.OBJECT, summary="État de santé du backend")
    def get(self, request):
        from apps.rice.inference import ARCHITECTURES, classifier_is_ready
        from apps.trading.forecaster import forecaster_is_ready

        try:
            connection.ensure_connection()
            db_ok = True
        except Exception:  # pragma: no cover - dépend de l'environnement
            db_ok = False

        rice_dir = Path(settings.RICE["MODELS_DIR"])
        trading_dir = Path(settings.TRADING["MODELS_DIR"])
        rice_files = {name: (rice_dir / f"{name}.pt").exists() for name in ARCHITECTURES}
        forecast_file = (trading_dir / settings.TRADING["MODEL_FILE"]).exists()

        healthy = db_ok and any(rice_files.values()) and forecast_file
        return Response(
            {
                "status": "ok" if healthy else "degraded",
                "company": settings.COMPANY_NAME,
                "server_time": timezone.now().isoformat(),
                "database": "ok" if db_ok else "error",
                "rice": {
                    "models_dir": str(rice_dir),
                    "weights_found": rice_files,
                    "default_model": settings.RICE["DEFAULT_MODEL"],
                    "loaded_in_memory": classifier_is_ready(),
                },
                "trading": {
                    "models_dir": str(trading_dir),
                    "model_file_found": forecast_file,
                    "ticker": settings.TRADING["TICKER"],
                    "loaded_in_memory": forecaster_is_ready(),
                },
            }
        )
