import os
import sys
import django
import random
import math
from datetime import datetime, timedelta

# Setup Django
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE_DIR)
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
django.setup()

from farms.models import SensorReading, FieldPlot, AnomalyEvent

# Configuration
NUM_SEQUENCES = 200  # Generate 200 sequences (100 normal, 100 with anomalies)
SEQUENCE_HOURS = 24
PLOTS = [1, 2, 3]  # Use existing plots

# Normal ranges
MOISTURE_BASE = 60
TEMPERATURE_BASE = 24
HUMIDITY_BASE = 60

def generate_normal_sequence(plot_id, start_time):
    """Generate a normal 24-hour sequence with realistic patterns."""
    readings = []
    
    for hour in range(SEQUENCE_HOURS):
        timestamp = start_time + timedelta(hours=hour)
        hour_of_day = timestamp.hour
        
        # Sinusoidal temperature variation (day/night cycle)
        temp = TEMPERATURE_BASE + 4 * math.sin(math.pi * (hour_of_day - 6) / 12)
        temp += random.uniform(-1, 1)  # Small noise
        
        # Moisture: gradual decrease with small fluctuations
        moisture = MOISTURE_BASE - (hour * 0.3) + random.uniform(-2, 2)
        moisture = max(30, min(80, moisture))  # Keep in bounds
        
        # Random irrigation spike (10% chance)
        if random.random() < 0.1:
            moisture += random.uniform(5, 10)
        
        # Humidity: inverse relationship with temperature
        humidity = HUMIDITY_BASE + (TEMPERATURE_BASE - temp) * 1.5
        humidity += random.uniform(-2, 2)
        humidity = max(30, min(85, humidity))
        
        readings.append({
            'timestamp': timestamp,
            'moisture': round(moisture, 2),
            'temperature': round(temp, 2),
            'humidity': round(humidity, 2)
        })
    
    return readings, False  # False = no anomaly

def generate_anomalous_sequence(plot_id, start_time):
    """Generate a sequence with an anomaly."""
    readings = []
    
    # Choose anomaly type
    anomaly_type = random.choice(['moisture_drop', 'temp_spike', 'humidity_drop', 'sensor_failure'])
    anomaly_start_hour = random.randint(8, 20)  # Anomaly starts somewhere in middle
    
    for hour in range(SEQUENCE_HOURS):
        timestamp = start_time + timedelta(hours=hour)
        hour_of_day = timestamp.hour
        
        # Normal pattern
        temp = TEMPERATURE_BASE + 4 * math.sin(math.pi * (hour_of_day - 6) / 12)
        temp += random.uniform(-1, 1)
        
        moisture = MOISTURE_BASE - (hour * 0.3) + random.uniform(-2, 2)
        moisture = max(30, min(80, moisture))
        
        if random.random() < 0.1:
            moisture += random.uniform(5, 10)
        
        humidity = HUMIDITY_BASE + (TEMPERATURE_BASE - temp) * 1.5
        humidity += random.uniform(-2, 2)
        humidity = max(30, min(85, humidity))
        
        # Inject anomaly after anomaly_start_hour
        if hour >= anomaly_start_hour:
            if anomaly_type == 'moisture_drop':
                moisture -= random.uniform(15, 30)
                moisture = max(5, moisture)
            elif anomaly_type == 'temp_spike':
                temp += random.uniform(8, 15)
            elif anomaly_type == 'humidity_drop':
                humidity -= random.uniform(20, 35)
                humidity = max(10, humidity)
            elif anomaly_type == 'sensor_failure':
                # Flatline or erratic readings
                if random.random() < 0.5:
                    moisture = moisture  # flatline
                    temp = temp
                    humidity = humidity
                else:
                    moisture += random.uniform(-20, 20)
                    temp += random.uniform(-10, 10)
                    humidity += random.uniform(-20, 20)
        
        readings.append({
            'timestamp': timestamp,
            'moisture': round(moisture, 2),
            'temperature': round(temp, 2),
            'humidity': round(humidity, 2)
        })
    
    return readings, True  # True = has anomaly

def save_sequence_to_db(plot_id, readings, has_anomaly):
    """Save a sequence of readings to the database."""
    created_count = 0
    
    for reading in readings:
        # Create moisture reading
        SensorReading.objects.create(
            plot_id=plot_id,
            timestamp=reading['timestamp'],
            sensor_type='moisture',
            value=reading['moisture'],
            source='synthetic_generator'
        )
        
        # Create temperature reading
        SensorReading.objects.create(
            plot_id=plot_id,
            timestamp=reading['timestamp'],
            sensor_type='temperature',
            value=reading['temperature'],
            source='synthetic_generator'
        )
        
        # Create humidity reading
        SensorReading.objects.create(
            plot_id=plot_id,
            timestamp=reading['timestamp'],
            sensor_type='humidity',
            value=reading['humidity'],
            source='synthetic_generator'
        )
        
        created_count += 3
    
    # If anomalous, create an anomaly event record
    if has_anomaly:
        anomaly_time = readings[random.randint(12, 23)]['timestamp']  # Mark anomaly in second half
        AnomalyEvent.objects.create(
            plot_id=plot_id,
            timestamp=anomaly_time,
            anomaly_type='synthetic_test',
            severity='medium',
            model_confidence=1.0,
            details={'generated': True, 'source': 'synthetic_generator'}
        )
    
    return created_count

def main():
    print("=" * 70)
    print("SYNTHETIC DATA GENERATOR")
    print("=" * 70)
    print(f"Generating {NUM_SEQUENCES} sequences ({SEQUENCE_HOURS} hours each)")
    print(f"Target: 50% normal, 50% anomalous")
    print("=" * 70)
    
    # Check if plots exist
    available_plots = FieldPlot.objects.filter(id__in=PLOTS)
    if not available_plots.exists():
        print("ERROR: No plots found! Create plots first.")
        return
    
    print(f"Using plots: {[p.id for p in available_plots]}\n")
    
    # Delete old synthetic data
    confirm = input("Delete existing synthetic data? (y/n): ")
    if confirm.lower() == 'y':
        deleted_readings = SensorReading.objects.filter(source='synthetic_generator').delete()
        deleted_anomalies = AnomalyEvent.objects.filter(details__source='synthetic_generator').delete()
        print(f"Deleted {deleted_readings[0]} old readings and {deleted_anomalies[0]} anomaly events\n")
    
    # Generate sequences
    total_readings = 0
    normal_count = 0
    anomaly_count = 0
    
    # Start from 30 days ago to have diverse data
    base_start_time = datetime.now() - timedelta(days=30)
    
    for i in range(NUM_SEQUENCES):
        # Alternate between plots
        plot_id = PLOTS[i % len(PLOTS)]
        
        # Stagger start times (spread across 30 days)
        start_time = base_start_time + timedelta(hours=i * 3.6)  # ~3.6 hours apart
        
        # Generate 50% normal, 50% anomalous
        if i < NUM_SEQUENCES // 2:
            readings, has_anomaly = generate_normal_sequence(plot_id, start_time)
            normal_count += 1
        else:
            readings, has_anomaly = generate_anomalous_sequence(plot_id, start_time)
            anomaly_count += 1
        
        # Save to database
        count = save_sequence_to_db(plot_id, readings, has_anomaly)
        total_readings += count
        
        if (i + 1) % 20 == 0:
            print(f"Progress: {i + 1}/{NUM_SEQUENCES} sequences generated...")
    
    print("\n" + "=" * 70)
    print("GENERATION COMPLETE!")
    print("=" * 70)
    print(f"Total sequences: {NUM_SEQUENCES}")
    print(f"Normal sequences: {normal_count}")
    print(f"Anomalous sequences: {anomaly_count}")
    print(f"Total readings created: {total_readings:,}")
    print(f"Anomaly events created: {anomaly_count}")
    print("\n" + "=" * 70)
    print("NEXT STEPS:")
    print("=" * 70)
    print("1. Run: python train_detector.py")
    print("2. Run: python evaluate_model.py")
    print("3. Expected accuracy: 80%+ with this much data")
    print("=" * 70)

if __name__ == "__main__":
    main()