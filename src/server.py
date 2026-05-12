import json
import os
import re
from pathlib import Path

import psycopg2
from pymongo import MongoClient
from dotenv import load_dotenv
from mcp.server.fastmcp import FastMCP

# Load environment variables from .env file in project root
load_dotenv(Path(__file__).parent.parent / ".env")

# Create the MCP server instance
server = FastMCP("database-server")

# --- Safety configuration ---
# READ_ONLY is controlled via the .env file. When "true", write operations are blocked.
# When "false" (or unset), all operations are allowed.
# os.environ.get() returns the value or a default — here we default to "true" (safe by default)
# .lower() normalizes "True", "TRUE", "true" all to "true" for consistent comparison
READ_ONLY = os.environ.get("READ_ONLY", "true").lower() == "true"

# --- Safety: list of SQL keywords that modify data ---
# We only allow SELECT (read) queries when READ_ONLY is enabled.
# re.IGNORECASE makes the check case-insensitive (catches "DROP", "drop", "Drop", etc.)
# \b is a word boundary — ensures we match whole words, not substrings
#   (e.g., won't accidentally block "UPDATING_LOG" table name in a SELECT)
DANGEROUS_SQL_PATTERN = re.compile(
    r"\b(INSERT|UPDATE|DELETE|DROP|ALTER|TRUNCATE|CREATE|GRANT|REVOKE)\b",
    re.IGNORECASE,
)

# --- Safety: MongoDB operators that can execute arbitrary JavaScript ---
# $where allows raw JS execution on the server — a major injection risk
# $expr with certain operators could also be dangerous in theory,
# but $where is the critical one to block
DANGEROUS_MONGO_OPERATORS = ["$where"]


# --- Helper: create a PostgreSQL connection ---
# Extracted into a helper because we repeat this in 4 tools.
# Centralizing it means if connection details change, we only edit one place.
def _get_pg_connection():
    return psycopg2.connect(
        host=os.environ["PG_HOST"],
        port=os.environ["PG_PORT"],
        dbname=os.environ["PG_DATABASE"],
        user=os.environ["PG_USER"],
        password=os.environ["PG_PASSWORD"],
    )


# --- Helper: create a MongoDB client and database reference ---
def _get_mongo_db():
    client = MongoClient(os.environ["MONGO_URI"])
    db = client[os.environ["MONGO_DATABASE"]]
    return client, db


@server.tool()
def hello(name: str) -> str:
    """Greet someone by name. This is a test tool to verify the server works."""
    return f"Hello, {name}! The MCP server is working."


@server.tool()
def query_postgres(sql: str) -> str:
    """Execute a SQL query against the PostgreSQL database and return results."""
    # Safety check: if READ_ONLY is enabled, scan the SQL for dangerous keywords
    if READ_ONLY and DANGEROUS_SQL_PATTERN.search(sql):
        return (
            "ERROR: Write operations are blocked in read-only mode. "
            "Set READ_ONLY=false in .env to allow writes."
        )

    conn = None  # Initialize to None so 'finally' can check if it was opened
    try:
        # Attempt to connect — could fail if DB is down or credentials are wrong
        conn = _get_pg_connection()
        cur = conn.cursor()
        # Execute the query — could fail if SQL syntax is invalid
        cur.execute(sql)

        # Get column names from cursor.description
        columns = [desc[0] for desc in cur.description]
        rows = cur.fetchall()
        cur.close()

        # Format as a readable table
        result = " | ".join(columns) + "\n"
        result += "-" * len(result) + "\n"
        for row in rows:
            result += " | ".join(str(val) for val in row) + "\n"

        return result

    except psycopg2.OperationalError as e:
        # OperationalError = connection-level problems (DB down, wrong host, auth failed)
        return f"ERROR: Could not connect to PostgreSQL — {e}"
    except psycopg2.ProgrammingError as e:
        # ProgrammingError = query-level problems (bad SQL syntax, table doesn't exist)
        return f"ERROR: Invalid SQL query — {e}"
    except Exception as e:
        # Catch-all for anything unexpected (network timeout, etc.)
        return f"ERROR: {e}"
    finally:
        # 'finally' ALWAYS runs — whether the try succeeded or an exception was caught.
        # This guarantees we never leak a database connection.
        # We check 'conn is not None' because the error might have occurred before
        # the connection was even established (e.g., wrong host in env vars).
        if conn is not None:
            conn.close()


@server.tool()
def list_postgres_tables() -> str:
    """List all tables in the PostgreSQL database."""
    conn = None
    try:
        conn = _get_pg_connection()
        cur = conn.cursor()

        # information_schema.tables lists all tables in the database.
        # Filter to 'public' schema — where user-created tables live.
        cur.execute("""
            SELECT table_name
            FROM information_schema.tables
            WHERE table_schema = 'public'
            ORDER BY table_name;
        """)

        tables = [row[0] for row in cur.fetchall()]
        cur.close()

        if not tables:
            return "No tables found in the public schema."
        return "\n".join(tables)

    except psycopg2.OperationalError as e:
        return f"ERROR: Could not connect to PostgreSQL — {e}"
    except Exception as e:
        return f"ERROR: {e}"
    finally:
        if conn is not None:
            conn.close()


@server.tool()
def describe_postgres_table(table: str) -> str:
    """Describe a PostgreSQL table's columns, data types, and nullability."""
    conn = None
    try:
        conn = _get_pg_connection()
        cur = conn.cursor()

        # Query column metadata from information_schema.
        # %s is a parameterized placeholder — psycopg2 safely escapes the value,
        # preventing SQL injection even if 'table' contains malicious input.
        cur.execute("""
            SELECT column_name, data_type, is_nullable, column_default
            FROM information_schema.columns
            WHERE table_schema = 'public' AND table_name = %s
            ORDER BY ordinal_position;
        """, (table,))

        rows = cur.fetchall()
        cur.close()

        if not rows:
            return f"Table '{table}' not found or has no columns."

        result = "Column | Type | Nullable | Default\n"
        result += "-------|------|----------|--------\n"
        for col_name, data_type, nullable, default in rows:
            default_str = str(default) if default else ""
            result += f"{col_name} | {data_type} | {nullable} | {default_str}\n"

        return result

    except psycopg2.OperationalError as e:
        return f"ERROR: Could not connect to PostgreSQL — {e}"
    except Exception as e:
        return f"ERROR: {e}"
    finally:
        if conn is not None:
            conn.close()


@server.tool()
def list_mongo_collections() -> str:
    """List all collections in the MongoDB database."""
    client = None
    try:
        client, db = _get_mongo_db()

        # list_collection_names() returns all collection names in this database.
        # Equivalent of "show collections" in mongosh.
        collections = db.list_collection_names()

        if not collections:
            return "No collections found in the database."
        return "\n".join(sorted(collections))

    except Exception as e:
        # pymongo raises various exceptions (ConnectionFailure, ServerSelectionTimeoutError, etc.)
        # We catch them all here — the message will tell us what went wrong.
        return f"ERROR: Could not query MongoDB — {e}"
    finally:
        if client is not None:
            client.close()


@server.tool()
def describe_mongo_collection(collection: str) -> str:
    """Describe a MongoDB collection's structure by sampling a document."""
    client = None
    try:
        client, db = _get_mongo_db()

        # find_one() returns the first document (or None if empty).
        # We inspect it to infer the collection's structure.
        sample = db[collection].find_one()

        if not sample:
            return f"Collection '{collection}' is empty or does not exist."

        # Extract field names and types from the sample document.
        result = "Field | Type | Example\n"
        result += "------|------|--------\n"
        for key, value in sample.items():
            example = str(value)
            if len(example) > 50:
                example = example[:50] + "..."
            result += f"{key} | {type(value).__name__} | {example}\n"

        return result

    except Exception as e:
        return f"ERROR: Could not query MongoDB — {e}"
    finally:
        if client is not None:
            client.close()


@server.tool()
def query_mongo(collection: str, filter: str = "{}", limit: int = 10) -> str:
    """Query a MongoDB collection. Filter should be a JSON string using MongoDB query syntax."""
    # Safety check: block dangerous operators
    if READ_ONLY:
        for operator in DANGEROUS_MONGO_OPERATORS:
            if operator in filter:
                return (
                    f"ERROR: Operator '{operator}' is blocked in read-only mode. "
                    "Set READ_ONLY=false in .env to allow it."
                )

    client = None
    try:
        client, db = _get_mongo_db()

        # Parse the filter — could fail if the user passed invalid JSON
        query_filter = json.loads(filter)

        # Execute the query with a limit to prevent huge result sets
        docs = list(db[collection].find(query_filter).limit(limit))

        # Convert ObjectId to string for JSON serialization
        for doc in docs:
            doc["_id"] = str(doc["_id"])

        return json.dumps(docs, indent=2, default=str)

    except json.JSONDecodeError as e:
        # Specific error: the filter string wasn't valid JSON
        # This gives a clearer message than a generic "something went wrong"
        return f"ERROR: Invalid JSON filter — {e}"
    except Exception as e:
        return f"ERROR: Could not query MongoDB — {e}"
    finally:
        if client is not None:
            client.close()


if __name__ == "__main__":
    server.run()
