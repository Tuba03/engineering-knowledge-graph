import os
from neo4j import GraphDatabase
from typing import List, Dict, Any, Optional

class GraphQuery:
    def __init__(self, uri=None, user=None, password=None):
        uri = uri or os.getenv("NEO4J_URI", "bolt://127.0.0.1:7687")
        user = user or os.getenv("NEO4J_USER", "neo4j")
        password = password or os.getenv("NEO4J_PASSWORD", "password123")
        self.driver = GraphDatabase.driver(uri, auth=(user, password))

    def get_node(self, node_id: str) -> Optional[Dict[str, Any]]:
        """Retrieve a single node by ID"""
        query = """
        MATCH (n {id: $node_id})
        RETURN n.id as id, n.name as name, n.type as type, properties(n) as properties
        """
        with self.driver.session() as session:
            result = session.run(query, node_id=node_id)
            record = result.single()
            if record:
                return dict(record)
            return None

    def get_nodes(self, node_type: Optional[str] = None, filters: Optional[Dict[str, Any]] = None) -> List[Dict[str, Any]]:
        """List nodes by type and optional filters"""
        filters = filters or {}
        
        if node_type:
            query = f"MATCH (n:{node_type.capitalize()})"
        else:
            query = "MATCH (n)"
        
        # Add filter conditions
        conditions = []
        params = {}
        for key, value in filters.items():
            conditions.append(f"n.{key} = ${key}")
            params[key] = value
        
        if conditions:
            query += " WHERE " + " AND ".join(conditions)
        
        query += " RETURN n.id as id, n.name as name, n.type as type, properties(n) as properties"
        
        with self.driver.session() as session:
            result = session.run(query, **params)
            return [dict(record) for record in result]

    def downstream(self, node_id: str, edge_types: Optional[List[str]] = None, max_depth: int = 10) -> List[Dict[str, Any]]:
        """All transitive dependencies (what this node depends on)"""
        edge_types = edge_types or ["DEPENDS_ON", "CALLS", "READS_FROM", "USES"]
        edge_pattern = "|".join(edge_types)
        
        query = f"""
        MATCH (start {{id: $node_id}})-[:{edge_pattern}*1..{max_depth}]->(dependent)
        RETURN DISTINCT dependent.id as id, dependent.name as name, 
               labels(dependent)[0] as type, dependent.type as node_type
        """
        with self.driver.session() as session:
            result = session.run(query, node_id=node_id)
            return [dict(record) for record in result]

    def upstream(self, node_id: str, edge_types: Optional[List[str]] = None, max_depth: int = 10) -> List[Dict[str, Any]]:
        """All transitive dependents (what depends on this node)"""
        edge_types = edge_types or ["DEPENDS_ON", "CALLS", "READS_FROM", "USES"]
        edge_pattern = "|".join(edge_types)
        
        query = f"""
        MATCH (dependent)-[:{edge_pattern}*1..{max_depth}]->(start {{id: $node_id}})
        RETURN DISTINCT dependent.id as id, dependent.name as name, 
               labels(dependent)[0] as type, dependent.type as node_type
        """
        with self.driver.session() as session:
            result = session.run(query, node_id=node_id)
            return [dict(record) for record in result]

    def blast_radius(self, node_id: str) -> Dict[str, Any]:
        """Full impact analysis: upstream + downstream + affected teams"""
        # Get upstream (what breaks if this fails)
        upstream_nodes = self.upstream(node_id)
        
        # Get downstream (what this depends on)
        downstream_nodes = self.downstream(node_id)
        
        # Get affected teams
        affected_teams = set()
        all_affected = upstream_nodes + [{"id": node_id}]
        
        for node in all_affected:
            owner = self.get_owner(node.get("id") or node_id)
            if owner:
                affected_teams.add(owner.get("team"))
        
        return {
            "node": self.get_node(node_id),
            "upstream": upstream_nodes,
            "downstream": downstream_nodes,
            "affected_teams": list(affected_teams),
            "total_affected": len(upstream_nodes)
        }

    def path(self, from_id: str, to_id: str, edge_types: Optional[List[str]] = None, max_depth: int = 10) -> Optional[List[Dict[str, Any]]]:
        """Shortest path between two nodes"""
        edge_types = edge_types or ["DEPENDS_ON", "CALLS", "READS_FROM", "USES", "OWNS"]
        edge_pattern = "|".join(edge_types)
        
        query = f"""
        MATCH path = shortestPath((start {{id: $from_id}})-[:{edge_pattern}*1..{max_depth}]->(end {{id: $to_id}}))
        RETURN [node in nodes(path) | {{id: node.id, name: node.name, type: node.type}}] as path
        """
        with self.driver.session() as session:
            result = session.run(query, from_id=from_id, to_id=to_id)
            record = result.single()
            if record:
                return record["path"]
            return None

    def get_owner(self, node_id_or_name: str) -> Optional[Dict[str, Any]]:
        """Find owning team for a node"""
        # Try by ID first
        query = """
        MATCH (t:Team)-[:OWNS]->(asset)
        WHERE asset.id = $identifier OR asset.name = $identifier
        RETURN t.name as team, t.lead as lead, t.slack_channel as slack, 
               t.pagerduty_schedule as pagerduty
        """
        with self.driver.session() as session:
            result = session.run(query, identifier=node_id_or_name)
            record = result.single()
            if record:
                return dict(record)
            return None

    def get_team_assets(self, team_name: str) -> List[Dict[str, Any]]:
        """Get all assets owned by a team"""
        query = """
        MATCH (t:Team {name: $team_name})-[:OWNS]->(asset)
        RETURN asset.id as id, asset.name as name, asset.type as type, 
               properties(asset) as properties
        """
        with self.driver.session() as session:
            result = session.run(query, team_name=team_name)
            return [dict(record) for record in result]

    def close(self):
        self.driver.close()
