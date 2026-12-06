from django.urls import path

from . import views

app_name = "trading"

urlpatterns = [
    path("nvda/forecast/", views.NvdaForecastView.as_view(), name="nvda-forecast"),
    path("nvda/forecast/refresh/", views.NvdaForecastRefreshView.as_view(), name="nvda-forecast-refresh"),
    path("nvda/actuals/refresh/", views.NvdaActualsRefreshView.as_view(), name="nvda-actuals-refresh"),
    path("nvda/cycles/", views.ForecastCycleListView.as_view(), name="nvda-cycles"),
]
