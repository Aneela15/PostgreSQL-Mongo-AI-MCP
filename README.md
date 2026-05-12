# MCP Database Server

A Model Context Protocol (MCP) server that gives AI assistants like Claude the ability to query PostgreSQL and MongoDB databases through natural language.

## What is this?

This project implements an **MCP server** — a standardized interface that lets AI models interact with external tools. Instead of writing SQL or MongoDB queries yourself, you describe what you want in plain English, and the AI translates that into the right query, runs it through this server, and returns the results.

**Example interaction:**
```
You: "Show me all engineers with more than 5 years of experience"
Claude: *calls query_mongo with filter {"department": "Engineering", "years_experience": {"$gt": 5}}*
→ Returns matching employees from MongoDB
```

## Features

- **Dual database support** — Query both PostgreSQL and MongoDB from a single server
- **Schema introspection** — Discover tables, collections, and their structures automatically
- **Read-only mode** — Configurable safety toggle that blocks write operations (enabled by default)
- **Query validation** — Blocks dangerous SQL keywords and MongoDB operators ($where)
- **Error handling** — Graceful error messages instead of server crashes
- **Connection safety** — Guaranteed connection cleanup via try/finally

## Available Tools

| Tool | Description |
|------|-------------|
| `hello` | Test tool to verify the server is running |
| `query_postgres` | Execute SQL queries against PostgreSQL |
| `query_mongo` | Query MongoDB collections with JSON filters |
| `list_postgres_tables` | List all tables in the PostgreSQL database |
| `list_mongo_collections` | List all collections in the MongoDB database |
| `describe_postgres_table` | Show column names, types, and constraints for a table |
| `describe_mongo_collection` | Show field names and types from a sample document |

## Architecture

```
┌─────────────────────────────────────────────────┐
│  Claude (AI Assistant)                          │
│  "Show me all engineers"                        │
└────────────────────┬────────────────────────────┘
                     │ MCP Protocol (JSON-RPC over stdio)
                     ▼
┌─────────────────────────────────────────────────┐
│  MCP Database Server (this project)             │
│                                                 │
│  ┌──────────────┐  ┌────────────────────────┐   │
│  │ Safety Layer │  │ Error Handling Layer    │   │
│  │ • READ_ONLY  │  │ • try/except/finally   │   │
│  │ • SQL check  │  │ • connection cleanup   │   │
│  │ • $where ban │  │ • friendly messages    │   │
│  └──────┬───────┘  └──────────┬─────────────┘   │
│         ▼                     ▼                  │
│  ┌─────────────┐     ┌──────────────┐           │
│  │ PostgreSQL  │     │  MongoDB     │           │
│  │ Tools       │     │  Tools       │           │
│  └──────┬──────┘     └──────┬───────┘           │
└─────────┼───────────────────┼───────────────────┘
          ▼                   ▼
┌──────────────┐     ┌──────────────┐
│ PostgreSQL   │     │  MongoDB     │
│ Database     │     │  Database    │
└──────────────┘     └──────────────┘
```

## Setup

### Prerequisites

- Python 3.11+
- PostgreSQL (running locally or remotely)
- MongoDB Community Server (running locally or remotely)

### Installation

```bash
# Clone the repository
git clone <repo-url>
cd mcp-database-server

# Create and activate virtual environment
python -m venv venv
source venv/Scripts/activate  # Windows
# source venv/bin/activate    # macOS/Linux

# Install dependencies
pip install -r requirements.txt
```

### Configuration

Create a `.env` file in the project root:

```env
# PostgreSQL
PG_HOST=localhost
PG_PORT=5432
PG_DATABASE=your_database
PG_USER=your_username
PG_PASSWORD=your_password

# MongoDB
MONGO_URI=mongodb://localhost:27017
MONGO_DATABASE=testdb

# Safety
READ_ONLY=true
```

### Seed test data (optional)

```bash
python seed_mongo.py
```

This creates a `testdb` database with an `employees` collection containing sample documents.

## Usage

### With Claude Code

Add to your Claude Code MCP settings (`~/.claude/settings.json`):

```json
{
  "mcpServers": {
    "database-server": {
      "command": "python",
      "args": ["src/server.py"],
      "cwd": "/path/to/mcp-database-server"
    }
  }
}
```

Then ask Claude questions like:
- "List all tables in my PostgreSQL database"
- "What columns does the employees table have?"
- "Find all employees in the Engineering department"
- "Show me MongoDB collections"

### With the test client

```bash
python test_server.py
```

## Safety Features

### Read-Only Mode (default: ON)

When `READ_ONLY=true` in `.env`:

**PostgreSQL** — Blocks these SQL keywords:
`INSERT`, `UPDATE`, `DELETE`, `DROP`, `ALTER`, `TRUNCATE`, `CREATE`, `GRANT`, `REVOKE`

**MongoDB** — Blocks these operators:
`$where` (prevents JavaScript injection)

The MongoDB query tool also only exposes `.find()` — there is no code path for `.insert()`, `.update()`, or `.delete()`.

### To allow writes

Set `READ_ONLY=false` in `.env` and restart the server.

## Tech Stack

- **Python 3.13** — Runtime
- **FastMCP** — MCP server framework (handles protocol, tool registration, stdio transport)
- **psycopg2** — PostgreSQL adapter
- **pymongo** — MongoDB driver
- **python-dotenv** — Environment variable management

## Project Structure

```
mcp-database-server/
├── src/
│   ├── __init__.py       # Package marker
│   └── server.py         # All MCP tools (main server logic)
├── .env                  # Database credentials (not committed)
├── .gitignore            # Excludes .env, venv, __pycache__
├── requirements.txt      # Python dependencies
├── seed_mongo.py         # MongoDB test data seeder
├── test_server.py        # MCP client for testing
└── README.md             # This file
```
