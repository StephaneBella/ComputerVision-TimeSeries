from django.urls import path

from . import views

app_name = "rice"

urlpatterns = [
    path("predict/", views.RicePredictView.as_view(), name="predict"),
    path("predict/batch/", views.RiceBatchPredictView.as_view(), name="predict-batch"),
    path("models/", views.RiceModelsView.as_view(), name="models"),
    path("varieties/", views.VarietiesView.as_view(), name="varieties"),
    path("inspections/", views.InspectionListView.as_view(), name="inspections"),
    path("inspections/<uuid:pk>/", views.InspectionDetailView.as_view(), name="inspection-detail"),
    path("stats/", views.RiceStatsView.as_view(), name="stats"),
]
