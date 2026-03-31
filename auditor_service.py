import os
import re
from dotenv import load_dotenv

from langchain_classic.agents import create_react_agent, AgentExecutor
from langchain_openai import ChatOpenAI
from langchain_core.tools import tool
from langchain_core.prompts import PromptTemplate

# Load environment variables
load_dotenv()

# Verify API key
if not os.getenv("OPENAI_API_KEY") or os.getenv("OPENAI_API_KEY") == "sk-proj-YOUR_API_KEY_HERE":
    print("ERROR: Please set a valid OPENAI_API_KEY in the .env file")

# Connect to Database
DB_HOST = os.getenv("POSTGRES_HOST", "localhost")
DB_PORT = os.getenv("POSTGRES_PORT", "5432")
DB_USER = os.getenv("POSTGRES_USER", "postgres")
DB_PASS = os.getenv("POSTGRES_PASSWORD", "postgres")
DB_NAME = os.getenv("POSTGRES_DB", "auditor")

# Initialize Ultra-Efficient LLM (gpt-4o-mini handles 2M TPM natively!)
llm = ChatOpenAI(model="gpt-4o-mini", temperature=0)

@tool
def regex_email_validator(email: str) -> str:
    """Useful to check if an email string is structurally a valid email address format."""
    pattern = r"^[\w\.-]+@[\w\.-]+\.\w+$"
    if re.match(pattern, email):
        return f"The email '{email}' is structurally VALID."
    else:
        return f"The email '{email}' is structurally INVALID."

@tool
def ask_business_logic_oracle(query: str) -> str:
    """Useful for evaluating a purely semantic business rule on a piece of data. Input should be a question like 'Does a product price of -50 dollars make sense?'"""
    prompt = f"You are a rigorous business logic auditor. Evaluate the following statement or question for logical inconsistencies in a standard retail business context: {query}"
    response = llm.invoke(prompt)
    return response.content

@tool
def record_audit_anomaly(inputs: str) -> str:
    """Use this tool ONLY when you have discovered a definitive anomaly.
    It will INSERT the finding directly into the `alerts` database table for the frontend to read.
    Make sure to separate the arguments with a pipe character (|).
    Example Action Input: orders|4|Delivery date is earlier than order date.
    """
    import psycopg2
    try:
        parts = [p.strip() for p in inputs.split('|')]
        if len(parts) < 3:
            return "Error: You must provide exactly three pipe-separated arguments: table|row_id|description"
        table_name = parts[0]
        row_id = int(parts[1])
        description = "|".join(parts[2:])
        
        conn = psycopg2.connect(
            host=DB_HOST, port=DB_PORT, user=DB_USER, password=DB_PASS, database=DB_NAME
        )
        conn.autocommit = True
        with conn.cursor() as cursor:
            cursor.execute(
                "INSERT INTO alerts (table_name, row_id, anomaly_description) VALUES (%s, %s, %s)",
                (table_name, row_id, description)
            )
        conn.close()
        return f"Successfully recorded anomaly for {table_name} row {row_id} in the alerts table."
    except Exception as e:
        return f"Failed to record anomaly: {e}. Remember to format your Action Input exactly like: table_name|row_id|description"

# Only provide the specific internal logic tools
tools = [regex_email_validator, ask_business_logic_oracle, record_audit_anomaly]

# Define rigorous ReAct prompt for logical evaluation (SQL Instructions dynamically stripped entirely)
template = """Answer the following questions as best you can. You have access to the following tools:

{tools}

You are an automated Data Quality Auditor (FDSE). Your job is to analyze the provided database record string and identify both STRUCTURAL errors (like bad formats) and SEMANTIC errors (business logic that makes no sense, like future birthdates, negative prices, or impossible dates). 
If you find an anomaly, you MUST use the `record_audit_anomaly` tool to save your finding to the database. If it is clean, your Final Answer should just state "Data is clean."
When using `record_audit_anomaly`, YOU MUST PASS YOUR ACTION INPUT AS A PIPE-SEPARATED STRING. DO NOT USE JSON OR DICTIONARIES.
Example Action Input: orders|4|Invalid negative quantity.

Use the following format:

Question: the input question you must answer
Thought: you should always think about what to do
Action: the action to take, should be one of [{tool_names}]
Action Input: the input to the action
Observation: the result of the action
... (this Thought/Action/Action Input/Observation can repeat N times)
Thought: I now know the final answer
Final Answer: the final answer to the original input question

Begin!

Question: {input}
Thought:{agent_scratchpad}"""

prompt = PromptTemplate.from_template(template)

# Create the agent
agent = create_react_agent(llm, tools, prompt)
agent_executor = AgentExecutor(agent=agent, tools=tools, verbose=True, handle_parsing_errors=True)

def audit_new_row(table_name: str, row_id: int):
    print(f"\n[BACKGROUND TASK] Starting Zero-Shot audit for new row in {table_name} (ID: {row_id})...\n")
    
    # Pre-Fetch Data Deterministically! 
    # (Bypasses LLM hallucinations and drops Token cost massively!)
    import psycopg2
    try:
        conn = psycopg2.connect(
            host=DB_HOST, port=DB_PORT, user=DB_USER, password=DB_PASS, database=DB_NAME
        )
        with conn.cursor() as cursor:
            cursor.execute(f"SELECT * FROM {table_name} WHERE id = %s", (row_id,))
            row_data = cursor.fetchone()
            if row_data:
                col_names = [desc[0] for desc in cursor.description]
                record = dict(zip(col_names, row_data))
            else:
                print(f"[BACKGROUND TASK Error] Row {row_id} not found in {table_name}")
                conn.close()
                return
        conn.close()
    except Exception as e:
        print(f"[BACKGROUND TASK Error] Failed to fetch row data natively from DB: {e}")
        return
    
    target_directive = (
        f"A new record was just inserted into the `{table_name}` table. "
        f"Here is the exact row data extracted from the database: {record}\n\n"
        f"Audit it for structural and semantic anomalies. "
        f"If you find an anomaly, use the record_audit_anomaly tool. If it is perfectly clean, do nothing and finish."
    )
    
    try:
        response = agent_executor.invoke({"input": target_directive})
        print(f"\n[BACKGROUND TASK] Audit complete for {table_name} ID {row_id}.")
        print(f"Agent Final Answer: {response['output']}\n")
    except Exception as e:
        print(f"[BACKGROUND TASK Error] Failed to complete audit: {e}")
