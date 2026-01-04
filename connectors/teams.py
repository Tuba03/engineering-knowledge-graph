import yaml
from .base import BaseConnector, Node, Edge

class TeamsConnector(BaseConnector):
    def parse(self, file_path: str):
        nodes, edges = [], []
        with open(file_path, 'r') as f:
            data = yaml.safe_load(f)
            
        # The assignment usually uses a top-level 'teams' list
        for team in data.get('teams', []):
            team_name = team['name']
            team_id = f"team:{team_name}"
            
            # 1. Create Team Node
            nodes.append(Node(
                id=team_id, 
                type="team", 
                name=team_name, 
                properties={
                    "lead": team.get('lead'), 
                    "slack": team.get('slack_channel'),
                    "pagerduty": team.get('pagerduty_schedule')
                }
            ))
            
            # 2. Create "OWNS" edges for everything in the 'owns' list
            for owned_item in team.get('owns', []):
                edges.append(Edge(
                    id=f"e:{team_name}-owns-{owned_item}", 
                    type="owns", 
                    source=team_id, 
                    target=f"lookup:{owned_item}" # Manager.py will resolve this name
                ))
        return nodes, edges