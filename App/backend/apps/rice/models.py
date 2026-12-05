"""Traçabilité des inspections qualité (exigée en cas de litige fournisseur)."""
import uuid

from django.db import models


class Inspection(models.Model):
    class Kind(models.TextChoices):
        SINGLE = "single", "Grain unique"
        BATCH = "batch", "Lot (échantillon)"

    class Verdict(models.TextChoices):
        CONFORME = "CONFORME", "Conforme"
        A_VERIFIER = "A_VERIFIER", "À vérifier par un analyste"
        NON_CONFORME = "NON_CONFORME", "Non conforme"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    kind = models.CharField(max_length=10, choices=Kind.choices)
    lot_reference = models.CharField(max_length=64, blank=True, db_index=True)
    supplier = models.CharField(max_length=128, blank=True)
    operator = models.CharField(max_length=64, blank=True)
    declared_variety = models.CharField(max_length=32, blank=True)
    model_name = models.CharField(max_length=32)

    n_received = models.PositiveIntegerField(default=0)
    n_grains = models.PositiveIntegerField(default=0)
    n_rejected = models.PositiveIntegerField(default=0)
    distribution = models.JSONField(default=dict)
    dominant_variety = models.CharField(max_length=32, blank=True)
    mean_confidence = models.FloatField(null=True, blank=True)
    low_confidence_count = models.PositiveIntegerField(default=0)

    purity = models.FloatField(null=True, blank=True)
    purity_threshold = models.FloatField(null=True, blank=True)
    verdict = models.CharField(max_length=16, choices=Verdict.choices, blank=True)
    verdict_reason = models.TextField(blank=True)

    processing_time_ms = models.FloatField(default=0)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        ref = self.lot_reference or str(self.id)[:8]
        return f"{self.get_kind_display()} {ref} — {self.verdict or self.dominant_variety}"


class GrainPrediction(models.Model):
    inspection = models.ForeignKey(Inspection, related_name="grains", on_delete=models.CASCADE)
    filename = models.CharField(max_length=255)
    predicted_class = models.CharField(max_length=32)
    confidence = models.FloatField()
    low_confidence = models.BooleanField(default=False)
    probabilities = models.JSONField(default=dict)

    class Meta:
        ordering = ["id"]

    def __str__(self):
        return f"{self.filename}: {self.predicted_class} ({self.confidence:.2%})"
