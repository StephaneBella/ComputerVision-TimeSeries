from django.conf import settings
from django.db.models import Count, Q, Sum
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import generics, status
from rest_framework.parsers import FormParser, MultiPartParser
from rest_framework.response import Response
from rest_framework.views import APIView

from . import services
from .catalog import VARIETIES
from .inference import ARCHITECTURES, get_classifier
from .models import Inspection
from .serializers import (BatchPredictionSerializer, InspectionDetailSerializer, InspectionSerializer,
                          SinglePredictionSerializer)

TAG = "RiceScan"


class RicePredictView(generics.GenericAPIView):
    """Identification de la variété d'UN grain de riz."""
    serializer_class = SinglePredictionSerializer
    parser_classes = [MultiPartParser, FormParser]

    @extend_schema(tags=[TAG], responses={201: OpenApiTypes.OBJECT}, summary="Prédiction individuelle")
    def post(self, request):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = dict(serializer.validated_data)
        image = data.pop("image")
        return Response(services.inspect_single(image, data), status=status.HTTP_201_CREATED)


class RiceBatchPredictView(generics.GenericAPIView):
    """Contrôle de conformité d'un lot à partir d'un échantillon de grains (fichiers multiples et/ou ZIP)."""
    serializer_class = BatchPredictionSerializer
    parser_classes = [MultiPartParser, FormParser]

    @extend_schema(tags=[TAG], responses={201: OpenApiTypes.OBJECT}, summary="Prédiction en batch (lot)")
    def post(self, request):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = dict(serializer.validated_data)
        images, archive = data.pop("images", None), data.pop("archive", None)
        return Response(services.inspect_batch(images, archive, data), status=status.HTTP_201_CREATED)


class RiceModelsView(APIView):
    """Modèles disponibles et leurs performances sur le jeu de test."""

    @extend_schema(tags=[TAG], responses=OpenApiTypes.OBJECT, summary="Catalogue des modèles")
    def get(self, request):
        clf = get_classifier()
        available = set(clf.available_models())
        models = []
        for name, spec in ARCHITECTURES.items():
            m = clf.metrics.get(name, {})
            models.append({
                "name": name,
                "label": spec["label"],
                "available": name in available,
                "loaded": name in clf.loaded_models,
                "explainer": spec["explainer"],
                "test_accuracy": m.get("test_acc"),
                "test_macro_f1": m.get("test_macro_f1"),
                "test_errors": m.get("test_errors"),
                "params": m.get("params"),
                "latency_ms_per_img": m.get("latency_ms_per_img"),
            })
        return Response({
            "default_model": settings.RICE["DEFAULT_MODEL"],
            "device": str(clf.device),
            "classes": clf.classes,
            "image_size": clf.img_size,
            "low_confidence_threshold": clf.low_confidence,
            "default_purity_threshold": settings.RICE["DEFAULT_PURITY_THRESHOLD"],
            "models": models,
        })


class VarietiesView(APIView):
    @extend_schema(tags=[TAG], responses=OpenApiTypes.OBJECT, summary="Référentiel des variétés")
    def get(self, request):
        return Response([{"name": k, **v} for k, v in VARIETIES.items()])


class InspectionListView(generics.ListAPIView):
    """Historique des inspections (filtrable)."""
    serializer_class = InspectionSerializer

    @extend_schema(tags=[TAG], summary="Historique des inspections", parameters=[
        OpenApiParameter("kind", str, enum=["single", "batch"]),
        OpenApiParameter("verdict", str, enum=[v for v, _ in Inspection.Verdict.choices]),
        OpenApiParameter("variety", str, description="Variété déclarée ou dominante"),
        OpenApiParameter("search", str, description="Référence de lot, fournisseur ou opérateur"),
    ])
    def get(self, request, *args, **kwargs):
        return super().get(request, *args, **kwargs)

    def get_queryset(self):
        qs = Inspection.objects.all()
        p = self.request.query_params
        if p.get("kind"):
            qs = qs.filter(kind=p["kind"])
        if p.get("verdict"):
            qs = qs.filter(verdict=p["verdict"])
        if p.get("variety"):
            qs = qs.filter(Q(declared_variety=p["variety"]) | Q(dominant_variety=p["variety"]))
        if p.get("search"):
            s = p["search"]
            qs = qs.filter(Q(lot_reference__icontains=s) | Q(supplier__icontains=s) | Q(operator__icontains=s))
        return qs


class InspectionDetailView(generics.RetrieveAPIView):
    queryset = Inspection.objects.prefetch_related("grains")
    serializer_class = InspectionDetailSerializer

    @extend_schema(tags=[TAG], summary="Détail d'une inspection (avec tous les grains)")
    def get(self, request, *args, **kwargs):
        return super().get(request, *args, **kwargs)


class RiceStatsView(APIView):
    """Indicateurs agrégés pour le tableau de bord qualité."""

    @extend_schema(tags=[TAG], responses=OpenApiTypes.OBJECT, summary="Statistiques qualité")
    def get(self, request):
        batches = Inspection.objects.filter(kind=Inspection.Kind.BATCH)
        verdicts = dict(batches.exclude(verdict="").order_by().values_list("verdict").annotate(n=Count("id")))
        controlled = sum(verdicts.values())
        return Response({
            "total_inspections": Inspection.objects.count(),
            "total_batches": batches.count(),
            "total_grains_analyzed": Inspection.objects.aggregate(n=Sum("n_grains"))["n"] or 0,
            "verdicts": {v: verdicts.get(v, 0) for v, _ in Inspection.Verdict.choices},
            "non_conformity_rate": round(verdicts.get(Inspection.Verdict.NON_CONFORME, 0) / controlled, 4)
            if controlled else None,
        })
