from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
import psycopg2
import os
import json
from dotenv import load_dotenv
from typing import Optional
from confluent_kafka import Producer

load_dotenv()

DB_HOST = os.getenv("POSTGRES_HOST", "localhost")
DB_PORT = os.getenv("POSTGRES_PORT", "5432")
DB_USER = os.getenv("POSTGRES_USER", "postgres")
DB_PASS = os.getenv("POSTGRES_PASSWORD", "postgres")
DB_NAME = os.getenv("POSTGRES_DB", "auditor")

KAFKA_BROKER = os.getenv("KAFKA_BROKER", "localhost:9092")
KAFKA_TOPIC = "data-auditor-events"

app = FastAPI(title="Agentic Data-Quality Auditor API", description="FDSE Real-Time Data ingestion with Kafka")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

def get_db_connection():
    return psycopg2.connect(
        host=DB_HOST,
        port=DB_PORT,
        user=DB_USER,
        password=DB_PASS,
        database=DB_NAME
    )

# --- Kafka Producer Setup ---
producer_conf = {'bootstrap.servers': KAFKA_BROKER}
kafka_producer = Producer(producer_conf)

def delivery_report(err, msg):
    if err is not None:
        print(f"Message delivery failed: {err}")
    else:
        print(f"Message delivered to {msg.topic()} at offset {msg.offset()}")

# --- Models ---
class NewOrder(BaseModel):
    user_id: int
    product_id: int
    order_date: str
    delivery_date: Optional[str] = None
    quantity: int

class NewProduct(BaseModel):
    name: str
    price: float
    stock_quantity: int
    is_discounted: bool

# --- Routes ---

@app.post("/api/orders/")
async def create_order(order: NewOrder):
    try:
        conn = get_db_connection()
        conn.autocommit = True
        with conn.cursor() as cursor:
            cursor.execute(
                "INSERT INTO orders (user_id, product_id, order_date, delivery_date, quantity) VALUES (%s, %s, %s, %s, %s) RETURNING id;",
                (order.user_id, order.product_id, order.order_date, order.delivery_date, order.quantity)
            )
            new_id = cursor.fetchone()[0]
        conn.close()

        # PUBLISH TO KAFKA
        payload = json.dumps({"table": "orders", "row_id": new_id})
        kafka_producer.produce(KAFKA_TOPIC, payload.encode('utf-8'), callback=delivery_report)
        kafka_producer.poll(0)

        return {
            "status": "success", 
            "message": f"Order {new_id} created successfully. Kafka event pushed for auditing."
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/api/products/")
async def create_product(product: NewProduct):
    try:
        conn = get_db_connection()
        conn.autocommit = True
        with conn.cursor() as cursor:
            cursor.execute(
                "INSERT INTO products (name, price, stock_quantity, is_discounted) VALUES (%s, %s, %s, %s) RETURNING id;",
                (product.name, product.price, product.stock_quantity, product.is_discounted)
            )
            new_id = cursor.fetchone()[0]
        conn.close()

        # PUBLISH TO KAFKA
        payload = json.dumps({"table": "products", "row_id": new_id})
        kafka_producer.produce(KAFKA_TOPIC, payload.encode('utf-8'), callback=delivery_report)
        kafka_producer.poll(0)

        return {
            "status": "success", 
            "message": f"Product {new_id} created successfully. Kafka event pushed for auditing."
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/api/alerts/")
async def get_alerts():
    try:
        conn = get_db_connection()
        with conn.cursor() as cursor:
            cursor.execute("SELECT id, table_name, row_id, anomaly_description, classification, is_resolved, created_at FROM alerts WHERE is_cleared = FALSE ORDER BY created_at DESC;")
            columns = [desc[0] for desc in cursor.description]
            alerts = [dict(zip(columns, row)) for row in cursor.fetchall()]
        conn.close()
        return {"alerts": alerts}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.put("/api/alerts/{alert_id}/resolve")
async def resolve_alert(alert_id: int):
    try:
        conn = get_db_connection()
        conn.autocommit = True
        with conn.cursor() as cursor:
            # Resolving now forces a clear simultaneously as per user request
            cursor.execute("UPDATE alerts SET is_resolved = TRUE, is_cleared = TRUE WHERE id = %s RETURNING is_resolved;", (alert_id,))
            res = cursor.fetchone()
            if not res:
                raise HTTPException(status_code=404, detail="Alert not found")
            is_resolved = res[0]
        conn.close()
        return {"status": "success", "is_resolved": is_resolved}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.put("/api/alerts/category/resolve_all")
async def resolve_all_category(payload: dict):
    category = payload.get("category")
    if not category:
        raise HTTPException(status_code=400, detail="Missing category")
    try:
        conn = get_db_connection()
        conn.autocommit = True
        with conn.cursor() as cursor:
            if category == "Pending Classification":
                cursor.execute("UPDATE alerts SET is_resolved = TRUE, is_cleared = TRUE WHERE classification IS NULL AND is_cleared = FALSE RETURNING id;")
            else:
                cursor.execute("UPDATE alerts SET is_resolved = TRUE, is_cleared = TRUE WHERE classification = %s AND is_cleared = FALSE RETURNING id;", (category,))
            cleared_ids = [row[0] for row in cursor.fetchall()]
        conn.close()
        return {"status": "success", "cleared_count": len(cleared_ids), "cleared_ids": cleared_ids}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.delete("/api/alerts/{alert_id}/clear")
async def clear_alert(alert_id: int):
    try:
        conn = get_db_connection()
        conn.autocommit = True
        with conn.cursor() as cursor:
            cursor.execute("UPDATE alerts SET is_cleared = TRUE WHERE id = %s AND is_resolved = TRUE RETURNING id;", (alert_id,))
            res = cursor.fetchone()
            if not res:
                raise HTTPException(status_code=400, detail="Alert cannot be explicitly cleared until it is resolved.")
        conn.close()
        return {"status": "success", "message": "Alert permanently cleared from UI."}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

if __name__ == "__main__":
    import uvicorn
    print("Starting FastAPI Server...")
    uvicorn.run(app, host="0.0.0.0", port=8000)
