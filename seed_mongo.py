"""
Seed script for MongoDB.
Run this once to create a test database and populate it with sample data.
MongoDB will automatically create the database and collection on first insert.
"""

# --- Imports ---
from pymongo import MongoClient  # The official Python driver for MongoDB
from dotenv import load_dotenv   # Loads variables from .env into os.environ
from pathlib import Path          # For constructing file paths in a cross-platform way
import os                         # For reading environment variables

# --- Load environment variables ---
# Path(__file__).parent gives us the directory this script lives in (project root)
# We point to .env in the same directory
load_dotenv(Path(__file__).parent / ".env")

# --- Connect to MongoDB ---
# MongoClient reads the URI (e.g., "mongodb://localhost:27017") and opens a connection
# to the mongod process running on that host and port
client = MongoClient(os.environ["MONGO_URI"])

# --- Select (or create) the database ---
# Accessing client["testdb"] doesn't actually create the database yet.
# MongoDB uses "lazy creation" — the DB is created when we first write data to it.
db = client[os.environ["MONGO_DATABASE"]]

# --- Define sample data ---
# Each dictionary is a "document" (MongoDB's equivalent of a row).
# Unlike SQL tables, documents in the same collection can have different fields,
# but we'll keep them uniform here for clarity.
employees = [
{
        "name": "Priya Sharma",
        "department": "Engineering",
        "role": "Senior Developer",
        "skills": ["Java", "Kubernetes", "PostgreSQL"],
        "years_experience": 7,
    },
    {
        "name": "Alex Chen",
        "department": "Data Science",
        "role": "ML Engineer",
        "skills": ["Python", "PyTorch", "MongoDB"],
        "years_experience": 4,
    },
    {
        "name": "Jordan Williams",
        "department": "Product",
        "role": "Product Manager",
        "skills": ["SQL", "Figma", "Jira"],
        "years_experience": 5,
    },
    {
        "name": "Sam Patel",
        "department": "Engineering",
        "role": "DevOps Engineer",
        "skills": ["Docker", "Terraform", "AWS"],
        "years_experience": 6,
    },
]

# --- Drop existing collection (clean slate) ---
# If you run this script multiple times, this prevents duplicate data.
# drop() deletes all documents in the collection and removes it entirely.
db.employees.drop()
print("Dropped existing 'employees' collection (if any).")

# --- Insert documents ---
# insert_many() takes a list of dictionaries and inserts them all at once.
# MongoDB automatically generates a unique _id (ObjectId) for each document.
# This is the moment the "testdb" database and "employees" collection are actually created.
result = db.employees.insert_many(employees)

# result.inserted_ids is a list of the generated ObjectIds for each document
print(f"Inserted {len(result.inserted_ids)} documents into 'employees' collection.")

# --- Verify by reading back ---
# find() with no arguments returns ALL documents (like SELECT * FROM employees)
print("\n--- All documents in 'employees' collection ---")
for doc in db.employees.find():
    # Each doc is a Python dictionary. _id is an ObjectId object.
    print(f"  {doc['name']} | {doc['department']} | {doc['role']}")

# --- Close the connection ---
client.close()
print("\nDone! Database 'testdb' is ready for querying via the MCP server.")
