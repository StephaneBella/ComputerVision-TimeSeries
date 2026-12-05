from django.conf import settings
from rest_framework import serializers

from .inference import ARCHITECTURES, DEFAULT_CLASSES
from .models import GrainPrediction, Inspection

MODEL_CHOICES = list(ARCHITECTURES)


class _InspectionMetaSerializer(serializers.Serializer):
    model = serializers.ChoiceField(choices=MODEL_CHOICES, required=False,
                                    help_text="Modèle à utiliser (par défaut : DeepCNN_CBAM).")
    declared_variety = serializers.ChoiceField(choices=DEFAULT_CLASSES, required=False, allow_blank=True,
                                               help_text="Variété déclarée par le fournisseur (active le contrôle).")
    lot_reference = serializers.CharField(max_length=64, required=False, allow_blank=True)
    supplier = serializers.CharField(max_length=128, required=False, allow_blank=True)
    operator = serializers.CharField(max_length=64, required=False, allow_blank=True)

    def validate(self, attrs):
        attrs["model"] = attrs.get("model") or settings.RICE["DEFAULT_MODEL"]
        return attrs


class SinglePredictionSerializer(_InspectionMetaSerializer):
    image = serializers.ImageField(help_text="Photo d'un grain de riz (fond sombre, comme en laboratoire).")
    explain = serializers.BooleanField(default=False, required=False,
                                       help_text="Renvoie une carte de chaleur (Grad-CAM / attention rollout).")


class BatchPredictionSerializer(_InspectionMetaSerializer):
    images = serializers.ListField(child=serializers.ImageField(), required=False, allow_empty=True,
                                   help_text="Plusieurs photos de grains (champ répété).")
    archive = serializers.FileField(required=False, help_text="Archive .zip contenant les photos de l'échantillon.")
    purity_threshold = serializers.FloatField(required=False, min_value=0.5, max_value=1.0,
                                              help_text="Pureté minimale exigée (0.5 – 1.0, défaut 0.95).")

    def validate(self, attrs):
        attrs = super().validate(attrs)
        if not attrs.get("images") and not attrs.get("archive"):
            raise serializers.ValidationError("Fournir au moins un fichier dans `images` ou une archive `archive`.")
        archive = attrs.get("archive")
        if archive and not archive.name.lower().endswith(".zip"):
            raise serializers.ValidationError({"archive": "Seules les archives .zip sont acceptées."})
        return attrs


class GrainPredictionSerializer(serializers.ModelSerializer):
    class Meta:
        model = GrainPrediction
        fields = ["filename", "predicted_class", "confidence", "low_confidence", "probabilities"]


class InspectionSerializer(serializers.ModelSerializer):
    kind_label = serializers.CharField(source="get_kind_display", read_only=True)
    verdict_label = serializers.CharField(source="get_verdict_display", read_only=True)

    class Meta:
        model = Inspection
        fields = ["id", "kind", "kind_label", "lot_reference", "supplier", "operator", "declared_variety",
                  "model_name", "n_received", "n_grains", "n_rejected", "dominant_variety", "mean_confidence",
                  "low_confidence_count", "purity", "purity_threshold", "verdict", "verdict_label",
                  "verdict_reason", "distribution", "processing_time_ms", "created_at"]


class InspectionDetailSerializer(InspectionSerializer):
    grains = GrainPredictionSerializer(many=True, read_only=True)

    class Meta(InspectionSerializer.Meta):
        fields = InspectionSerializer.Meta.fields + ["grains"]
