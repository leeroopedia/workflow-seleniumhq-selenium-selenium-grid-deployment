"""Hub-and-Node topology: centralized Hub with remote Nodes.

Maps to the Selenium Grid `Hub` command class which runs Router,
Distributor, Session Queue, and Event Bus, with Nodes connecting
separately to provide browser execution capacity.
"""

import logging
from typing import Dict, List, Optional

from src.config_parser.grid_config import GridConfig
from src.topology.base import DeploymentTopology, TopologyType

logger = logging.getLogger(__name__)


class HubNodeTopology(DeploymentTopology):
    """Hub-and-Node Grid deployment for distributed test execution.

    The Hub process runs:
      - Router (HTTP request routing)
      - Distributor (session slot management)
      - Session Queue (pending request queue)
      - Event Bus (ZMQ-based inter-component communication)

    Nodes register with the Hub via the Event Bus and advertise
    their browser capabilities. This topology scales horizontally
    by adding Node processes on separate machines.
    """

    def __init__(
        self,
        config: GridConfig,
        node_count: int = 1,
        browsers: Optional[List[str]] = None,
    ) -> None:
        super().__init__(config)
        self.node_count = max(1, node_count)
        self.browsers = browsers or ["chrome"]

    def get_topology_type(self) -> TopologyType:
        return TopologyType.HUB_NODE

    def get_components(self) -> List[str]:
        components = ["hub (router + distributor + session-queue + event-bus)"]
        for browser in self.browsers:
            components.append(f"node-{browser}")
        return components

    def generate_commands(self, jar_path: str) -> List[List[str]]:
        """Generate startup commands for Hub and each Node.

        Args:
            jar_path: Path to selenium-server.jar.

        Returns:
            List of commands: Hub first, then one per Node.
        """
        commands = []

        # Hub command
        hub_cmd = [
            "java", "-jar", jar_path,
            "hub",
            "--port", str(self.config.server.port),
            "--host", self.config.server.host,
            "--session-request-timeout",
            str(self.config.sessionqueue.session_request_timeout),
        ]
        commands.append(hub_cmd)

        # Node commands
        hub_url = (
            self.config.server.external_url
            or f"http://{self.config.server.host}:{self.config.server.port}"
        )
        for i in range(self.node_count):
            node_port = 5555 + i
            node_cmd = [
                "java", "-jar", jar_path,
                "node",
                "--port", str(node_port),
                "--hub", hub_url,
                "--max-sessions", str(self.config.node.max_sessions),
                "--session-timeout", str(self.config.node.session_timeout),
            ]
            if self.config.node.detect_drivers:
                node_cmd.append("--detect-drivers")
            commands.append(node_cmd)

        logger.info(
            "Generated hub-and-node commands: 1 hub + %d nodes", self.node_count
        )
        return commands

    def generate_docker_env(self) -> Dict[str, Dict[str, str]]:
        """Generate environment variables for Hub and Node containers."""
        envs: Dict[str, Dict[str, str]] = {
            "selenium-hub": {
                "SE_SESSION_REQUEST_TIMEOUT": str(
                    self.config.sessionqueue.session_request_timeout
                ),
                "SE_SESSION_RETRY_INTERVAL": str(
                    self.config.sessionqueue.session_retry_interval
                ),
            }
        }

        for browser in self.browsers:
            envs[f"{browser}-node"] = {
                "SE_EVENT_BUS_HOST": "selenium-hub",
                "SE_EVENT_BUS_PUBLISH_PORT": "4442",
                "SE_EVENT_BUS_SUBSCRIBE_PORT": "4443",
                "SE_NODE_MAX_SESSIONS": str(self.config.node.max_sessions),
            }

        return envs

    def validate(self) -> List[str]:
        errors = super().validate()
        if self.node_count < 1:
            errors.append("Hub-Node topology requires at least 1 node")
        for browser in self.browsers:
            if browser not in ("chrome", "firefox", "edge"):
                errors.append(f"Unsupported browser: {browser}")
        return errors
