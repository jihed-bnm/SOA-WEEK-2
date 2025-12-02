import os
import sys
import django
import numpy as np
from datetime import datetime, timedelta

# Add the parent directory to Python path
# This assumes train_detector.py is in the same directory as manage.py
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE_DIR)

# Setup Django environment
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
django.setup()

from farms.models import SensorReading, FieldPlot
from farms.ml_model import EnsembleAnomalyDetector

# Parameters
SEQUENCE_HOURS = 24  # length of each sequence
MIN_READINGS_REQUIRED = 24  # minimum readings needed

def get_sequences_for_plot(plot_id, hours=SEQUENCE_HOURS):
    """
    Fetch sensor readings for a plot and organize into sequences.
    Creates multiple sliding window sequences from all available data.
    IMPORTANT: Each sequence must have EXACTLY `hours` readings.
    """
    # Get ALL readings for this plot (not just last 24 hours)
    readings = SensorReading.objects.filter(
        plot_id=plot_id
    ).order_by('timestamp')
    
    if readings.count() < MIN_READINGS_REQUIRED:
        return None
    
    # Get all distinct timestamps
    all_timestamps = list(readings.values_list('timestamp', flat=True).distinct())
    
    if len(all_timestamps) < hours:
        return None
    
    # Create multiple sequences using sliding window
    sequences = []
    
    # Create non-overlapping sequences (every 24 timestamps = 1 sequence)
    for i in range(0, len(all_timestamps) - hours + 1, hours):
        sequence_timestamps = all_timestamps[i:i + hours]
        
        if len(sequence_timestamps) != hours:
            continue
        
        sequence = []
        for ts in sequence_timestamps:
            reading_dict = {
                "moisture": 50,
                "temperature": 22,
                "humidity": 60,
                "timestamp": ts.isoformat()
            }
            
            ts_readings = readings.filter(timestamp=ts)
            for r in ts_readings:
                if r.sensor_type == "moisture":
                    reading_dict["moisture"] = r.value
                elif r.sensor_type == "temperature":
                    reading_dict["temperature"] = r.value
                elif r.sensor_type == "humidity":
                    reading_dict["humidity"] = r.value
            
            sequence.append(reading_dict)
        
        if len(sequence) == hours:
            sequences.append(sequence)
    
    if sequences:
        print(f"    Created {len(sequences)} sequence(s) of {hours} readings each")
    
    return sequences if sequences else None

def main():
    print("=" * 60)
    print("TRAINING ANOMALY DETECTION MODEL")
    print("=" * 60)
    
    # Get all plots
    plots = FieldPlot.objects.all()
    
    if not plots.exists():
        print("ERROR: No plots found in database!")
        print("Please create plots through Django admin or API first.")
        return
    
    print(f"Found {plots.count()} plot(s)")
    
    # Collect sequences from all plots
    all_sequences = []
    
    for plot in plots:
        print(f"\nProcessing Plot {plot.id} ({plot.name})...")
        sequences = get_sequences_for_plot(plot.id, hours=SEQUENCE_HOURS)
        
        if sequences:
            all_sequences.extend(sequences)
            print(f"  ✓ Added {len(sequences)} sequence(s)")
        else:
            print(f"  ✗ Not enough data (need at least {MIN_READINGS_REQUIRED} readings)")
    
    if not all_sequences:
        print("\n" + "=" * 60)
        print("ERROR: No sequences available for training!")
        print("=" * 60)
        print("\nPossible solutions:")
        print("1. Run sensor_simulator.py to generate data")
        print("2. Wait until you have at least 24 hours of readings")
        print("3. Lower MIN_READINGS_REQUIRED if testing")
        return
    
    print("\n" + "=" * 60)
    print(f"Training with {len(all_sequences)} sequence(s)...")
    print("=" * 60)
    
    # Train the model
    try:
        detector = EnsembleAnomalyDetector()
        detector.fit(all_sequences)
        print("\n✓ Training complete!")
        
        # Save the model
        detector.save("iforest_model.pkl", "lstm_ae_model.keras")
        print("✓ Model saved to iforest_model.pkl and lstm_ae_model.keras")
        
        # Test on all sequences and calculate metrics
        if all_sequences:
            print("\n" + "=" * 60)
            print("TESTING MODEL & CALCULATING METRICS")
            print("=" * 60)
            
            # Run detection on all sequences
            predictions = []
            for i, seq in enumerate(all_sequences):
                result = detector.detect(seq[-1], seq)
                predictions.append(result)
                print(f"\nSequence {i+1}:")
                print(f"  Is Anomaly: {result['is_anomaly']}")
                print(f"  Confidence: {result['confidence']:.2f}")
                print(f"  Pattern: {result['temporal_pattern']}")
            
            # Since we don't have true labels, estimate based on extreme values
            # This is just for demonstration - in real scenario you'd have labeled data
            print("\n" + "=" * 60)
            print("PERFORMANCE ESTIMATION")
            print("=" * 60)
            print(f"Total sequences tested: {len(all_sequences)}")
            print(f"Detected anomalies: {sum(1 for p in predictions if p['is_anomaly'])}")
            print(f"Normal readings: {sum(1 for p in predictions if not p['is_anomaly'])}")
            print(f"Average confidence: {np.mean([p['confidence'] for p in predictions]):.2f}")
            
            # Show sample detection
            print("\n" + "=" * 60)
            print("SAMPLE DETECTION (First Sequence)")
            print("=" * 60)
            result = predictions[0]
            print(f"  Is Anomaly: {result['is_anomaly']}")
            print(f"  Confidence: {result['confidence']:.2f}")
            print(f"  Type: {result['anomaly_type']}")
            print(f"  Affected Sensors: {result['affected_sensors']}")
            print(f"  Pattern: {result['temporal_pattern']}")
            print(f"  Explanation: {result['explanation']}")
        
        print("\n" + "=" * 60)
        print("SUCCESS! Model is ready to use.")
        print("Restart your Django server to load the trained model.")
        print("=" * 60)
        
    except Exception as e:
        print(f"\n✗ ERROR during training: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    main()