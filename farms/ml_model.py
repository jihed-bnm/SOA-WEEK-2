import numpy as np
import joblib
from sklearn.ensemble import IsolationForest
from .feature_engineer import TemporalFeatureEngineer
import os

# Check if TensorFlow is available
try:
    from tensorflow.keras import layers, models
    from tensorflow.keras.models import load_model as keras_load_model  # noqa: F401
    TENSORFLOW_AVAILABLE = True
except ImportError:
    TENSORFLOW_AVAILABLE = False
    print("TensorFlow not available. LSTM features disabled.")

# ---------- Isolation Forest Wrapper ----------
class EnhancedIsolationForest:
    def __init__(self):
        self.model = IsolationForest(contamination=0.05, random_state=42)
        self.feature_engineer = TemporalFeatureEngineer()

    def fit(self, sequences):
        X = np.array([self.feature_engineer.transform_sequence(seq) for seq in sequences])
        self.model.fit(X)

    def predict(self, sequence):
        features = self.feature_engineer.transform_sequence(sequence).reshape(1, -1)
        return self.model.predict(features)[0] == -1  # True if anomaly

    def save(self, path="iforest_model.pkl"):
        joblib.dump(self.model, path)

    def load(self, path="iforest_model.pkl"):
        if os.path.exists(path):
            self.model = joblib.load(path)
            return True
        return False

# ---------- LSTM Autoencoder ----------
if TENSORFLOW_AVAILABLE:
    class LSTMAutoencoder:
        def __init__(self, sequence_length=24, feature_count=3, latent_dim=16):
            self.sequence_length = sequence_length
            self.feature_count = feature_count
            self.latent_dim = latent_dim
            self.model = None

        def build_model(self):
            inputs = layers.Input(shape=(self.sequence_length, self.feature_count))
            encoded = layers.LSTM(self.latent_dim, activation='relu', return_sequences=False)(inputs)
            decoded = layers.RepeatVector(self.sequence_length)(encoded)
            decoded = layers.LSTM(self.feature_count, activation='linear', return_sequences=True)(decoded)
            autoencoder = models.Model(inputs, decoded)
            autoencoder.compile(optimizer='adam', loss='mse')
            self.model = autoencoder
            return self.model

        def train(self, sequences, epochs=50, batch_size=32):
            if self.model is None:
                self.build_model()
            self.model.fit(sequences, sequences, epochs=epochs, batch_size=batch_size, verbose=1)

        def predict(self, sequence):
            seq_array = np.array(sequence)[np.newaxis, ...]
            reconstructed = self.model.predict(seq_array, verbose=0)
            mse = np.mean((seq_array - reconstructed) ** 2)
            return mse

        def save(self, path="lstm_ae_model.keras"):
            if self.model:
                # Use new Keras format instead of HDF5
                self.model.save(path)

        def load(self, path="lstm_ae_model.keras"):
            if os.path.exists(path):
                try:
                    self.model = keras_load_model(path)
                    return True
                except Exception as e:
                    print(f"Warning: Could not load LSTM model: {e}")
                    # Try old .h5 format as fallback
                    old_path = path.replace('.keras', '.h5')
                    if os.path.exists(old_path):
                        try:
                            self.model = keras_load_model(old_path)
                            print(f"Loaded model from old format: {old_path}")
                            return True
                        except:
                            pass
                    return False
            return False
else:
    # Dummy class if TensorFlow not available
    class LSTMAutoencoder:
        def __init__(self, *args, **kwargs):
            self.model = None
        def train(self, *args, **kwargs):
            pass
        def predict(self, sequence):
            return 0.0
        def save(self, *args, **kwargs):
            pass
        def load(self, *args, **kwargs):
            return False

# ---------- Ensemble Detector ----------
class EnsembleAnomalyDetector:
    def __init__(self):
        self.iforest = EnhancedIsolationForest()
        self.lstm_ae = LSTMAutoencoder() if TENSORFLOW_AVAILABLE else None
        self.feature_engineer = TemporalFeatureEngineer()
        self.use_lstm = TENSORFLOW_AVAILABLE

    def fit(self, sequences):
        # Fit Isolation Forest
        self.iforest.fit(sequences)
        
        # Prepare sequences for LSTM if available
        if self.use_lstm and self.lstm_ae:
            try:
                # Ensure all sequences have same length
                seq_lengths = [len(seq) for seq in sequences]
                print(f"Sequence lengths: {seq_lengths}")
                
                if len(set(seq_lengths)) > 1:
                    print("Warning: Sequences have different lengths. Using only sequences of length 24.")
                    sequences = [seq for seq in sequences if len(seq) == 24]
                
                if sequences:
                    X = np.array([[[r['moisture'], r['temperature'], r['humidity']] for r in seq] for seq in sequences])
                    print(f"Training LSTM with data shape: {X.shape}")
                    self.lstm_ae.train(X, epochs=50, batch_size=min(32, len(sequences)))
                else:
                    print("Warning: No valid sequences for LSTM training")
            except Exception as e:
                print(f"Error preparing LSTM data: {e}")
                import traceback
                traceback.print_exc()

    def detect(self, current_reading, historical_sequence):
        """
        Detect anomaly in current reading given historical context.
        
        Args:
            current_reading: dict with moisture, temperature, humidity, timestamp
            historical_sequence: list of dicts with same structure
            
        Returns:
            dict with detection results
        """
        # Isolation Forest
        iforest_flag = self.iforest.predict(historical_sequence)

        # LSTM Autoencoder (if available)
        lstm_error = 0.0
        lstm_flag = False
        
        if self.use_lstm and self.lstm_ae and self.lstm_ae.model:
            try:
                seq_array = np.array([[r['moisture'], r['temperature'], r['humidity']] for r in historical_sequence])
                lstm_error = self.lstm_ae.predict(seq_array)
                # Use median threshold - sequences with high reconstruction error are anomalies
                lstm_flag = lstm_error > 1800  # Adjusted based on data
            except Exception as e:
                print(f"LSTM prediction error: {e}")
                lstm_flag = False

        # Flag as anomaly if EITHER method detects it (OR logic - more sensitive)
        is_anomaly = iforest_flag or lstm_flag
        
        # Calculate confidence
        if lstm_error > 0:
            confidence = min(1.0, lstm_error / 3000)
        else:
            confidence = 0.8 if iforest_flag else 0.1

        # Determine affected sensors
        affected_sensors = []
        if is_anomaly:
            if current_reading.get('moisture', 50) < 35 or current_reading.get('moisture', 50) > 75:
                affected_sensors.append('moisture')
            if current_reading.get('temperature', 22) > 28 or current_reading.get('temperature', 22) < 18:
                affected_sensors.append('temperature')
            if current_reading.get('humidity', 60) < 35 or current_reading.get('humidity', 60) > 80:
                affected_sensors.append('humidity')

        return {
            "is_anomaly": is_anomaly,
            "confidence": confidence,
            "anomaly_type": "sensor_failure" if is_anomaly else "normal",
            "affected_sensors": affected_sensors if affected_sensors else ["multiple"],
            "temporal_pattern": "sudden_drop" if lstm_flag else "statistical_outlier" if iforest_flag else "none",
            "explanation": f"LSTM error: {lstm_error:.2f}, IForest: {'Yes' if iforest_flag else 'No'}" if is_anomaly else "Normal pattern",
            "recommendation": "Check sensors and irrigation system" if is_anomaly else "None",
            "timestamp": current_reading.get("timestamp", "")
        }

    def save(self, iforest_path="iforest_model.pkl", lstm_path="lstm_ae_model.keras"):
        self.iforest.save(iforest_path)
        if self.use_lstm and self.lstm_ae:
            self.lstm_ae.save(lstm_path)

    def load(self, iforest_path="iforest_model.pkl", lstm_path="lstm_ae_model.keras"):
        iforest_loaded = self.iforest.load(iforest_path)
        lstm_loaded = False
        if self.use_lstm and self.lstm_ae:
            lstm_loaded = self.lstm_ae.load(lstm_path)
        return iforest_loaded or lstm_loaded

# ---------- Helper function ----------
def load_model(iforest_path="iforest_model.pkl", lstm_path="lstm_ae_model.keras"):
    """
    Load pre-trained model or return a new untrained one.
    """
    detector = EnsembleAnomalyDetector()
    
    # Try to load existing models
    loaded = detector.load(iforest_path, lstm_path)
    
    if not loaded:
        print("Warning: No pre-trained models found. Using untrained detector.")
        print("Run train_detector.py to train the model first.")
    
    return detector