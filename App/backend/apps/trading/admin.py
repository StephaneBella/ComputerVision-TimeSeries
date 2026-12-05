from django.contrib import admin

from .models import ForecastCycle


@admin.register(ForecastCycle)
class ForecastCycleAdmin(admin.ModelAdmin):
    list_display = ["created_at", "ticker", "origin_date", "origin_price", "status", "trigger",
                    "n_realized", "realized_rmse", "realized_mape", "realized_rrmse", "direction_correct"]
    list_filter = ["ticker", "status", "trigger"]
    readonly_fields = [f.name for f in ForecastCycle._meta.fields]
