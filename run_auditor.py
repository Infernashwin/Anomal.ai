import os
import re
from dotenv import load_dotenv

from langchain_classic.agents import create_react_agent, AgentExecutor
from langchain_openai import ChatOpenAI
from langchain_community.utilities import SQLDatabase
from langchain_community.agent_toolkits.sql.toolkit import SQLDatabaseToolkit
from langchain_core.tools import tool
from langchain_core.prompts import PromptTemplate

# Load environment variables
load_dotenv()

# Verify API key
if not os.getenv("OPENAI_API_KEY") or os.getenv("OPENAI_API_KEY") == "sk-proj-YOUR_API_KEY_HERE":
    print("ERROR: Please set a valid OPENAI_API_KEY in the .env file")
    exit(1)

# Connect to Database
DB_HOST = os.getenv("POSTGRES_HOST", "localhost")
DB_PORT = os.getenv("POSTGRES_PORT", "5432")
DB_USER = os.getenv("POSTGRES_USER", "postgres")
DB_PASS = os.getenv("POSTGRES_PASSWORD", "postgres")
DB_NAME = os.getenv("POSTGRES_DB", "auditor")
db_uri = f"postgresql+psycopg2://{DB_USER}:{DB_PASS}@{DB_HOST}:{DB_PORT}/{DB_NAME}"

try:
    db = SQLDatabase.from_uri(db_uri)
    print("Successfully connected to the PostgreSQL database.")
except Exception as e:
    print(f"Could not connect to database: {e}")
    exit(1)

# Initialize LLM
llm = ChatOpenAI(model="gpt-4o", temperature=0)

# Build standard SQL tools provided by LangChain
sql_toolkit = SQLDatabaseToolkit(db=db, llm=llm)
tools = sql_toolkit.get_tools()

# Add Custom Tools for the Auditor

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

tools.extend([regex_email_validator, ask_business_logic_oracle])

# Define rigorous ReAct prompt for logical evaluation
template = """Answer the following questions as best you can. You have access to the following tools:

{tools}

You are an automated Data Quality Auditor (FDSE). Your job is to query the SQL database, analyze the records, and identify both STRUCTURAL errors (like bad formats) and SEMANTIC errors (business logic that makes no sense, like future birthdates, negative prices, or impossible dates). 
For every table, you must take rows, use your tools, and document anomalies.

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

def main():
    print("\nStarting Agentic Data-Quality Auditor...\n")
    print("=" * 60)
    
    target_directive = (
        "Audit the `users`, `products`, and `orders` tables. Identify at least 4 clear anomalies "
        "in the database. You should look for bad emails, impossible prices, dates in the future or out of logical order. "
        "List out the ID, Table, and the specific reason why each anomaly is considered dirty data."
    )
    
    response = agent_executor.invoke({"input": target_directive})
    
    print("\n" + "=" * 60)
    print("\nFINAL AUDIT REPORT:\n")
    print(response["output"])
    print("\nAudit Complete.")

if __name__ == "__main__":
    main()
