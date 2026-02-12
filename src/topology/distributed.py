"""Fully distributed topology: each role runs as a separate process.

In this mode, Router, Distributor, Session Map, Session Queue, Event Bus,
and Nodes all run independently. This provides maximum flexibility and
fault isolation for large-scale production deployments.
"""

import logging
from typing import Dict, List, Optional

from src.config_parser.grid_config import GridConfig
from src.topology.base import DeploymentTopology, TopologyType

logger = logging.getLogger(__name__)


class DistributedTopology(DeploymentTopology):
    """Fully distributed Grid deployment with separate processes per role.

    Each component runs as its own process, communicating via the Event Bus.
    This topology is suited for large-scale deployments where individual
    components need independent scaling and fault isolation.
    """

    ROLE_COMMANDS = [
        "event-bus",
        "sessions",
        "sessionqueue",
        "distributor",
        "router",
        "node",
    ]

    def __init__(
        self,
        config: GridConfig,
        event_bus_host: str = "localhost",
        sessions_host: str = "localhost",
        sessionqueue_host: str = "localhost",
        distributor_host: str = "localhost",
        router_host: str = "localhost",
        node_count: int = 1,
        browsers: Optional[List[str]] = None,
    ) -> None:
        super().__init__(config)
        self.event_bus_host = event_bus_host
        self.sessions_host = sessions_host
        self.sessionqueue_host = sessionqueue_host
        self.distributor_host = distributor_host
        self.router_host = router_host
        self.node_count = max(1, node_count)
        self.browsers = browsers or ["chrome"]

    def get_topology_type(self) -> TopologyType:
        return TopologyType.DISTRIBUTED

    def get_components(self) -> List[str]:
        components = [
            "event-bus",
            "session-map",
            "session-queue",
            "distributor",
            "router",
        ]
        for browser in self.browsers:
            components.append(f"node-{browser}")
        return components

    def generate_commands(self, jar_path: str) -> List[List[str]]:
        """Generate startup commands for each distributed component.

        Components must be started in order:
          1. Event Bus
          2. Session Map
          3. Session Queue
          4. Distributor
          5. Router
          6. Node(s)

        Args:
            jar_path: Path to selenium-server.jar.

        Returns:
            Ordered list of commands, one per component process.
        """
        commands = []

        # 1. Event Bus
        commands.append([
            "java", "-jar", jar_path,
            "event-bus",
            "--publish-events", f"tcp://{self.event_bus_host}:4442",
            "--subscribe-events", f"tcp://{self.event_bus_host}:4443",
            "--port", "5557",
        ])

        # 2. Session Map
        commands.append([
            "java", "-jar", jar_path,
            "sessions",
            "--publish-events", f"tcp://{self.event_bus_host}:4442",
            "--subscribe-events", f"tcp://{self.event_bus_host}:4443",
            "--port", "5556",
        ])

        # 3. Session Queue
        commands.append([
            "java", "-jar", jar_path,
            "sessionqueue",
            "--publish-events", f"tcp://{self.event_bus_host}:4442",
            "--subscribe-events", f"tcp://{self.event_bus_host}:4443",
            "--port", "5559",
        ])

        # 4. Distributor
        commands.append([
            "java", "-jar", jar_path,
            "distributor",
            "--publish-events", f"tcp://{self.event_bus_host}:4442",
            "--subscribe-events", f"tcp://{self.event_bus_host}:4443",
            "--sessions", f"http://{self.sessions_host}:5556",
            "--sessionqueue", f"http://{self.sessionqueue_host}:5559",
            "--port", "5553",
        ])

        # 5. Router
        commands.append([
            "java", "-jar", jar_path,
            "router",
            "--distributor", f"http://{self.distributor_host}:5553",
            "--sessions", f"http://{self.sessions_host}:5556",
            "--sessionqueue", f"http://{self.sessionqueue_host}:5559",
            "--port", str(self.config.server.port),
        ])

        # 6. Node(s)
        for i in range(self.node_count):
            node_port = 5555 + i
            commands.append([
                "java", "-jar", jar_path,
                "node",
                "--publish-events", f"tcp://{self.event_bus_host}:4442",
                "--subscribe-events", f"tcp://{self.event_bus_host}:4443",
                "--port", str(node_port),
                "--max-sessions", str(self.config.node.max_sessions),
            ])

        logger.info(
            "Generated distributed commands: 5 infrastructure + %d nodes",
            self.node_count,
        )
        return commands

    def generate_docker_env(self) -> Dict[str, Dict[str, str]]:
        """Generate environment variables for each distributed service."""
        return {
            "event-bus": {},
            "sessions": {
                "SE_EVENT_BUS_HOST": self.event_bus_host,
                "SE_EVENT_BUS_PUBLISH_PORT": "4442",
                "SE_EVENT_BUS_SUBSCRIBE_PORT": "4443",
            },
            "session-queue": {
                "SE_EVENT_BUS_HOST": self.event_bus_host,
                "SE_EVENT_BUS_PUBLISH_PORT": "4442",
                "SE_EVENT_BUS_SUBSCRIBE_PORT": "4443",
            },
            "distributor": {
                "SE_EVENT_BUS_HOST": self.event_bus_host,
                "SE_EVENT_BUS_PUBLISH_PORT": "4442",
                "SE_EVENT_BUS_SUBSCRIBE_PORT": "4443",
                "SE_SESSIONS_MAP_HOST": self.sessions_host,
                "SE_SESSIONS_MAP_PORT": "5556",
                "SE_SESSION_QUEUE_HOST": self.sessionqueue_host,
                "SE_SESSION_QUEUE_PORT": "5559",
            },
            "router": {
                "SE_DISTRIBUTOR_HOST": self.distributor_host,
                "SE_DISTRIBUTOR_PORT": "5553",
                "SE_SESSIONS_MAP_HOST": self.sessions_host,
                "SE_SESSIONS_MAP_PORT": "5556",
                "SE_SESSION_QUEUE_HOST": self.sessionqueue_host,
                "SE_SESSION_QUEUE_PORT": "5559",
            },
            "node": {
                "SE_EVENT_BUS_HOST": self.event_bus_host,
                "SE_EVENT_BUS_PUBLISH_PORT": "4442",
                "SE_EVENT_BUS_SUBSCRIBE_PORT": "4443",
                "SE_NODE_MAX_SESSIONS": str(self.config.node.max_sessions),
            },
        }
