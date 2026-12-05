"""
Un `ForecastCycle` = une prévision de 20 jours de bourse émise à une date d'origine.
Il reste ACTIF tant que les 20 cours réels correspondants ne sont pas tous connus ;
il est ensuite CLÔTURÉ (avec ses erreurs réalisées) et remplacé par un nouveau cycle.
"""
from django.db import models


class ForecastCycle(models.Model):
    class Status(models.TextChoices):
        ACTIVE = "ACTIVE", "Actif"
        CLOSED = "CLOSED", "Clôturé"

    class Trigger(models.TextChoices):
        AUTO = "auto", "Automatique (cycle expiré)"
        MANUAL = "manual", "Manuel (forcé)"
        SCHEDULED = "scheduled", "Tâche planifiée"

    ticker = models.CharField(max_length=12, db_index=True)
    model_name = models.CharField(max_length=32)
    lookback = models.PositiveSmallIntegerField()
    horizon = models.PositiveSmallIntegerField()

    origin_date = models.DateField(help_text="Dernier jour de bourse réel utilisé comme contexte.")
    origin_price = models.FloatField()
    predictions = models.JSONField(help_text="[{step, date, price}, …]")

    status = models.CharField(max_length=8, choices=Status.choices, default=Status.ACTIVE, db_index=True)
    trigger = models.CharField(max_length=10, choices=Trigger.choices, default=Trigger.AUTO)
    created_at = models.DateTimeField(auto_now_add=True)
    closed_at = models.DateTimeField(null=True, blank=True)

    # Performance réalisée (renseignée à la clôture)
    n_realized = models.PositiveSmallIntegerField(default=0)
    realized_rmse = models.FloatField(null=True, blank=True)
    realized_mae = models.FloatField(null=True, blank=True)
    realized_mape = models.FloatField(null=True, blank=True)
    naive_rmse = models.FloatField(null=True, blank=True)
    realized_rrmse = models.FloatField(null=True, blank=True)
    direction_correct = models.BooleanField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.ticker} {self.origin_date} ({self.get_status_display()})"
