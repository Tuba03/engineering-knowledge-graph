import os
from connectors.base import Node, Edge 
from connectors.docker_compose import DockerComposeConnector
from connectors.teams import TeamsConnector
from graph.manager import GraphManager

def main():
    base_dir = os.path.dirname(os.path.abspath(__file__))
    
    # Check if your file ends in .yml or .yaml
    docker_file = os.path.join(base_dir, 'data', 'docker-compose.yml')
    teams_file = os.path.join(base_dir, 'data', 'teams.yaml') # Changed to .yml

    manager = GraphManager()
    
    # 1. Parse Docker (using the absolute path)
    docker_parser = DockerComposeConnector()
    d_nodes, d_edges = docker_parser.parse(docker_file)
    print(f"Parsed {len(d_nodes)} nodes from Docker.")

    # 2. Parse Teams (using the absolute path)
    team_parser = TeamsConnector()
    t_nodes, t_edges = team_parser.parse(teams_file)
    print(f"Parsed {len(t_nodes)} nodes from Teams.")

    # ... rest of your ingestion code ...
    print("Ingesting nodes...")
    for n in (d_nodes + t_nodes): manager.upsert_node(n)
    print("Ingesting edges...")
    for e in (d_edges + t_edges): manager.upsert_edge(e)
    
    manager.close()
    print("Success!")

if __name__ == "__main__":
    main()