from __future__ import annotations
from dataclasses import dataclass, field
from typing import Dict, List, Any, Tuple

@dataclass
class Node:
    id: str
    type: str
    name: str
    properties: Dict[str, Any] = field(default_factory=dict)

@dataclass
class Edge:
    id: str
    type: str
    source: str
    target: str
    properties: Dict[str, Any] = field(default_factory=dict)

class BaseConnector:
    def parse(self, file_path: str) -> Tuple[List[Node], List[Edge]]:
        raise NotImplementedError("Each connector must implement parse()")