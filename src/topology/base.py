"""Base topology definitions.

Defines the abstract interface for deployment topologies and the
topology type enumeration matching Selenium Grid's supported modes.
"""

import logging
from abc import ABC, abstractmethod
from enum import Enum
from typing import Dict, List

from src.config_parser.grid_config import GridConfig

logger = logging.getLogger(__name__)


class TopologyType(Enum):
    """Selenium Grid deployment topology types.

    These map directly to the CLI subcommands in the Selenium Grid
    Bootstrap/Main entry point.
    """

    STANDALONE = "standalone"
    HUB_NODE = "hub"
    DISTRIBUTED = "distributed"


class DeploymentTopology(ABC):
    """Abstract base for Grid deployment topologies.

    Each topology defines how Grid components are arranged across
    processes and machines, and generates the appropriate startup
    commands or Docker Compose configurations.
    """

    def __init__(self, config: GridConfig) -> None:
        self.config = config

    @abstractmethod
    def get_topology_type(self) -> TopologyType:
        """Return the topology type."""

    @abstractmethod
    def get_components(self) -> List[str]:
        """Return the list of component roles in this topology."""

    @abstractmethod
    def generate_commands(self, jar_path: str) -> List[List[str]]:
        """Generate shell commands to start this topology.

        Args:
            jar_path: Path to the selenium-server JAR file.

        Returns:
            List of command arrays, one per process to launch.
        """

    @abstractmethod
    def generate_docker_env(self) -> Dict[str, Dict[str, str]]:
        """Generate Docker environment variables for each service.

        Returns:
            Mapping of service name to environment variable dict.
        """

    def validate(self) -> List[str]:
        """Validate configuration for this topology.

        Returns:
            List of validation error messages (empty if valid).
        """
        errors = []
        if self.config.server.port < 1 or self.config.server.port > 65535:
            errors.append(f"Invalid server port: {self.config.server.port}")
        if self.config.node.max_sessions < 1:
            errors.append(f"max-sessions must be >= 1, got {self.config.node.max_sessions}")
        if self.config.node.session_timeout < 1:
            errors.append(f"session-timeout must be >= 1, got {self.config.node.session_timeout}")
        return errors

    def describe(self) -> str:
        """Return a human-readable description of this topology."""
        components = ", ".join(self.get_components())
        return (
            f"Topology: {self.get_topology_type().value}\n"
            f"Components: {components}\n"
            f"Port: {self.config.server.port}\n"
            f"Host: {self.config.server.host}"
        )
