"""Standalone topology: all Grid components in a single process.

Maps to the Selenium Grid `Standalone` command class which initializes
Router, Distributor, local Node, Session Queue, and Event Bus in one JVM.
"""

import logging
from typing import Dict, List

from src.config_parser.grid_config import GridConfig
from src.topology.base import DeploymentTopology, TopologyType

logger = logging.getLogger(__name__)


class StandaloneTopology(DeploymentTopology):
    """All-in-one Grid deployment running every role in one process.

    This is the simplest topology, suitable for local development and
    small teams. It mirrors the behavior of the Standalone.java command
    in the Selenium Grid codebase.

    Components created in-process:
      - Router (HTTP request routing)
      - LocalDistributor (session slot management)
      - LocalSessionMap (session-to-node mapping)
      - LocalNewSessionQueue (pending session requests)
      - GuavaEventBus (in-process event communication)
      - Node (local browser execution slots)
    """

    def __init__(self, config: GridConfig) -> None:
        super().__init__(config)

    def get_topology_type(self) -> TopologyType:
        return TopologyType.STANDALONE

    def get_components(self) -> List[str]:
        return [
            "router",
            "distributor",
            "session-map",
            "session-queue",
            "event-bus",
            "node",
        ]

    def generate_commands(self, jar_path: str) -> List[List[str]]:
        """Generate the single startup command for standalone mode.

        Args:
            jar_path: Path to selenium-server.jar.

        Returns:
            Single-element list with the standalone command.
        """
        cmd = [
            "java", "-jar", jar_path,
            "standalone",
            "--port", str(self.config.server.port),
            "--host", self.config.server.host,
            "--max-sessions", str(self.config.node.max_sessions),
            "--session-timeout", str(self.config.node.session_timeout),
        ]

        if self.config.node.detect_drivers:
            cmd.append("--detect-drivers")

        if self.config.distributor.reject_unsupported_caps:
            cmd.append("--reject-unsupported-caps")

        logger.info("Generated standalone command with %d arguments", len(cmd))
        return [cmd]

    def generate_docker_env(self) -> Dict[str, Dict[str, str]]:
        """Generate environment variables for a standalone Docker container."""
        return {
            "selenium-standalone": {
                "SE_NODE_MAX_SESSIONS": str(self.config.node.max_sessions),
                "SE_SESSION_REQUEST_TIMEOUT": str(
                    self.config.sessionqueue.session_request_timeout
                ),
                "SE_NODE_SESSION_TIMEOUT": str(self.config.node.session_timeout),
            }
        }

    def get_docker_image(self, browser: str = "chrome") -> str:
        """Return the Docker image name for a standalone browser.

        Args:
            browser: Browser name (chrome, firefox, edge).

        Returns:
            Docker image string.
        """
        image_map = {
            "chrome": "selenium/standalone-chrome:latest",
            "firefox": "selenium/standalone-firefox:latest",
            "edge": "selenium/standalone-edge:latest",
        }
        return image_map.get(browser, image_map["chrome"])
