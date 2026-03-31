# Agentic Data-Quality Auditor

This project is an autonomous, event-driven AI agent that audits live database insertions for structural and semantic anomalies. Built as part of a demonstration of modern, high-stakes data engineering, it autonomously "crawls" a stream of new records and identifies logical inconsistencies (e.g., "This delivery date is before the order date" or "The price is impossibly negative") that standard SQL schemas miss.

## 🏗️ Architecture

Instead of locking the AI up inside the main web server, this project utilizes an enterprise **Event-Driven Microservice Architecture** orchestrated entirely within Docker!

```mermaid
graph TD
    A[Client UI / cURL] -->|POST New Order| B(FastAPI Container)
    B -->|1. Insert Data| C[(Postgres Container)]
    B -->|2. Publish Event| D{Kafka Cloud (5 Partitions)}
    D -->|Consume Partition 1| E1[Auditor-1 Container]
    D -->|Consume Partition 2| E2[Auditor-2 Container]
    D -->|Consume Partition 3| E3[Auditor-3 Container]
    D -->|Consume Partition 4| E4[Auditor-4 Container]
    D -->|Consume Partition 5| E5[Auditor-5 Container]
    E1 -.->|Queries| C
    E2 -.->|Queries| C
    E3 -.->|Queries| C
    E4 -.->|Queries| C
    E5 -.->|Queries| C
    G[Nginx UI Container] -->|Poll /api/alerts/| B
```

## 🛠️ Tech Stack
*   **Infrastructure**: Zookeeper, Apache Kafka, PostgreSQL
*   **API Layer**: FastAPI, Uvicorn, psycopg2
*   **Agent Logic**: Python, LangChain, OpenAI
*   **UI Dashboard**: Vanilla HTML5, CSS3 (Glassmorphism), JavaScript
*   **DevOps**: Fully Dockerized via `docker-compose.yml` (Native Replicas Scaling)

---

## 🚀 One-Command Launch

1. **Environment Variables**:
   Ensure you have a `.env` file in the root directory containing your API Key:
   ```env
   OPENAI_API_KEY="sk-..."
   POSTGRES_USER="postgres"
   POSTGRES_PASSWORD="postgres"
   POSTGRES_DB="auditor"
   ```

2. **Start the Entire FDSE Platform**:
   This will spin up Postgres, Zookeeper, Kafka, the Python API, the Nginx Frontend UI, and **FIVE independent Langchain Workers** seamlessly!
   ```bash
   docker compose up -d --build
   ```

3. **Seed Database (First Time Only)**:
   Since the database spins up completely empty, you must run the seed script to generate the tables and populate messy data. To ensure it routes into Docker correctly, execute the script directly inside the API container:
   ```bash
   docker compose exec api python seed_db.py
   ```

---

## 🏃‍♂️ Accessing the System

Everything is now running in secure Docker containers globally accessible on your local machine:

*   **⚡️ Live Dashboard**: [http://localhost:8080](http://localhost:8080)
*   **📡 API Endpoint**: [http://localhost:8000/api/orders/](http://localhost:8000/api/orders/)

## 🧪 Testing the Live System

You can manually trigger bad data, or you can use our built-in stress tester!

### Option 1: Live Continuous Traffic Simulator
Open your terminal and run the simulation script. It injects perfectly formed interactions alongside 20% heavily corrupted semantic anomalies randomly every 2-8 seconds. Watch your 5-core OpenAI cluster rip through the load queue entirely horizontally!
```bash
source .venv/bin/activate
python simulate_traffic.py
```

### Option 2: The Sniper (Manual API)
From any terminal:
```bash
curl -X 'POST' \
  'http://localhost:8000/api/orders/' \
  -H 'accept: application/json' \
  -H 'Content-Type: application/json' \
  -d '{
  "user_id": 1,
  "product_id": 1,
  "order_date": "2023-10-25",
  "delivery_date": "2023-10-20",
  "quantity": -9999
}'
```

**Wait, what about the logs?**
Since we scaled horizontally, you could watch all 5 isolated LLM minds thinking simultaneously by aggregating their logs:
```bash
docker compose logs -f auditor
```
