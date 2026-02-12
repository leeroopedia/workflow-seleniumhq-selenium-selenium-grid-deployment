#!/usr/bin/env python3
"""Generate Selenium Grid configuration files.

Creates TOML configuration files or Docker Compose YAML for
different Grid topologies with sensible defaults.

Usage:
    # Generate standalone TOML config
    python scripts/generate_config.py standalone --output my-grid.toml

    # Generate Hub-and-Node Docker Compose
    python scripts/generate_config.py hub-node --docker --browsers chrome firefox

    # Generate distributed TOML config with custom settings
    python scripts/generate_config.py distributed --port 5000 --max-sessions 8

    # See all options
    python scripts/generate_config.py --help
"""

import argparse
import logging
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.config_parser.grid_config import GridConfig
from src.utils.docker_compose import generate_docker_compose
from src.topology.base import TopologyType

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
)
logger = logging.getLogger(__name__)


TOML_TEMPLATES = {
    "standalone": """\
# Selenium Grid - Standalone Configuration
# All components run in a single process.
# Docs: https://www.selenium.dev/documentation/grid/

[server]
port = {port}
host = "{host}"
max-threads = {max_threads}

[node]
max-sessions = {max_sessions}
session-timeout = {session_timeout}
override-max-sessions = false
detect-drivers = true

[distributor]
healthcheck-interval = {healthcheck_interval}
reject-unsupported-caps = false

[sessionqueue]
session-request-timeout = {session_request_timeout}
session-retry-interval = {session_retry_interval}

[router]
disable-ui = false
""",
    "hub": """\
# Selenium Grid - Hub Configuration
# Runs Router, Distributor, Session Queue, and Event Bus.
# Nodes connect separately to execute browser sessions.
# Docs: https://www.selenium.dev/documentation/grid/

[server]
port = {port}
host = "{host}"
max-threads = {max_threads}

[events]
publish = "tcp://*:4442"
subscribe = "tcp://*:4443"
bind = true

[distributor]
healthcheck-interval = {healthcheck_interval}
reject-unsupported-caps = false
newsession-threadpool-size = 12

[sessionqueue]
session-request-timeout = {session_request_timeout}
session-retry-interval = {session_retry_interval}

[router]
disable-ui = false
""",
    "node": """\
# Selenium Grid - Node Configuration
# Registers with a Hub and provides browser execution slots.
# Docs: https://www.selenium.dev/documentation/grid/

[server]
port = {node_port}
host = "{host}"

[node]
max-sessions = {max_sessions}
session-timeout = {session_timeout}
override-max-sessions = false
detect-drivers = true

[events]
publish = "tcp://{hub_host}:4442"
subscribe = "tcp://{hub_host}:4443"
bind = false
""",
}


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Generate Selenium Grid configuration files.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  %(prog)s standalone --output grid.toml
  %(prog)s hub-node --docker --output docker-compose.yaml
  %(prog)s hub-node --output hub.toml --node-config node.toml
        """,
    )

    parser.add_argument(
        "topology",
        choices=["standalone", "hub-node", "distributed"],
        help="Grid deployment topology",
    )
    parser.add_argument("--port", type=int, default=4444, help="Grid port (default: 4444)")
    parser.add_argument("--host", type=str, default="0.0.0.0", help="Grid host (default: 0.0.0.0)")
    parser.add_argument("--max-sessions", type=int, default=4, help="Max sessions per node")
    parser.add_argument("--max-threads", type=int, default=24, help="Server max threads")
    parser.add_argument("--session-timeout", type=int, default=300, help="Session timeout (seconds)")
    parser.add_argument("--hub-host", type=str, default="hub-host", help="Hub hostname for node config")
    parser.add_argument("--browsers", nargs="+", default=["chrome"], choices=["chrome", "firefox", "edge"])
    parser.add_argument("--nodes", type=int, default=1, help="Number of node replicas for Docker")
    parser.add_argument("--docker", action="store_true", help="Generate Docker Compose instead of TOML")
    parser.add_argument("--output", type=str, default=None, help="Output file path")
    parser.add_argument("--node-config", type=str, default=None, help="Additional node config output (hub-node)")

    args = parser.parse_args()

    params = {
        "port": args.port,
        "host": args.host,
        "max_sessions": args.max_sessions,
        "max_threads": args.max_threads,
        "session_timeout": args.session_timeout,
        "session_request_timeout": 300,
        "session_retry_interval": 5,
        "healthcheck_interval": 120,
        "hub_host": args.hub_host,
        "node_port": 5555,
    }

    if args.docker:
        topology_map = {
            "standalone": TopologyType.STANDALONE,
            "hub-node": TopologyType.HUB_NODE,
            "distributed": TopologyType.DISTRIBUTED,
        }

        config = GridConfig.from_defaults()
        config.server.port = args.port
        config.server.host = args.host
        config.node.max_sessions = args.max_sessions

        content = generate_docker_compose(
            topology_type=topology_map[args.topology],
            config=config,
            browsers=args.browsers,
            node_replicas=args.nodes,
        )
    else:
        if args.topology == "standalone":
            content = TOML_TEMPLATES["standalone"].format(**params)
        elif args.topology == "hub-node":
            content = TOML_TEMPLATES["hub"].format(**params)
            if args.node_config:
                node_content = TOML_TEMPLATES["node"].format(**params)
                Path(args.node_config).write_text(node_content)
                logger.info("Node configuration written to %s", args.node_config)
        elif args.topology == "distributed":
            content = TOML_TEMPLATES["hub"].format(**params)
        else:
            logger.error("Unknown topology: %s", args.topology)
            sys.exit(1)

    if args.output:
        Path(args.output).write_text(content)
        logger.info("Configuration written to %s", args.output)
    else:
        print(content)


if __name__ == "__main__":
    main()
