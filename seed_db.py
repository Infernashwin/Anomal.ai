import os
import psycopg2
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

DB_HOST = os.getenv("POSTGRES_HOST", "localhost")
DB_PORT = os.getenv("POSTGRES_PORT", "5432")
DB_USER = os.getenv("POSTGRES_USER", "postgres")
DB_PASS = os.getenv("POSTGRES_PASSWORD", "postgres")
DB_NAME = os.getenv("POSTGRES_DB", "auditor")

def construct_schema(cursor):
    print("Dropping existing tables...")
    cursor.execute("""
        DROP TABLE IF EXISTS alerts;
        DROP TABLE IF EXISTS orders;
        DROP TABLE IF EXISTS products;
        DROP TABLE IF EXISTS users;
    """)
    
    print("Creating tables...")
    cursor.execute("""
        CREATE TABLE users (
            id SERIAL PRIMARY KEY,
            name VARCHAR(100) NOT NULL,
            email VARCHAR(255) NOT NULL,
            birthdate DATE
        );
    """)

    cursor.execute("""
        CREATE TABLE products (
            id SERIAL PRIMARY KEY,
            name VARCHAR(100) NOT NULL,
            price DECIMAL(10, 2) NOT NULL,
            stock_quantity INT NOT NULL,
            is_discounted BOOLEAN DEFAULT FALSE
        );
    """)

    cursor.execute("""
        CREATE TABLE orders (
            id SERIAL PRIMARY KEY,
            user_id INT REFERENCES users(id),
            product_id INT REFERENCES products(id),
            order_date DATE NOT NULL,
            delivery_date DATE,
            quantity INT NOT NULL
        );
    """)

    cursor.execute("""
        CREATE TABLE alerts (
            id SERIAL PRIMARY KEY,
            table_name VARCHAR(100) NOT NULL,
            row_id INT NOT NULL,
            anomaly_description TEXT NOT NULL,
            classification VARCHAR(100),
            is_resolved BOOLEAN DEFAULT FALSE,
            is_cleared BOOLEAN DEFAULT FALSE,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );
    """)

def insert_data(cursor):
    print("Inserting users...")
    cursor.execute("""
        INSERT INTO users (name, email, birthdate) VALUES
        ('Alice Smith', 'alice@example.com', '1990-05-15'),
        ('Bob Jones', 'bob@example.com', '1985-11-20'),
        ('Charlie Brown', 'charlie@com', '1992-08-10'),          -- Structural Anomaly: Bad email format
        ('Dave Future', 'dave@example.com', '2050-01-01');        -- Semantic Anomaly: Future birthdate
    """)

    print("Inserting products...")
    cursor.execute("""
        INSERT INTO products (name, price, stock_quantity, is_discounted) VALUES
        ('Laptop Pro', 1200.00, 50, FALSE),
        ('Wireless Mouse', 25.50, 200, FALSE),
        ('Negative Keyboard', -50.00, 100, FALSE),                -- Semantic Anomaly: Negative price
        ('Discount Monitor', 10.00, 5, FALSE);                    -- Semantic consistency issue: price very low but not marked discounted
    """)

    print("Inserting orders...")
    cursor.execute("""
        INSERT INTO orders (user_id, product_id, order_date, delivery_date, quantity) VALUES
        (1, 1, '2023-10-01', '2023-10-05', 1),
        (2, 2, '2023-10-10', '2023-10-12', 2),
        (1, 2, '2023-11-05', '2023-11-01', 1);                    -- Semantic Anomaly: Delivery before order date
    """)

def main():
    try:
        # Step 1: Connect to default postgres DB to create the target DB if it doesn't exist
        print(f"Connecting to utility database 'postgres' at {DB_HOST} to check if target exists...")
        init_conn = psycopg2.connect(
            host=DB_HOST,
            port=DB_PORT,
            user=DB_USER,
            password=DB_PASS,
            database="postgres"
        )
        init_conn.autocommit = True
        with init_conn.cursor() as cursor:
            cursor.execute(f"SELECT 1 FROM pg_database WHERE datname = '{DB_NAME}'")
            exists = cursor.fetchone()
            if not exists:
                print(f"Database '{DB_NAME}' does not exist. Creating it now...")
                cursor.execute(f"CREATE DATABASE {DB_NAME}")
            else:
                print(f"Database '{DB_NAME}' already exists.")
        init_conn.close()

        # Step 2: Connect to the newly created target DB
        print(f"Connecting to target database '{DB_NAME}' at {DB_HOST}...")
        conn = psycopg2.connect(
            host=DB_HOST,
            port=DB_PORT,
            user=DB_USER,
            password=DB_PASS,
            database=DB_NAME
        )
        conn.autocommit = True
        
        with conn.cursor() as cursor:
            construct_schema(cursor)
            insert_data(cursor)
            
        print("Database successfully seeded with perfectly messy data!")
        conn.close()
    
    except Exception as e:
        print(f"Error connecting to database: {e}")

if __name__ == "__main__":
    main()
