import yaml
import re
from .base import BaseConnector, Node, Edge

class KubernetesConnector(BaseConnector):
    def parse(self, file_path: str):
        nodes, edges = [], []
        with open(file_path, 'r') as f:
            # Split YAML documents
            documents = yaml.safe_load_all(f)
            resources = list(documents)
        
        deployments = {}
        services = {}
        
        # First pass: collect all resources
        for resource in resources:
            if not resource:
                continue
            
            kind = resource.get('kind')
            metadata = resource.get('metadata', {})
            name = metadata.get('name')
            namespace = metadata.get('namespace', 'default')
            labels = metadata.get('labels', {})
            
            if kind == 'Deployment':
                deployments[name] = {
                    'resource': resource,
                    'metadata': metadata,
                    'namespace': namespace,
                    'labels': labels
                }
            elif kind == 'Service':
                services[name] = {
                    'resource': resource,
                    'metadata': metadata,
                    'namespace': namespace,
                    'labels': labels
                }
        
        # Second pass: create nodes and edges
        for name, deployment in deployments.items():
            resource = deployment['resource']
            labels = deployment['labels']
            namespace = deployment['namespace']
            
            # Create deployment node
            node_id = f"deployment:{name}"
            spec = resource.get('spec', {})
            template = spec.get('template', {})
            container_spec = template.get('spec', {})
            containers = container_spec.get('containers', [])
            
            # Extract properties
            replicas = spec.get('replicas', 1)
            team = labels.get('team')
            
            # Get container info
            container = containers[0] if containers else {}
            image = container.get('image', '')
            ports = container.get('ports', [])
            port = ports[0].get('containerPort') if ports else None
            
            # Extract resources
            resources_info = container.get('resources', {})
            requests = resources_info.get('requests', {})
            limits = resources_info.get('limits', {})
            
            properties = {
                "team": team,
                "namespace": namespace,
                "replicas": replicas,
                "image": image,
                "port": port,
                "memory_request": requests.get('memory'),
                "cpu_request": requests.get('cpu'),
                "memory_limit": limits.get('memory'),
                "cpu_limit": limits.get('cpu')
            }
            
            nodes.append(Node(
                id=node_id,
                type="deployment",
                name=name,
                properties=properties
            ))
            
            # Create edges from environment variables
            env = container.get('env', [])
            env_dict = {}
            for env_var in env:
                if isinstance(env_var, dict):
                    env_name = env_var.get('name', '')
                    env_value = env_var.get('value', '')
                    if env_value:
                        env_dict[env_name] = env_value
            
            # Find service dependencies from URLs
            env_str = ' '.join(env_dict.values())
            
            # Find service URLs (http://service-name.namespace.svc.cluster.local:port)
            service_urls = re.findall(r'http://([a-zA-Z0-9_-]+)\.', env_str)
            for service_name in service_urls:
                if service_name in services or service_name in deployments:
                    target_id = f"service:{service_name}" if service_name in services else f"deployment:{service_name}"
                    edges.append(Edge(
                        id=f"e:{name}-calls-{service_name}",
                        type="calls",
                        source=node_id,
                        target=target_id
                    ))
            
            # Find database URLs
            db_urls = re.findall(r'@([a-zA-Z0-9_-]+):\d+', env_str)
            for db_name in db_urls:
                edges.append(Edge(
                    id=f"e:{name}-reads_from-{db_name}",
                    type="reads_from",
                    source=node_id,
                    target=f"database:{db_name}"
                ))
        
        # Create service nodes
        for name, service in services.items():
            resource = service['resource']
            labels = service['labels']
            namespace = service['namespace']
            
            node_id = f"service:{name}"
            spec = resource.get('spec', {})
            ports = spec.get('ports', [])
            port = ports[0].get('port') if ports else None
            
            properties = {
                "team": labels.get('team'),
                "namespace": namespace,
                "port": port
            }
            
            nodes.append(Node(
                id=node_id,
                type="service",
                name=name,
                properties=properties
            ))
        
        return nodes, edges

