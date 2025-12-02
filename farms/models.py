from django.db import models
from django.contrib.auth.models import User
from django.core.validators import MinValueValidator, MaxValueValidator


class FarmProfile(models.Model):
    owner = models.ForeignKey(User, on_delete=models.CASCADE, related_name='farms')
    name = models.CharField(max_length=200)
    location = models.CharField(max_length=300)
    size = models.FloatField(validators=[MinValueValidator(0.0)], help_text="Size in hectares")
    crop_type = models.CharField(max_length=100)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.name} - {self.owner.username}"


class FieldPlot(models.Model):
    farm = models.ForeignKey(FarmProfile, on_delete=models.CASCADE, related_name='plots')
    name = models.CharField(max_length=200)
    crop_variety = models.CharField(max_length=100)
    area = models.FloatField(validators=[MinValueValidator(0.0)], help_text="Area in hectares")
    description = models.TextField(blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['farm', 'name']

    def __str__(self):
        return f"{self.farm.name} - {self.name}"


class SensorReading(models.Model):
    """Sensor data from field plots"""
    SENSOR_TYPES = [
        ('moisture', 'Soil Moisture'),
        ('temperature', 'Air Temperature'),
        ('humidity', 'Ambient Humidity'),
    ]
    
    SOURCE_TYPES = [
        ('simulator', 'Simulator'),
        ('real', 'Real Sensor'),
    ]
    
    plot = models.ForeignKey(FieldPlot, on_delete=models.CASCADE, related_name='sensor_readings')
    timestamp = models.DateTimeField(db_index=True)
    sensor_type = models.CharField(max_length=20, choices=SENSOR_TYPES)
    value = models.FloatField()
    source = models.CharField(max_length=20, choices=SOURCE_TYPES, default='simulator')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-timestamp']
        indexes = [
            models.Index(fields=['plot', 'sensor_type', '-timestamp']),
        ]

    def __str__(self):
        return f"{self.plot.name} - {self.sensor_type} - {self.timestamp}"


class AnomalyEvent(models.Model):
    SEVERITY_CHOICES = [
        ('low', 'Low'),
        ('medium', 'Medium'),
        ('high', 'High'),
        ('critical', 'Critical'),
    ]
    
    ANOMALY_TYPES = [
        ('moisture_drop', 'Moisture Drop'),
        ('moisture_spike', 'Moisture Spike'),
        ('temperature_high', 'High Temperature'),
        ('temperature_low', 'Low Temperature'),
        ('humidity_low', 'Low Humidity'),
        ('humidity_high', 'High Humidity'),
        ('sensor_drift', 'Sensor Drift'),
        ('multiple', 'Multiple Anomalies'),
    ]
    
    plot = models.ForeignKey(FieldPlot, on_delete=models.CASCADE, related_name='anomalies')
    timestamp = models.DateTimeField(db_index=True)
    anomaly_type = models.CharField(max_length=30, choices=ANOMALY_TYPES)
    severity = models.CharField(max_length=10, choices=SEVERITY_CHOICES)
    model_confidence = models.FloatField(
        validators=[MinValueValidator(0.0), MaxValueValidator(1.0)]
    )
    details = models.JSONField(default=dict, blank=True)
    resolved = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-timestamp']

    def __str__(self):
        return f"{self.plot.name} - {self.anomaly_type} - {self.severity}"


class AgentRecommendation(models.Model):
    anomaly_event = models.OneToOneField(
        AnomalyEvent, 
        on_delete=models.CASCADE, 
        related_name='recommendation'
    )
    timestamp = models.DateTimeField(auto_now_add=True)
    recommended_action = models.CharField(max_length=500)
    explanation_text = models.TextField()
    confidence = models.FloatField(
        validators=[MinValueValidator(0.0), MaxValueValidator(1.0)]
    )
    implemented = models.BooleanField(default=False)

    class Meta:
        ordering = ['-timestamp']

    def __str__(self):
        return f"Recommendation for {self.anomaly_event}"