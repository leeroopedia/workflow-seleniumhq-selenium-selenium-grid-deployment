"""Unified Grid configuration model.

Represents the merged configuration from all sources (TOML, CLI, env)
with typed access to all Grid component settings.
"""

import logging
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, Optional

from src.config_parser.toml_loader import (
    apply_cli_overrides,
    apply_env_overrides,
    load_toml_config,
)

logger = logging.getLogger(__name__)


@dataclass
class ServerConfig:
    """HTTP server settings for any Grid component."""

    port: int = 4444
    host: str = "0.0.0.0"
    max_threads: int = 24
    external_url: Optional[str] = None


@dataclass
class NodeConfig:
    """Node component settings controlling browser session slots."""

    max_sessions: int = 4
    session_timeout: int = 300
    override_max_sessions: bool = False
    detect_drivers: bool = True


@dataclass
class DistributorConfig:
    """Distributor component settings for session allocation."""

    healthcheck_interval: int = 120
    reject_unsupported_caps: bool = False
    newsession_threadpool_size: int = 12
    purge_nodes_interval: int = 30


@dataclass
class SessionQueueConfig:
    """Session queue settings for request management."""

    session_request_timeout: int = 300
    session_retry_interval: int = 5


@dataclass
class EventBusConfig:
    """Event bus settings for inter-component communication."""

    publish: str = "tcp://*:4442"
    subscribe: str = "tcp://*:4443"
    bind: bool = True


@dataclass
class RouterConfig:
    """Router settings for request routing and UI."""

    disable_ui: bool = False
    sub_path: str = ""


@dataclass
class GridConfig:
    """Complete Grid configuration aggregating all component settings.

    Supports construction from TOML files, CLI arguments, and environment
    variables with proper precedence ordering.

    Example:
        config = GridConfig.from_toml(Path("config/standalone.toml"))
        print(config.server.port)  # 4444
    """

    server: ServerConfig = field(default_factory=ServerConfig)
    node: NodeConfig = field(default_factory=NodeConfig)
    distributor: DistributorConfig = field(default_factory=DistributorConfig)
    sessionqueue: SessionQueueConfig = field(default_factory=SessionQueueConfig)
    events: EventBusConfig = field(default_factory=EventBusConfig)
    router: RouterConfig = field(default_factory=RouterConfig)

    @classmethod
    def from_toml(
        cls,
        toml_path: Path,
        cli_overrides: Optional[Dict[str, Any]] = None,
    ) -> "GridConfig":
        """Create a GridConfig from a TOML file with optional overrides.

        Configuration precedence (highest to lowest):
          1. Environment variables
          2. CLI overrides
          3. TOML file values
          4. Dataclass defaults

        Args:
            toml_path: Path to the TOML configuration file.
            cli_overrides: Optional CLI argument overrides.

        Returns:
            Fully resolved GridConfig instance.
        """
        raw = load_toml_config(toml_path)

        if cli_overrides:
            raw = apply_cli_overrides(raw, cli_overrides)

        raw = apply_env_overrides(raw)

        return cls._from_dict(raw)

    @classmethod
    def from_defaults(cls) -> "GridConfig":
        """Create a GridConfig with all default values."""
        return cls()

    @classmethod
    def _from_dict(cls, data: Dict[str, Any]) -> "GridConfig":
        """Build GridConfig from a raw dictionary.

        Handles key normalization (e.g., 'max-sessions' -> 'max_sessions')
        to bridge TOML conventions with Python attribute names.

        Args:
            data: Raw configuration dictionary, typically from TOML.

        Returns:
            GridConfig with values populated from the dictionary.
        """

        def normalize(section_data: Dict[str, Any]) -> Dict[str, Any]:
            return {k.replace("-", "_"): v for k, v in section_data.items()}

        server = ServerConfig(**normalize(data.get("server", {})))
        node = NodeConfig(**normalize(data.get("node", {})))
        distributor = DistributorConfig(**normalize(data.get("distributor", {})))
        sessionqueue = SessionQueueConfig(**normalize(data.get("sessionqueue", {})))
        events = EventBusConfig(**normalize(data.get("events", {})))
        router = RouterConfig(**normalize(data.get("router", {})))

        return cls(
            server=server,
            node=node,
            distributor=distributor,
            sessionqueue=sessionqueue,
            events=events,
            router=router,
        )

    def to_cli_args(self) -> list[str]:
        """Convert configuration to Selenium Grid CLI arguments.

        Returns:
            List of CLI flag strings (e.g., ['--port', '4444']).
        """
        args = []
        args.extend(["--port", str(self.server.port)])
        args.extend(["--host", self.server.host])

        if self.server.max_threads != 24:
            args.extend(["--max-threads", str(self.server.max_threads)])

        if self.server.external_url:
            args.extend(["--external-url", self.server.external_url])

        args.extend(["--max-sessions", str(self.node.max_sessions)])
        args.extend(["--session-timeout", str(self.node.session_timeout)])

        if self.node.detect_drivers:
            args.append("--detect-drivers")

        if self.distributor.reject_unsupported_caps:
            args.append("--reject-unsupported-caps")

        args.extend(["--session-request-timeout", str(self.sessionqueue.session_request_timeout)])
        args.extend(["--session-retry-interval", str(self.sessionqueue.session_retry_interval)])

        return args

    def to_env_dict(self) -> Dict[str, str]:
        """Convert configuration to environment variables for Docker.

        Returns:
            Dictionary of SE_* environment variable names to values.
        """
        return {
            "SE_PORT": str(self.server.port),
            "SE_HOST": self.server.host,
            "SE_NODE_MAX_SESSIONS": str(self.node.max_sessions),
            "SE_NODE_SESSION_TIMEOUT": str(self.node.session_timeout),
            "SE_SESSION_REQUEST_TIMEOUT": str(self.sessionqueue.session_request_timeout),
            "SE_SESSION_RETRY_INTERVAL": str(self.sessionqueue.session_retry_interval),
        }
