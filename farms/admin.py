from django.contrib import admin
from .models import FarmProfile, FieldPlot, SensorReading, AnomalyEvent, AgentRecommendation


@admin.register(FarmProfile)
class FarmProfileAdmin(admin.ModelAdmin):
    list_display = ['name', 'owner', 'location', 'crop_type', 'size', 'created_at']
    list_filter = ['crop_type', 'created_at']
    search_fields = ['name', 'location', 'owner__username']
    readonly_fields = ['created_at', 'updated_at']


@admin.register(FieldPlot)
class FieldPlotAdmin(admin.ModelAdmin):
    list_display = ['name', 'farm', 'crop_variety', 'area', 'created_at']
    list_filter = ['farm', 'crop_variety', 'created_at']
    search_fields = ['name', 'farm__name', 'crop_variety']
    readonly_fields = ['created_at', 'updated_at']


@admin.register(SensorReading)
class SensorReadingAdmin(admin.ModelAdmin):
    list_display = ['plot', 'sensor_type', 'value', 'timestamp', 'source']
    list_filter = ['sensor_type', 'source', 'timestamp']
    search_fields = ['plot__name']
    date_hierarchy = 'timestamp'


@admin.register(AnomalyEvent)
class AnomalyEventAdmin(admin.ModelAdmin):
    list_display = ['plot', 'anomaly_type', 'severity', 'timestamp', 'resolved']
    list_filter = ['anomaly_type', 'severity', 'resolved']
    search_fields = ['plot__name']
    actions = ['mark_as_resolved']
    
    def mark_as_resolved(self, request, queryset):
        queryset.update(resolved=True)


@admin.register(AgentRecommendation)
class AgentRecommendationAdmin(admin.ModelAdmin):
    list_display = ['get_plot', 'recommended_action', 'confidence', 'implemented']
    list_filter = ['implemented', 'timestamp']
    
    def get_plot(self, obj):
        return obj.anomaly_event.plot.name
    get_plot.short_description = 'Plot'