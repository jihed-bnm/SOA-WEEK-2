from django.urls import path, include
from rest_framework.routers import DefaultRouter
from .views import (
    FarmProfileViewSet, FieldPlotViewSet, SensorReadingViewSet,
    AnomalyEventViewSet, AgentRecommendationViewSet
)

router = DefaultRouter()
router.register(r'farms', FarmProfileViewSet, basename='farm')
router.register(r'plots', FieldPlotViewSet, basename='plot')
router.register(r'sensor-readings', SensorReadingViewSet, basename='sensor-reading')
router.register(r'anomalies', AnomalyEventViewSet, basename='anomaly')
router.register(r'recommendations', AgentRecommendationViewSet, basename='recommendation')

urlpatterns = [
    path('', include(router.urls)),
]