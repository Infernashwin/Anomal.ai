import os
import time
import psycopg2
from dotenv import load_dotenv
from langchain_openai import ChatOpenAI
from langchain_core.prompts import PromptTemplate

# Load environment variables
load_dotenv()

DB_HOST = os.getenv("POSTGRES_HOST", "localhost")
DB_PORT = os.getenv("POSTGRES_PORT", "5432")
DB_USER = os.getenv("POSTGRES_USER", "postgres")
DB_PASS = os.getenv("POSTGRES_PASSWORD", "postgres")
DB_NAME = os.getenv("POSTGRES_DB", "auditor")

def get_db_connection():
    return psycopg2.connect(
        host=DB_HOST,
        port=DB_PORT,
        user=DB_USER,
        password=DB_PASS,
        database=DB_NAME
    )

# Initialize LLM
llm = ChatOpenAI(model="gpt-4o-mini", temperature=0)

classification_prompt = PromptTemplate.from_template(
    """You are a data classification AI. Your job is to strictly categorize a given anomaly description into one of these specific buckets:
- Negative Value
- Logical Paradox
- Invalid Format
- Suspicious Transaction
- General Anomaly

Anomaly Description: {description}

Please respond with ONLY the exact string from the bucket list that best fits. No other text."""
)

def classify_alerts():
    try:
        conn = get_db_connection()
        conn.autocommit = True
        with conn.cursor() as cursor:
            # Find all unresolved & unclassified alerts
            cursor.execute("SELECT id, anomaly_description FROM alerts WHERE classification IS NULL AND is_cleared = FALSE;")
            unclassified_alerts = cursor.fetchall()
            
            if unclassified_alerts:
                print(f"[CLASSIFIER] Found {len(unclassified_alerts)} new alerts to classify.")
                
                for alert in unclassified_alerts:
                    alert_id = alert[0]
                    description = alert[1]
                    
                    # Call LLM
                    try:
                        chain = classification_prompt | llm
                        response = chain.invoke({"description": description})
                        category = response.content.strip()
                        
                        # Fallback if AI hallucinates
                        valid_categories = ["Negative Value", "Logical Paradox", "Invalid Format", "Suspicious Transaction", "General Anomaly"]
                        if category not in valid_categories:
                            category = "General Anomaly"
                            
                        # Update DB
                        cursor.execute("UPDATE alerts SET classification = %s WHERE id = %s", (category, alert_id))
                        print(f"[CLASSIFIER] Categorized Alert #{alert_id} as '{category}'")
                        
                    except Exception as llm_error:
                        print(f"[CLASSIFIER Error] Failed to classify alert #{alert_id}: {llm_error}")

        conn.close()
    except Exception as e:
        print(f"[CLASSIFIER Error] DB Connection failed: {e}")

if __name__ == "__main__":
    print("🚀 Starting Background Classifier Agent...")
    while True:
        classify_alerts()
        time.sleep(5)
