# Engineering Knowledge Graph (EKG)

A prototype system that unifies engineering knowledge across code, infrastructure, and operations into a queryable graph with a natural language interface.

## Overview

The Engineering Knowledge Graph ingests configuration files (Docker Compose, Kubernetes, Teams) and builds a unified graph that answers questions like:
- "What breaks if this service goes down?"
- "Who owns this database?"
- "What's the blast radius of this change?"
- "How does API Gateway connect to the payments database?"

## Architecture

```
┌─────────────────────────────────────────────────────────────────────────┐
│                         Engineering Knowledge Graph                     │
│                                                                         │
│  ┌───────────┐   ┌───────────┐   ┌───────────┐   ┌───────────┐          │
│  │Connectors │ → │  Graph    │ → │  Query    │ → │   Chat    │          │
│  │           │   │  Storage  │   │  Engine   │   │ Interface │          │
│  └───────────┘   └───────────┘   └───────────┘   └───────────┘          │
│       │               │               │               │                 │
│       ▼               ▼               ▼               ▼                 │
│  Parse raw        Persist         Traverse        Natural language      │
│  config files     nodes/edges     relationships   queries               │
│                                                                         │
└─────────────────────────────────────────────────────────────────────────┘
```

### Components

1. **Connectors** (`connectors/`): Parse configuration files into unified graph format
   - Docker Compose Connector
   - Teams Connector
   - Kubernetes Connector (bonus)

2. **Graph Storage** (`graph/manager.py`): Neo4j-based persistence layer

3. **Query Engine** (`graph/query.py`): Graph traversal and query operations

4. **Chat Interface** (`chat/bot.py` + `app.py`): Natural language interface using OpenAI GPT

## Setup & Usage

### Prerequisites

- Docker and Docker Compose
- Python 3.10+
- OpenAI API key (for chat interface)

### Quick Start

1. **Clone and navigate to the repository:**
   ```bash
   cd engineering-knowledge-graph
   ```

2. **Set up environment variables:**
   ```bash
   echo "OPENAI_API_KEY=your-api-key-here" > .env
   ```

3. **Start the system:**
   ```bash
   docker-compose up -d --build
   ```

   This will:
   - Start Neo4j database (ports 7474, 7687)
   - Build and start the application container
   - Run the ingestion step to populate the graph
   - Start the web interface inside the container

   Note: the Compose file maps the app container port 5000 to host port 5001, so the UI is available on the host at `http://localhost:5001`.

4. **Access the web interface:**
   Open http://localhost:5001 in your browser

### Manual Setup (without Docker)

1. **Install dependencies:**
   ```bash
   pip install -r requirements.txt
   ```

2. **Start Neo4j:**
   ```bash
   docker run -d \
     --name neo4j \
     -p 7474:7474 -p 7687:7687 \
     -e NEO4J_AUTH=neo4j/password123 \
     -v $(pwd)/neo4j_data:/data \
     neo4j:5.14.0
   ```

3. **Ingest data:**
   ```bash
   python main.py ingest
   ```

4. **Start web server:**
   ```bash
   # Optionally set PORT (defaults to 5002 if unset). To match the container mapping use PORT=5000
   PORT=5000 python app.py
   ```

### CLI Usage

You can also use the CLI chat interface:

```bash
python chat_interface.py
```

## Configuration Files

The system expects configuration files in the `data/` directory:

- `data/docker-compose.yml` - Docker Compose service definitions
- `data/teams.yaml` - Team ownership information
- `data/k8s-deployments.yaml` - Kubernetes deployments (optional)

## Example Queries

### Ownership Queries
- "Who owns the payment service?"
- "What does the orders team own?"
- "Who should I page if orders-db is down?"

### Dependency Queries
- "What does order-service depend on?"
- "What services use redis?"
- "What databases does the orders team manage?"

### Blast Radius Queries
- "What breaks if redis-main goes down?"
- "What's the blast radius of users-db?"
- "If auth-service fails, what's affected?"

### Exploration Queries
- "List all services"
- "Show me all databases"
- "What teams are there?"

### Path Queries
- "How does api-gateway connect to orders-db?"
- "What's between order-service and notification-service?"

## Design Questions

### 1. Connector Pluggability

**How would someone add a new connector (e.g., Terraform)?**

To add a new connector, create a new class in `connectors/` that inherits from `BaseConnector` and implements the `parse()` method. The method should return a tuple of `(List[Node], List[Edge])`. Then import and call it in `main.py` during ingestion. The connector pattern ensures minimal changes to core code - just add the new connector file and one import/function call.

### 2. Graph Updates

**If `docker-compose.yml` changes, how does your graph stay in sync?**

Currently, the system clears and rebuilds the graph on each startup. For production, I would implement:
- A version/timestamp tracking system for each config file
- Incremental updates: compare file hashes, detect changes, and update only affected nodes/edges
- A webhook or file watcher to trigger updates automatically
- Transaction-based updates to maintain consistency

### 3. Cycle Handling

**How do you prevent infinite loops in `upstream()` and `downstream()` queries?**

Neo4j's variable-length relationship queries (`[*1..10]`) naturally handle cycles by tracking visited nodes internally. Additionally, I set a `max_depth` parameter (default 10) to limit traversal depth. For more complex scenarios, I could use `apoc.path.expandConfig()` with cycle detection or implement a visited set in custom traversal logic.

### 4. Query Mapping

**How do you translate natural language to graph queries?**

I use a two-stage approach:
1. **LLM-based intent extraction**: GPT-3.5-turbo parses the user query and extracts intent (get_owner, blast_radius, etc.) and parameters (node names, types)
2. **Fallback regex parser**: If LLM fails, a simple regex-based parser handles common patterns
3. **Node resolution**: Convert node names to IDs by querying the graph
4. **Query execution**: Execute the appropriate graph query method
5. **Response formatting**: Format results into human-readable text

### 5. Failure Handling

**When the chat can't answer a question, what happens?**

The system has multiple fallback layers:
- If LLM parsing fails, it tries regex-based parsing
- If node resolution fails, it returns a clear error message
- If query returns no results, it explains what was searched
- If an exception occurs, it shows a user-friendly error and suggests rephrasing
- The system never hallucinates - it only returns data that exists in the graph

### 6. Scale Considerations

**What would break first if this had 10K nodes?**

1. **Query performance**: Variable-length traversals (`[*1..10]`) could become slow. Solution: Add indexes on frequently queried properties, use `apoc.path.expandConfig()` for better performance, implement query result caching.

2. **Memory**: Loading all nodes/edges into memory during ingestion. Solution: Batch processing, streaming ingestion.

3. **LLM latency**: Each query requires an LLM call. Solution: Cache parsed intents, use faster models for simple queries, implement query templates.

4. **Neo4j connection pooling**: Single connection might bottleneck. Solution: Use connection pooling, implement read replicas for query distribution.

### 7. GraphDB Choice

**Why Neo4j?**

I chose Neo4j because:
- **Native graph operations**: Built specifically for graph data, with optimized traversal algorithms
- **Cypher query language**: Expressive and intuitive for graph queries
- **Mature ecosystem**: Well-documented, stable, widely used
- **Performance**: Excellent for relationship-heavy queries
- **Ease of use**: Simple setup, good Python driver support
- **Visualization**: Built-in browser UI for exploring the graph

Alternatives considered:
- **AWS Neptune**: Managed service, but requires AWS infrastructure and is more expensive
- **ArangoDB**: Multi-model database, but graph features are secondary
- **In-memory graph**: Fast but doesn't persist, not suitable for production

For this prototype, Neo4j provides the best balance of features, ease of use, and performance.

## Tradeoffs & Limitations

### What Was Intentionally Skipped

1. **Authentication/Authorization**: No user management - anyone can query
2. **Query History**: No persistence of chat history
3. **Multi-tenancy**: Single graph instance, no isolation
4. **Real-time Updates**: Graph rebuilds on restart, no live sync
5. **Advanced Graph Features**: No graph algorithms (PageRank, centrality), no graph ML
6. **Production Hardening**: No rate limiting, no request validation, minimal error handling

### Weakest Parts

1. **Node Resolution**: The `lookup:` prefix system for team ownership is fragile - relies on name matching which could fail with naming inconsistencies
2. **Error Messages**: Some error messages could be more helpful for debugging
3. **Query Performance**: No query optimization or caching for repeated queries
4. **LLM Reliability**: Depends on OpenAI API availability and can be slow/expensive

### With 20 More Hours

1. **Graph Visualization**: Interactive D3.js visualization of the graph
2. **Query Templates**: Pre-built query templates for common questions
3. **Incremental Updates**: File watchers to update graph on config changes
4. **Better Node Resolution**: Fuzzy matching, aliases, better name resolution
5. **Query Caching**: Cache common queries and LLM responses
6. **Performance Monitoring**: Add metrics and query performance tracking
7. **More Connectors**: Terraform, CloudFormation, Ansible
8. **Graph Algorithms**: Implement centrality, impact analysis algorithms
9. **Export/Import**: Graph export to JSON/CSV, import from other sources
10. **Testing**: Comprehensive test suite with mock data

## AI Usage

### Where AI Helped Most

1. **Code Generation**: Initial scaffolding of connectors, query engine structure
2. **LLM Integration**: Designing the prompt structure for intent extraction
3. **Error Debugging**: Identifying and fixing Neo4j connection issues, query syntax errors
4. **Architecture Decisions**: Discussing tradeoffs between different graph database options

### Where I Corrected AI

1. **Query Logic**: AI suggested overly complex queries - simplified to use Neo4j's native traversal
2. **Error Handling**: AI-generated code lacked proper error handling - added comprehensive try/catch blocks
3. **Node Resolution**: AI's initial approach was too rigid - made it more flexible with fallbacks
4. **Response Formatting**: AI suggested markdown parsing libraries - implemented simple regex-based formatting instead

### What I Learned

1. **AI is great for scaffolding**: Can quickly generate boilerplate and structure
2. **Domain knowledge matters**: AI doesn't understand your specific domain - you need to guide it
3. **Iteration is key**: First AI suggestions are rarely perfect - iterate and refine
4. **Test as you go**: Don't trust AI-generated code blindly - test each component
5. **Balance automation and control**: Use AI for repetitive tasks, but maintain control over critical logic

## Project Structure

```
engineering-knowledge-graph/
├── README.md                 # This file
├── docker-compose.yml        # System orchestration
├── Dockerfile               # Application container
├── requirements.txt         # Python dependencies
├── main.py                  # Entry point (ingestion + server)
├── app.py                   # Flask web server
├── data/                    # Configuration files
│   ├── docker-compose.yml
│   ├── teams.yaml
│   └── k8s-deployments.yaml
├── connectors/              # Data source connectors
│   ├── base.py
│   ├── docker_compose.py
│   ├── teams.py
│   └── kubernetes.py
├── graph/                   # Graph storage and queries
│   ├── manager.py          # Neo4j operations
│   └── query.py            # Query engine
├── chat/                    # Chat interface
│   └── bot.py              # LLM integration
├── templates/               # Web UI
│   └── index.html
└── neo4j_data/             # Neo4j database files (gitignored)
```
