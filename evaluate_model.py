import os
import sys
import django
import numpy as np
from datetime import datetime, timedelta
from sklearn.metrics import accuracy_score, precision_score, recall_score, f1_score, confusion_matrix

# Add the parent directory to Python path
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE_DIR)

# Setup Django environment
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
django.setup()

from farms.models import SensorReading, FieldPlot, AnomalyEvent
from farms.ml_model import load_model

SEQUENCE_HOURS = 24

def get_sequences_with_labels(plot_id, hours=SEQUENCE_HOURS, days_back=30):
    """
    Get sequences and determine if they contain anomalies based on AnomalyEvent records.
    Looks back `days_back` days to find all available data.
    """
    end_time = datetime.now()
    start_time = end_time - timedelta(days=days_back)
    
    readings = SensorReading.objects.filter(
        plot_id=plot_id,
        timestamp__gte=start_time
    ).order_by('timestamp')
    
    if readings.count() < hours:
        return [], []
    
    # Group into sequences of `hours` length
    sequences = []
    labels = []
    
    timestamps = list(readings.values_list('timestamp', flat=True).distinct())
    
    # Create sliding windows of sequences
    for i in range(0, len(timestamps) - hours, hours):
        sequence_timestamps = timestamps[i:i+hours]
        
        if len(sequence_timestamps) < hours:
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
            
            # Check for anomalies in this time range
            seq_start = sequence_timestamps[0]
            seq_end = sequence_timestamps[-1]
            anomalies = AnomalyEvent.objects.filter(
                plot_id=plot_id,
                timestamp__range=(seq_start, seq_end)
            ).count()
            
            labels.append(1 if anomalies > 0 else 0)
    
    return sequences, labels

def main():
    print("=" * 60)
    print("MODEL EVALUATION WITH METRICS")
    print("=" * 60)
    
    # Load trained model
    try:
        model = load_model()
        print("✓ Model loaded successfully\n")
    except Exception as e:
        print(f"✗ Failed to load model: {e}")
        return
    
    # Collect sequences and labels from ALL available data
    plots = FieldPlot.objects.all()
    
    if not plots.exists():
        print("✗ No plots found in database!")
        return
    
    print(f"Found {plots.count()} plot(s): {[f'ID={p.id} ({p.name})' for p in plots]}\n")
    
    sequences = []
    labels = []
    
    for plot in plots:
        seqs, lbls = get_sequences_with_labels(plot.id)
        if seqs:
            sequences.extend(seqs)
            labels.extend(lbls)
            print(f"Plot {plot.id} ({plot.name}): {len(seqs)} sequences loaded")
        else:
            print(f"Plot {plot.id} ({plot.name}): No sequences found")
    
    if not sequences:
        print("\n✗ No sequences available for evaluation")
        return
    
    print(f"\n{'='*60}")
    print(f"Total sequences: {len(sequences)}")
    print(f"Anomalies: {sum(labels)}")
    print(f"Normal: {len(labels) - sum(labels)}")
    print(f"{'='*60}")
    
    # Run predictions
    print("\n" + "=" * 60)
    print("RUNNING PREDICTIONS...")
    print("=" * 60)
    
    predictions = []
    for i, seq in enumerate(sequences):
        result = model.detect(seq[-1], seq)
        pred = 1 if result['is_anomaly'] else 0
        predictions.append(pred)
        print(f"Sequence {i+1}: Predicted={pred}, Actual={labels[i]}, Confidence={result['confidence']:.2f}")
    
    # Calculate metrics
    print("\n" + "=" * 60)
    print("PERFORMANCE METRICS")
    print("=" * 60)
    
    accuracy = accuracy_score(labels, predictions)
    precision = precision_score(labels, predictions, zero_division=0)
    recall = recall_score(labels, predictions, zero_division=0)
    f1 = f1_score(labels, predictions, zero_division=0)
    
    print(f"\nAccuracy:  {accuracy:.4f} ({accuracy*100:.2f}%)")
    print(f"Precision: {precision:.4f} ({precision*100:.2f}%)")
    print(f"Recall:    {recall:.4f} ({recall*100:.2f}%)")
    print(f"F1 Score:  {f1:.4f} ({f1*100:.2f}%)")
    
    # Confusion Matrix
    try:
        cm = confusion_matrix(labels, predictions, labels=[0, 1])
        print("\nConfusion Matrix:")
        print("                Predicted")
        print("              Normal  Anomaly")
        print(f"Actual Normal    {cm[0][0]:3d}     {cm[0][1]:3d}")
        print(f"       Anomaly   {cm[1][0]:3d}     {cm[1][1]:3d}")
    except Exception as e:
        print(f"\nConfusion Matrix: Could not display (only one class in data)")
        print(f"  True Positives: {sum(1 for i in range(len(labels)) if labels[i] == 1 and predictions[i] == 1)}")
        print(f"  True Negatives: {sum(1 for i in range(len(labels)) if labels[i] == 0 and predictions[i] == 0)}")
        print(f"  False Positives: {sum(1 for i in range(len(labels)) if labels[i] == 0 and predictions[i] == 1)}")
        print(f"  False Negatives: {sum(1 for i in range(len(labels)) if labels[i] == 1 and predictions[i] == 0)}")
    
    # Interpretation
    print("\n" + "=" * 60)
    print("INTERPRETATION")
    print("=" * 60)
    if accuracy < 0.6:
        print("⚠ Model performance is POOR. More training data needed!")
    elif accuracy < 0.8:
        print("⚠ Model performance is FAIR. Could use more training data.")
    else:
        print("✓ Model performance is GOOD!")
    
    print("\nRecommendations:")
    print(f"- Current training sequences: {len(sequences)}")
    print(f"- Recommended: At least 100+ sequences for good performance")
    print(f"- Run simulator for several days to collect more data")

if __name__ == "__main__":
    main()