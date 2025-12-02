from rest_framework import viewsets, status
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from datetime import datetime, timedelta
from .models import FarmProfile, FieldPlot, SensorReading, AnomalyEvent, AgentRecommendation
from .serializers import (
    FarmProfileSerializer, FieldPlotSerializer, SensorReadingSerializer,
    AnomalyEventSerializer, AgentRecommendationSerializer
)

# Try to load ML model, but don't crash if it doesn't exist yet
try:
    from .ml_model import load_model
    model = load_model()
    ML_AVAILABLE = True
except Exception as e:
    print(f"ML model not available: {e}")
    ML_AVAILABLE = False
    model = None


def get_recent_sequence(plot_id, hours=24):
    """
    Fetch recent sensor readings for a plot to create a sequence.
    Returns a list of dicts with moisture, temperature, humidity, timestamp.
    """
    end_time = datetime.now()
    start_time = end_time - timedelta(hours=hours)
    
    # Get all readings in time range
    readings = SensorReading.objects.filter(
        plot_id=plot_id,
        timestamp__range=(start_time, end_time)
    ).order_by('timestamp')
    
    if readings.count() < hours:
        return None  # Not enough data
    
    # Group by timestamp to get moisture, temp, humidity together
    sequence = []
    timestamps = readings.values_list('timestamp', flat=True).distinct()
    
    for ts in timestamps:
        reading_dict = {
            "moisture": 50,  # defaults
            "temperature": 22,
            "humidity": 60,
            "timestamp": ts.isoformat()
        }
        
        # Get readings for this timestamp
        ts_readings = readings.filter(timestamp=ts)
        for r in ts_readings:
            if r.sensor_type == "moisture":
                reading_dict["moisture"] = r.value
            elif r.sensor_type == "temperature":
                reading_dict["temperature"] = r.value
            elif r.sensor_type == "humidity":
                reading_dict["humidity"] = r.value
        
        sequence.append(reading_dict)
    
    return sequence if len(sequence) >= hours else None


def detect_anomaly_simple(reading):
    """
    Simple rule-based anomaly detection as fallback.
    Returns dict with anomaly flag and score.
    """
    anomaly = False
    score = 0.0
    
    # Simple thresholds
    if reading.get("moisture", 50) < 30:  # Very low moisture
        anomaly = True
        score = 0.8
    elif reading.get("temperature", 22) > 35:  # Very high temp
        anomaly = True
        score = 0.7
    elif reading.get("humidity", 60) < 20:  # Very low humidity
        anomaly = True
        score = 0.6
    
    return {"anomaly": anomaly, "score": score}


class FarmProfileViewSet(viewsets.ModelViewSet):
    queryset = FarmProfile.objects.all()
    serializer_class = FarmProfileSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        if self.request.user.is_staff:
            return FarmProfile.objects.all()
        return FarmProfile.objects.filter(owner=self.request.user)

    def perform_create(self, serializer):
        serializer.save(owner=self.request.user)


class FieldPlotViewSet(viewsets.ModelViewSet):
    queryset = FieldPlot.objects.all()
    serializer_class = FieldPlotSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        queryset = FieldPlot.objects.all()
        farm_id = self.request.query_params.get("farm", None)
        if farm_id:
            queryset = queryset.filter(farm_id=farm_id)
        if not self.request.user.is_staff:
            queryset = queryset.filter(farm__owner=self.request.user)
        return queryset


class SensorReadingViewSet(viewsets.ModelViewSet):
    queryset = SensorReading.objects.all()
    serializer_class = SensorReadingSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        queryset = SensorReading.objects.all()
        plot_id = self.request.query_params.get("plot", None)
        if plot_id:
            queryset = queryset.filter(plot_id=plot_id)
        sensor_type = self.request.query_params.get("sensor_type", None)
        if sensor_type:
            queryset = queryset.filter(sensor_type=sensor_type)
        start_date = self.request.query_params.get("start_date", None)
        end_date = self.request.query_params.get("end_date", None)
        if start_date:
            queryset = queryset.filter(timestamp__gte=start_date)
        if end_date:
            queryset = queryset.filter(timestamp__lte=end_date)
        if not self.request.user.is_staff:
            queryset = queryset.filter(plot__farm__owner=self.request.user)
        return queryset

    def perform_create(self, serializer):
        # Save the new reading
        instance = serializer.save()

        # Try to detect anomalies using ML model if available
        try:
            if ML_AVAILABLE and model:
                # Get historical sequence for this plot
                sequence = get_recent_sequence(instance.plot.id, hours=24)
                
                if sequence:
                    # Prepare current reading
                    current_reading = {
                        "moisture": instance.value if instance.sensor_type == "moisture" else 50,
                        "temperature": instance.value if instance.sensor_type == "temperature" else 22,
                        "humidity": instance.value if instance.sensor_type == "humidity" else 60,
                        "timestamp": instance.timestamp.isoformat()
                    }
                    
                    # Detect anomaly using ML model
                    result = model.detect(current_reading, sequence)
                    
                    if result.get("is_anomaly", False):
                        # Map sensor type to anomaly type
                        anomaly_type_map = {
                            "moisture": "moisture_drop",
                            "temperature": "temperature_high",
                            "humidity": "humidity_low"
                        }
                        
                        AnomalyEvent.objects.create(
                            plot=instance.plot,
                            timestamp=instance.timestamp,
                            anomaly_type=anomaly_type_map.get(instance.sensor_type, "multiple"),
                            severity="medium",
                            model_confidence=float(result.get("confidence", 0.5)),
                            details={
                                "sensor_value": instance.value,
                                "explanation": result.get("explanation", ""),
                                "affected_sensors": result.get("affected_sensors", []),
                                "temporal_pattern": result.get("temporal_pattern", ""),
                                "recommendation": result.get("recommendation", "")
                            }
                        )
                else:
                    # Not enough data yet, use simple detection
                    reading_dict = {
                        "moisture": instance.value if instance.sensor_type == "moisture" else 50,
                        "temperature": instance.value if instance.sensor_type == "temperature" else 22,
                        "humidity": instance.value if instance.sensor_type == "humidity" else 60
                    }
                    result = detect_anomaly_simple(reading_dict)
                    
                    if result["anomaly"]:
                        anomaly_type_map = {
                            "moisture": "moisture_drop",
                            "temperature": "temperature_high",
                            "humidity": "humidity_low"
                        }
                        AnomalyEvent.objects.create(
                            plot=instance.plot,
                            timestamp=instance.timestamp,
                            anomaly_type=anomaly_type_map.get(instance.sensor_type, "multiple"),
                            severity="medium",
                            model_confidence=float(result["score"]),
                            details={"sensor_value": instance.value, "method": "simple_threshold"}
                        )
            else:
                # ML not available, use simple detection
                reading_dict = {
                    "moisture": instance.value if instance.sensor_type == "moisture" else 50,
                    "temperature": instance.value if instance.sensor_type == "temperature" else 22,
                    "humidity": instance.value if instance.sensor_type == "humidity" else 60
                }
                result = detect_anomaly_simple(reading_dict)
                
                if result["anomaly"]:
                    anomaly_type_map = {
                        "moisture": "moisture_drop",
                        "temperature": "temperature_high",
                        "humidity": "humidity_low"
                    }
                    AnomalyEvent.objects.create(
                        plot=instance.plot,
                        timestamp=instance.timestamp,
                        anomaly_type=anomaly_type_map.get(instance.sensor_type, "multiple"),
                        severity="medium",
                        model_confidence=float(result["score"]),
                        details={"sensor_value": instance.value, "method": "simple_threshold"}
                    )
        except Exception as e:
            # Log error but don't crash the API
            print(f"Error detecting anomaly: {e}")


class AnomalyEventViewSet(viewsets.ModelViewSet):
    queryset = AnomalyEvent.objects.all()
    serializer_class = AnomalyEventSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        queryset = AnomalyEvent.objects.all()
        plot_id = self.request.query_params.get("plot", None)
        if plot_id:
            queryset = queryset.filter(plot_id=plot_id)
        resolved = self.request.query_params.get("resolved", None)
        if resolved is not None:
            queryset = queryset.filter(resolved=resolved.lower() == "true")
        if not self.request.user.is_staff:
            queryset = queryset.filter(plot__farm__owner=self.request.user)
        return queryset

    @action(detail=True, methods=["post"])
    def resolve(self, request, pk=None):
        anomaly = self.get_object()
        anomaly.resolved = True
        anomaly.save()
        serializer = self.get_serializer(anomaly)
        return Response(serializer.data)


class AgentRecommendationViewSet(viewsets.ModelViewSet):
    queryset = AgentRecommendation.objects.all()
    serializer_class = AgentRecommendationSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        queryset = AgentRecommendation.objects.all()
        implemented = self.request.query_params.get("implemented", None)
        if implemented is not None:
            queryset = queryset.filter(implemented=implemented.lower() == "true")
        if not self.request.user.is_staff:
            queryset = queryset.filter(anomaly_event__plot__farm__owner=self.request.user)
        return queryset

    @action(detail=True, methods=["post"])
    def mark_implemented(self, request, pk=None):
        recommendation = self.get_object()
        recommendation.implemented = True
        recommendation.save()
        serializer = self.get_serializer(recommendation)
        return Response(serializer.data)