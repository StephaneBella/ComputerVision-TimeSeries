from rest_framework import serializers

from .models import ForecastCycle


class ForecastCycleSerializer(serializers.ModelSerializer):
    status_label = serializers.CharField(source="get_status_display", read_only=True)
    trigger_label = serializers.CharField(source="get_trigger_display", read_only=True)

    class Meta:
        model = ForecastCycle
        fields = ["id", "ticker", "model_name", "lookback", "horizon", "origin_date", "origin_price",
                  "status", "status_label", "trigger", "trigger_label", "created_at", "closed_at",
                  "n_realized", "realized_rmse", "realized_mae", "realized_mape", "naive_rmse",
                  "realized_rrmse", "direction_correct", "predictions"]
