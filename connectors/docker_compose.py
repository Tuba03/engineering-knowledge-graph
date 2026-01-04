import yaml
import re
from .base import BaseConnector, Node, Edge

class DockerComposeConnector(BaseConnector):
    def parse(self, file_path: str):
        nodes, edges = [], []
        with open(file_path, 'r') as f:
            data = yaml.safe_load(f)
        
        services = data.get('services', {})
        
        # First pass: create all nodes
        for name, config in services.items():
            labels = config.get('labels', {})
            node_type = labels.get('type', 'service')
            
            # Determine type from image or labels
            if node_type == 'service':
                image = config.get('image', '')
                if 'postgres' in image.lower():
                    node_type = 'database'
                elif 'redis' in image.lower():
                    node_type = 'cache'
            
            node_id = f"{node_type}:{name}"
            
            # Extract port from ports config
            port = None
            ports = config.get('ports', [])
            if ports:
                if isinstance(ports[0], str):
                    port = int(ports[0].split(':')[0])
                elif isinstance(ports[0], dict):
                    port = ports[0].get('published')
            
            properties = {
                "team": labels.get('team'),
                "oncall": labels.get('oncall'),
                "port": port
            }
            
            # Add additional properties from labels
            for key, value in labels.items():
                if key not in ['team', 'oncall', 'type']:
                    properties[key] = value
            
            nodes.append(Node(
                id=node_id, 
                type=node_type, 
                name=name, 
                properties=properties
            ))
        
        # Second pass: create edges
        for name, config in services.items():
            labels = config.get('labels', {})
            node_type = labels.get('type', 'service')
            
            # Determine type again for consistency
            image = config.get('image', '')
            if node_type == 'service':
                if 'postgres' in image.lower():
                    node_type = 'database'
                elif 'redis' in image.lower():
                    node_type = 'cache'
            
            node_id = f"{node_type}:{name}"
            
            # Edges from depends_on
            deps = config.get('depends_on', [])
            if isinstance(deps, dict):
                deps = list(deps.keys())
            elif not isinstance(deps, list):
                deps = []
            
            for dep in deps:
                dep_labels = services.get(dep, {}).get('labels', {})
                dep_type = dep_labels.get('type', 'service')
                dep_image = services.get(dep, {}).get('image', '')
                if dep_type == 'service':
                    if 'postgres' in dep_image.lower():
                        dep_type = 'database'
                    elif 'redis' in dep_image.lower():
                        dep_type = 'cache'
                
                edges.append(Edge(
                    id=f"e:{name}-depends_on-{dep}", 
                    type="depends_on", 
                    source=node_id, 
                    target=f"{dep_type}:{dep}"
                ))
            
            # Edges from environment variables
            env = config.get('environment', [])
            if isinstance(env, list):
                env_str = ' '.join(str(e) for e in env)
            else:
                env_str = str(env)
            
            # Find service URLs (http://service-name:port)
            service_urls = re.findall(r'http://([a-zA-Z0-9_-]+):', env_str)
            for service_name in service_urls:
                if service_name in services:
                    target_labels = services[service_name].get('labels', {})
                    target_type = target_labels.get('type', 'service')
                    target_image = services.get(service_name, {}).get('image', '')
                    if target_type == 'service':
                        if 'postgres' in target_image.lower():
                            target_type = 'database'
                        elif 'redis' in target_image.lower():
                            target_type = 'cache'
                    
                    edges.append(Edge(
                        id=f"e:{name}-calls-{service_name}", 
                        type="calls", 
                        source=node_id, 
                        target=f"{target_type}:{service_name}"
                    ))
            
            # Find database URLs (postgresql://...@db-name:port)
            db_urls = re.findall(r'@([a-zA-Z0-9_-]+):\d+', env_str)
            for db_name in db_urls:
                if db_name in services:
                    target_labels = services[db_name].get('labels', {})
                    target_type = target_labels.get('type', 'database')
                    edges.append(Edge(
                        id=f"e:{name}-reads_from-{db_name}", 
                        type="reads_from", 
                        source=node_id, 
                        target=f"{target_type}:{db_name}"
                    ))
            
            # Find Redis URLs (redis://redis-name:port)
            redis_urls = re.findall(r'redis://([a-zA-Z0-9_-]+):', env_str)
            for redis_name in redis_urls:
                if redis_name in services:
                    target_labels = services[redis_name].get('labels', {})
                    target_type = target_labels.get('type', 'cache')
                    edges.append(Edge(
                        id=f"e:{name}-uses-{redis_name}", 
                        type="uses", 
                        source=node_id, 
                        target=f"{target_type}:{redis_name}"
                    ))
        
        return nodes, edges