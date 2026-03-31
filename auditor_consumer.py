import json
import os
from confluent_kafka import Consumer, Producer, KafkaException
from dotenv import load_dotenv

from auditor_service import audit_new_row

load_dotenv()

KAFKA_BROKER = os.getenv("KAFKA_BROKER", "localhost:9092")
KAFKA_TOPIC = "data-auditor-events"
DLQ_TOPIC = "data-auditor-events-dlq"

# Setup DLQ Producer
dlq_producer_conf = {'bootstrap.servers': KAFKA_BROKER}
dlq_producer = Producer(dlq_producer_conf)

def dlq_delivery_report(err, msg):
    if err is not None:
        print(f"[DLQ] Failed to deliver message to DLQ: {err}")
    else:
        print(f"[DLQ] Successfully parked failed message in DLQ: {msg.topic()} at offset {msg.offset()}")

# Setup Consumer
consumer_conf = {
    'bootstrap.servers': KAFKA_BROKER,
    'group.id': 'auditor_group_1',
    'auto.offset.reset': 'earliest',
    'enable.auto.commit': False  # We will manually commit after successful processing or DLQ push
}
consumer = Consumer(consumer_conf)
consumer.subscribe([KAFKA_TOPIC])

print(f"\n[Auditor Consumer] Starting to listen to Kafka on '{KAFKA_TOPIC}'...")

try:
    while True:
        msg = consumer.poll(1.0)
        if msg is None:
            continue
        if msg.error():
            print(f"Consumer error: {msg.error()}")
            continue

        raw_value = msg.value().decode('utf-8')
        print(f"\n---> Received message: {raw_value}")
        
        try:
            payload = json.loads(raw_value)
            table_name = payload.get("table")
            row_id = payload.get("row_id")
            
            if not table_name or not row_id:
                raise ValueError("Payload missing 'table' or 'row_id'")
                
            # TRIGGER THE LANGCHAIN AGENT
            print(f"[Processing] Spawning auditor for {table_name} id={row_id}")
            audit_new_row(table_name, row_id)
            
            # If successful, commit the message
            consumer.commit(asynchronous=False)
            print("[Processing] Complete and Committed.")
            
        except Exception as e:
            print(f"[ERROR] LLM/Processing failed: {e}")
            print(f"[DLQ] Routing message to Dead Letter Queue: {DLQ_TOPIC}")
            
            dlq_payload = json.dumps({
                "original_message": raw_value,
                "error": str(e)
            })
            dlq_producer.produce(DLQ_TOPIC, dlq_payload.encode('utf-8'), callback=dlq_delivery_report)
            dlq_producer.poll(0)
            
            # Commit the original topic so we don't get stuck in a bottleneck
            consumer.commit(asynchronous=False)

except KeyboardInterrupt:
    print("\nAuditor Consumer shutting down...")
finally:
    consumer.close()
