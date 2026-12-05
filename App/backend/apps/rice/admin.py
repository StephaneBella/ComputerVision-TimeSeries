from django.contrib import admin

from .models import GrainPrediction, Inspection


class GrainPredictionInline(admin.TabularInline):
    model = GrainPrediction
    extra = 0
    readonly_fields = ["filename", "predicted_class", "confidence", "low_confidence"]
    exclude = ["probabilities"]
    can_delete = False


@admin.register(Inspection)
class InspectionAdmin(admin.ModelAdmin):
    list_display = ["created_at", "kind", "lot_reference", "supplier", "declared_variety", "dominant_variety",
                    "n_grains", "purity", "verdict", "model_name"]
    list_filter = ["kind", "verdict", "declared_variety", "model_name"]
    search_fields = ["lot_reference", "supplier", "operator"]
    readonly_fields = [f.name for f in Inspection._meta.fields]
    inlines = [GrainPredictionInline]
