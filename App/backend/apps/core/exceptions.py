"""Exceptions métier partagées, converties par DRF en réponses HTTP propres."""
from rest_framework import status
from rest_framework.exceptions import APIException


class ServiceUnavailable(APIException):
    status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    default_detail = "Service temporairement indisponible."
    default_code = "service_unavailable"


class ModelUnavailable(ServiceUnavailable):
    default_detail = "Le modèle demandé est introuvable ou n'a pas pu être chargé."
    default_code = "model_unavailable"


class MarketDataUnavailable(ServiceUnavailable):
    default_detail = "Impossible de récupérer les données de marché (Yahoo Finance)."
    default_code = "market_data_unavailable"
