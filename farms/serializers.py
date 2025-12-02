from rest_framework import serializers
from django.contrib.auth.models import User
from .models import FarmProfile, FieldPlot, SensorReading, AnomalyEvent, AgentRecommendation


class UserSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ['id', 'username', 'email', 'first_name', 'last_name']
        read_only_fields = ['id']


class FarmProfileSerializer(serializers.ModelSerializer):
    owner_username = serializers.CharField(source='owner.username', read_only=True)
    plot_count = serializers.SerializerMethodField()
    
    class Meta:
        model = FarmProfile
        fields = ['id', 'owner', 'owner_username', 'name', 'location', 'size', 
                  'crop_type', 'plot_count', 'created_at', 'updated_at']
        read_only_fields = ['id', 'owner', 'created_at', 'updated_at']
    
    def get_plot_count(self, obj):
        return obj.plots.count()


class FieldPlotSerializer(serializers.ModelSerializer):
    farm_name = serializers.CharField(source='farm.name', read_only=True)
    
    class Meta:
        model = FieldPlot
        fields = ['id', 'farm', 'farm_name', 'name', 'crop_variety', 'area', 
                  'description', 'created_at', 'updated_at']
        read_only_fields = ['id', 'created_at', 'updated_at']


class SensorReadingSerializer(serializers.ModelSerializer):
    plot_name = serializers.CharField(source='plot.name', read_only=True)
    
    class Meta:
        model = SensorReading
        fields = ['id', 'plot', 'plot_name', 'timestamp', 'sensor_type', 
                  'value', 'source', 'created_at']
        read_only_fields = ['id', 'created_at']
    
    def validate_sensor_type(self, value):
        valid_types = ['moisture', 'temperature', 'humidity']
        if value not in valid_types:
            raise serializers.ValidationError(f"sensor_type must be one of {valid_types}")
        return value
    
    def validate_value(self, value):
        if value < 0:
            raise serializers.ValidationError("Sensor value cannot be negative")
        return value


class AnomalyEventSerializer(serializers.ModelSerializer):
    plot_name = serializers.CharField(source='plot.name', read_only=True)
    
    class Meta:
        model = AnomalyEvent
        fields = ['id', 'plot', 'plot_name', 'timestamp', 'anomaly_type', 
                  'severity', 'model_confidence', 'details', 'resolved', 'created_at']
        read_only_fields = ['id', 'created_at']


class AgentRecommendationSerializer(serializers.ModelSerializer):
    anomaly_details = AnomalyEventSerializer(source='anomaly_event', read_only=True)
    
    class Meta:
        model = AgentRecommendation
        fields = ['id', 'anomaly_event', 'anomaly_details', 'timestamp', 
                  'recommended_action', 'explanation_text', 'confidence', 'implemented']
        read_only_fields = ['id', 'timestamp']