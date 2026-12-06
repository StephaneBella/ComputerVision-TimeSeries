from django.conf import settings
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import generics
from rest_framework.response import Response
from rest_framework.views import APIView

from . import services
from .models import ForecastCycle
from .serializers import ForecastCycleSerializer

TAG = "Market Desk"
HISTORY_PARAM = OpenApiParameter("history_days", int, description="Nombre de séances d'historique renvoyées "
                                                                   "(20 – 1500, défaut 120).")


def _history_days(request) -> int:
    try:
        value = int(request.query_params.get("history_days", 120))
    except (TypeError, ValueError):
        value = 120
    return max(20, min(value, 1500))


class NvdaForecastView(APIView):
    """
    Prévision NVIDIA à 20 jours de bourse.
    Si le cycle courant est arrivé à échéance (20 séances réelles écoulées), le contexte est rafraîchi
    depuis Yahoo Finance et une nouvelle prévision est émise automatiquement.
    """

    @extend_schema(tags=[TAG], parameters=[HISTORY_PARAM], responses=OpenApiTypes.OBJECT,
                   summary="Prévision NVIDIA (cycle glissant de 20 jours)")
    def get(self, request):
        cycle, series, refreshed = services.get_current_cycle()
        return Response(services.build_forecast_payload(cycle, series, _history_days(request), refreshed))


class NvdaActualsRefreshView(APIView):
    """
    Actualise les valeurs réelles : retélécharge les derniers cours de clôture depuis Yahoo Finance
    (sans cache) et met à jour la comparaison prévu / réalisé de la prévision en cours.
    La prévision n'est pas recalculée, sauf si les 20 séances du cycle sont désormais écoulées.
    """

    @extend_schema(tags=[TAG], request=None, parameters=[HISTORY_PARAM], responses=OpenApiTypes.OBJECT,
                   summary="Actualiser les cours réels (comparaison prévu / réalisé)")
    def post(self, request):
        cycle, series, refreshed = services.get_current_cycle(fresh=True)
        return Response(services.build_forecast_payload(cycle, series, _history_days(request), refreshed))


class NvdaForecastRefreshView(APIView):
    """Force la clôture du cycle courant et l'émission immédiate d'une nouvelle prévision."""

    @extend_schema(tags=[TAG], request=None, parameters=[HISTORY_PARAM], responses=OpenApiTypes.OBJECT,
                   summary="Forcer une nouvelle prévision")
    def post(self, request):
        cycle, series, refreshed = services.get_current_cycle(force=True, trigger=ForecastCycle.Trigger.MANUAL)
        return Response(services.build_forecast_payload(cycle, series, _history_days(request), refreshed))


class ForecastCycleListView(generics.ListAPIView):
    """Historique des cycles et de leur performance réalisée (suivi du modèle en production)."""
    serializer_class = ForecastCycleSerializer

    @extend_schema(tags=[TAG], summary="Historique des cycles de prévision",
                   parameters=[OpenApiParameter("status", str, enum=["ACTIVE", "CLOSED"])])
    def get(self, request, *args, **kwargs):
        return super().get(request, *args, **kwargs)

    def get_queryset(self):
        qs = ForecastCycle.objects.filter(ticker=settings.TRADING["TICKER"])
        if self.request.query_params.get("status"):
            qs = qs.filter(status=self.request.query_params["status"])
        return qs
