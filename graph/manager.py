import os
from neo4j import GraphDatabase, Query
from connectors.base import Node, Edge

class GraphManager:
    def __init__(self, uri=None, user=None, password=None):
        uri = uri or os.getenv("NEO4J_URI", "bolt://127.0.0.1:7687")
        user = user or os.getenv("NEO4J_USER", "neo4j")
        password = password or os.getenv("NEO4J_PASSWORD", "password123")
        self.driver = GraphDatabase.driver(uri, auth=(user, password))
        self._ensure_indexes()

    def _ensure_indexes(self):
        """Create indexes for better query performance"""
        with self.driver.session() as session:
            # Index on node id
            try:
                session.run("CREATE INDEX node_id_index IF NOT EXISTS FOR (n) ON (n.id)")
            except:
                pass  # Index might already exist
            # Index on node name
            try:
                session.run("CREATE INDEX node_name_index IF NOT EXISTS FOR (n) ON (n.name)")
            except:
                pass
            # Index on node type
            try:
                session.run("CREATE INDEX node_type_index IF NOT EXISTS FOR (n) ON (n.type)")
            except:
                pass

    def close(self):
        self.driver.close()

    def upsert_node(self, node: Node):
        """Creates or updates a node."""
        label = node.type.capitalize()
        
        # Build property dict, filtering None values
        props = {"id": node.id, "name": node.name, "type": node.type}
        props.update({k: v for k, v in node.properties.items() if v is not None})
        
        # Build SET clause dynamically
        set_clauses = ["n.name = $name", "n.type = $type"]
        for key in node.properties:
            if node.properties[key] is not None:
                set_clauses.append(f"n.{key} = ${key}")
        
        query_str = f"MERGE (n:{label} {{id: $id}}) SET {', '.join(set_clauses)}"
        
        with self.driver.session() as session:
            session.run(Query(query_str), **props).consume()

    def upsert_edge(self, edge: Edge):
        """Creates a relationship. Handles standard IDs and 'lookup:' names."""
        
        if edge.target.startswith("lookup:"):
            target_name = edge.target.split(":")[1]
            # Try to find node by name (could be any type)
            target_match = "MATCH (target {name: $target_name})"
            params = {"source_id": edge.source, "target_name": target_name}
        else:
            target_id = edge.target
            target_match = "MATCH (target {id: $target_id})"
            params = {"source_id": edge.source, "target_id": target_id}

        rel_type = edge.type.upper().replace("-", "_")
        
        query_str = f"""
        MATCH (source {{id: $source_id}})
        {target_match}
        MERGE (source)-[r:{rel_type}]->(target)
        """
        
        with self.driver.session() as session:
            session.run(Query(query_str), **params).consume()

    def delete_node(self, node_id: str):
        """Delete a node and all its connected edges"""
        query_str = """
        MATCH (n {id: $node_id})
        DETACH DELETE n
        """
        with self.driver.session() as session:
            session.run(Query(query_str), node_id=node_id).consume()