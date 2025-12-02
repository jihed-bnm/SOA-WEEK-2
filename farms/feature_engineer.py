import numpy as np
from datetime import datetime

class TemporalFeatureEngineer:
    def __init__(self, window_size=24):
        self.window_size = window_size

    def transform_sequence(self, sequence):
        """
        sequence: list of dicts [{"moisture":.., "temperature":.., "humidity":.., "timestamp":..}, ...]
        returns: feature vector (~47 features)
        """
        if len(sequence) < self.window_size:
            # pad with last known value if not enough readings
            last = sequence[-1]
            while len(sequence) < self.window_size:
                sequence.append(last)

        # Extract raw arrays
        moisture = np.array([s["moisture"] for s in sequence])
        temperature = np.array([s["temperature"] for s in sequence])
        humidity = np.array([s["humidity"] for s in sequence])
        timestamps = [datetime.fromisoformat(s["timestamp"]) for s in sequence]

        features = []

        # --- Statistical Features ---
        for arr in [moisture, temperature, humidity]:
            features.extend([np.mean(arr), np.std(arr), np.min(arr), np.max(arr)])
            features.extend(np.percentile(arr, [25, 50, 75]))
        
        # --- Temporal Features ---
        hours = np.array([t.hour for t in timestamps])
        features.extend([np.sin(2*np.pi*hours/24).mean(), np.cos(2*np.pi*hours/24).mean()])
        time_deltas = np.diff([t.timestamp() for t in timestamps])
        features.append(np.mean(time_deltas))
        features.append(np.min(time_deltas))
        features.append(np.max(time_deltas))
        day_night_flag = np.mean([(h >= 6 and h <= 18) for h in hours])
        features.append(day_night_flag)

        # --- Change/Rate Features ---
        for arr in [moisture, temperature, humidity]:
            diffs = np.diff(arr)
            features.extend([np.mean(diffs), np.std(diffs), np.min(diffs), np.max(diffs)])
            # acceleration
            acc = np.diff(diffs)
            features.extend([np.mean(acc), np.std(acc)])

        # --- Correlation Features ---
        features.append(np.corrcoef(moisture, temperature)[0,1])
        features.append(np.corrcoef(temperature, humidity)[0,1])
        features.append(np.corrcoef(moisture, humidity)[0,1])

        # --- Pattern Features ---
        features.append(np.sum(np.abs(np.diff(moisture)) > 15))  # spike count
        features.append(np.sum(np.abs(np.diff(temperature)) > 7))
        features.append(np.sum(np.abs(np.diff(humidity)) > 15))
        # drift: last - first
        features.append(moisture[-1] - moisture[0])
        features.append(temperature[-1] - temperature[0])
        features.append(humidity[-1] - humidity[0])
        # flatline detection
        features.append(np.sum(moisture == moisture[0]))
        features.append(np.sum(temperature == temperature[0]))
        features.append(np.sum(humidity == humidity[0]))

        return np.array(features)
