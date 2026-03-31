import requests
import time
import random
from datetime import datetime, timedelta

API_BASE_URL = "http://localhost:8000/api"

# Some random products to simulate
PRODUCT_NAMES = ["Laptop Pro", "Wireless Mouse", "Mechanical Keyboard", "Monitor 4K", "Noise-Cancelling Headphones"]

def random_date(start_date=datetime(2023, 1, 1), end_date=datetime(2025, 1, 1)):
    time_between_dates = end_date - start_date
    days_between_dates = time_between_dates.days
    random_number_of_days = random.randrange(days_between_dates)
    return start_date + timedelta(days=random_number_of_days)

def simulate_order():
    # 20% chance to generate an obvious anomaly
    anomaly_roll = random.random()
    
    order_date = random_date()
    
    # Clean Data defaults
    delivery_date = order_date + timedelta(days=random.randint(2, 10))
    quantity = random.randint(1, 5)
    
    if anomaly_roll < 0.1:
        # Anomaly 1: Delivery before order date
        print("----> [Simulating Order Anomaly: Impossible Delivery Date]")
        delivery_date = order_date - timedelta(days=random.randint(1, 10))
    elif anomaly_roll < 0.2:
        # Anomaly 2: Negative quantity
        print("----> [Simulating Order Anomaly: Negative Quantity]")
        quantity = random.randint(-9999, -1)
    
    payload = {
        "user_id": random.randint(1, 4), # Assumes 4 users exist
        "product_id": random.randint(1, 4), # Assumes 4 products exist
        "order_date": order_date.strftime("%Y-%m-%d"),
        "delivery_date": delivery_date.strftime("%Y-%m-%d"),
        "quantity": quantity
    }
    
    print(f"Submitting Order: {payload}")
    try:
        response = requests.post(f"{API_BASE_URL}/orders/", json=payload, timeout=5)
        print(f"Response: {response.status_code} - {response.json().get('message')}")
    except requests.RequestException as e:
        print(f"Failed to submit: {e}")

def simulate_product():
    # 20% chance for Anomaly
    anomaly_roll = random.random()
    
    name = random.choice(PRODUCT_NAMES)
    price = round(random.uniform(10.0, 1500.0), 2)
    stock = random.randint(5, 500)
    is_discounted = random.choice([True, False])
    
    if anomaly_roll < 0.1:
        # Anomaly 1: Negative Price
        print("----> [Simulating Product Anomaly: Negative Price]")
        price = -abs(price)
    elif anomaly_roll < 0.2:
        # Anomaly 2: Discounted boolean is False but price is zero
        print("----> [Simulating Product Anomaly: Zero Price but not discounted]")
        price = 0.0
        is_discounted = False

    payload = {
        "name": name,
        "price": price,
        "stock_quantity": stock,
        "is_discounted": is_discounted
    }

    print(f"Submitting Product: {payload}")
    try:
        response = requests.post(f"{API_BASE_URL}/products/", json=payload, timeout=5)
        print(f"Response: {response.status_code} - {response.json().get('message')}")
    except requests.RequestException as e:
        print(f"Failed to submit: {e}")

if __name__ == "__main__":
    print("🚀 Starting Production Traffic Simulator...")
    print("Press Ctrl+C to stop.\n")
    try:
        while True:
            # Randomly pick between submitting an order or a product
            if random.random() > 0.3:
                simulate_order()
            else:
                simulate_product()
                
            # Random wait between 2 to 8 seconds before next request
            wait_time = random.uniform(2, 8)
            print(f"Waiting {wait_time:.1f} seconds...\n")
            time.sleep(wait_time)
            
    except KeyboardInterrupt:
        print("\n🛑 Stopped Production Traffic Simulator.")
