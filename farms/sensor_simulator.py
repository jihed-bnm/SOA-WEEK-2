import time
import random
import requests
from datetime import datetime, timedelta
import math

# CONFIG
API_URL = "http://127.0.0.1:8000/api/sensor-readings/"
AUTH_TOKEN = "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJ0b2tlbl90eXBlIjoiYWNjZXNzIiwiZXhwIjoxNzY0NzA3NjA1LCJpYXQiOjE3NjQ3MDQwMDUsImp0aSI6IjAzZGRjNmIyMTgxMTQwZmU4MWFmNjg2OWIwNmVmNDY5IiwidXNlcl9pZCI6IjEifQ.fiF4xeWVOsXsACbJyiMOdmpyuSXvNAw8AMO6x7Yf9C8"  # Replace with your JWT access token
HEADERS = {
    "Authorization": f"Bearer {AUTH_TOKEN}",
    "Content-Type": "application/json"
}

PLOT_IDS = [1, 2]  # Example plot IDs
FREQUENCY_SECONDS = 60  # Post readings every minute (for faster simulation)
SIMULATION_HOURS = 24  # Full sequence length

# Normal ranges
MOISTURE_BASE = 60
TEMPERATURE_BASE = 24
HUMIDITY_BASE = 60

# Anomaly injection probability
ANOMALY_PROB = 0.05  # 5% chance per reading

def generate_realistic_sequence(plot_id, hours=24):
    """
    Generate realistic 24-hour patterns:
    - Temperature: Higher during day, lower at night (sin wave)
    - Moisture: Gradual decrease, occasional irrigation spikes
    - Humidity: Inverse of temperature
    - Includes occasional anomalies
    Returns: list of dicts
    """
    sequence = []
    now = datetime.now() - timedelta(hours=hours)
    for i in range(hours):
        timestamp = now + timedelta(hours=i)
        hour_of_day = timestamp.hour

        # Temperature: sinusoidal day/night variation
        temperature = TEMPERATURE_BASE + 5 * math.sin(math.pi * hour_of_day / 12)

        # Moisture: gradual decrease + random noise
        moisture = MOISTURE_BASE - 0.5 * i + random.uniform(-2, 2)
        # Irrigation spike
        if random.random() < 0.1:
            moisture += random.uniform(5, 15)

        # Humidity: inverse of temperature + noise
        humidity = HUMIDITY_BASE + (TEMPERATURE_BASE - temperature) + random.uniform(-3, 3)

        # Inject anomalies randomly
        if random.random() < ANOMALY_PROB:
            sensor_to_anomalize = random.choice(["moisture", "temperature", "humidity"])
            if sensor_to_anomalize == "moisture":
                moisture -= random.uniform(10, 30)
                moisture = max(0, moisture)
            elif sensor_to_anomalize == "temperature":
                temperature += random.uniform(5, 15)
            else:
                humidity -= random.uniform(10, 25)
                humidity = max(0, humidity)

        reading = {
            "plot": plot_id,
            "timestamp": timestamp.isoformat(),
            "moisture": round(moisture, 2),
            "temperature": round(temperature, 2),
            "humidity": round(humidity, 2),
            "source": "simulator"
        }
        sequence.append(reading)
    return sequence

def post_reading(reading):
    payload = {
        "plot": reading["plot"],
        "timestamp": reading["timestamp"],
        "sensor_type": "moisture",
        "value": reading["moisture"],
        "source": reading["source"]
    }
    try:
        r = requests.post(API_URL, json=payload, headers=HEADERS)
        if r.status_code != 201:
            print(f"Failed to post moisture: {r.status_code} {r.text}")
        else:
            print(f"Posted moisture: {reading['moisture']} for plot {reading['plot']} at {reading['timestamp']}")
    except Exception as e:
        print(f"Error posting moisture: {e}")

    payload.update({
        "sensor_type": "temperature",
        "value": reading["temperature"]
    })
    try:
        r = requests.post(API_URL, json=payload, headers=HEADERS)
        if r.status_code != 201:
            print(f"Failed to post temperature: {r.status_code} {r.text}")
        else:
            print(f"Posted temperature: {reading['temperature']} for plot {reading['plot']} at {reading['timestamp']}")
    except Exception as e:
        print(f"Error posting temperature: {e}")

    payload.update({
        "sensor_type": "humidity",
        "value": reading["humidity"]
    })
    try:
        r = requests.post(API_URL, json=payload, headers=HEADERS)
        if r.status_code != 201:
            print(f"Failed to post humidity: {r.status_code} {r.text}")
        else:
            print(f"Posted humidity: {reading['humidity']} for plot {reading['plot']} at {reading['timestamp']}")
    except Exception as e:
        print(f"Error posting humidity: {e}")

def run_simulation():
    end_time = datetime.now() + timedelta(hours=SIMULATION_HOURS)
    while datetime.now() < end_time:
        for plot_id in PLOT_IDS:
            sequence = generate_realistic_sequence(plot_id, hours=1)  # generate last 1 hour
            for reading in sequence:
                post_reading(reading)
                time.sleep(FREQUENCY_SECONDS)

if __name__ == "__main__":
    run_simulation()
