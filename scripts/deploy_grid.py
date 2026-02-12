#!/usr/bin/env python3
"""Deploy Selenium Grid with configurable topology.

Main entry point for deploying a Selenium Grid instance. Supports
Standalone, Hub-and-Node, and fully distributed topologies via
either local JAR execution or Docker Compose.

Usage:
    # Standalone mode with defaults
    python scripts/deploy_grid.py standalone

    # Hub-and-Node with custom config
    python scripts/deploy_grid.py hub-node --config config/hub.toml --browsers chrome firefox

    # Generate Docker Compose
    python scripts/deploy_grid.py standalone --docker --output docker-compose.yaml

    # See all options
    python scripts/deploy_grid.py --help
"""

import argparse
import logging
import sys
from pathlib import Path

# Add project root to path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.config_parser.grid_config import GridConfig
from src.components.jar_resolver import JarResolver
from src.components.grid_server import GridServer
from src.topology.standalone import StandaloneTopology
from src.topology.hub_node import HubNodeTopology
from src.topology.distributed import DistributedTopology
from src.utils.docker_compose import generate_docker_compose
from src.utils.validators import validate_prerequisites
from src.topology.base import TopologyType

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
)
logger = logging.getLogger(__name__)


def create_topology(args: argparse.Namespace, config: GridConfig):
    """Create the appropriate topology based on CLI arguments.

    Args:
        args: Parsed CLI arguments.
        config: Grid configuration.

    Returns:
        DeploymentTopology instance.
    """
    if args.topology == "standalone":
        return StandaloneTopology(config)
    elif args.topology == "hub-node":
        return HubNodeTopology(
            config,
            node_count=args.nodes,
            browsers=args.browsers,
        )
    elif args.topology == "distributed":
        return DistributedTopology(
            config,
            node_count=args.nodes,
            browsers=args.browsers,
        )
    else:
        raise ValueError(f"Unknown topology: {args.topology}")


def deploy_jar(args: argparse.Namespace, config: GridConfig) -> None:
    """Deploy Grid using a local selenium-server JAR.

    Args:
        args: Parsed CLI arguments.
        config: Grid configuration.
    """
    # Validate prerequisites
    valid, errors = validate_prerequisites(mode="jar")
    if not valid:
        for err in errors:
            logger.error(err)
        sys.exit(1)

    # Resolve JAR
    resolver = JarResolver(
        version=args.version,
        local_path=args.jar,
    )
    jar_path = resolver.resolve()
    logger.info("Using selenium-server JAR: %s", jar_path)

    # Create topology
    topology = create_topology(args, config)
    logger.info("\n%s", topology.describe())

    # Validate
    errors = topology.validate()
    if errors:
        for err in errors:
            logger.error("Validation error: %s", err)
        sys.exit(1)

    # Print commands (dry-run or execute)
    commands = topology.generate_commands(str(jar_path))

    if args.dry_run:
        logger.info("Dry run - commands that would be executed:")
        for i, cmd in enumerate(commands):
            print(f"\n# Process {i + 1}:")
            print(" ".join(cmd))
        return

    # Start server
    server = GridServer(jar_path=jar_path, topology=topology)
    try:
        server.start()
        if server.wait_until_ready(timeout=args.timeout):
            logger.info("Grid is ready at %s", server.grid_url)
            logger.info("Grid UI: %s/ui", server.grid_url)
            logger.info("Press Ctrl+C to stop the Grid")
            # Keep running until interrupted
            import signal
            signal.pause()
        else:
            logger.error("Grid failed to become ready within %ds", args.timeout)
            server.stop()
            sys.exit(1)
    except KeyboardInterrupt:
        logger.info("\nShutting down Grid...")
        server.stop()


def deploy_docker(args: argparse.Namespace, config: GridConfig) -> None:
    """Generate Docker Compose configuration for Grid deployment.

    Args:
        args: Parsed CLI arguments.
        config: Grid configuration.
    """
    topology_map = {
        "standalone": TopologyType.STANDALONE,
        "hub-node": TopologyType.HUB_NODE,
        "distributed": TopologyType.DISTRIBUTED,
    }
    topology_type = topology_map[args.topology]

    compose_yaml = generate_docker_compose(
        topology_type=topology_type,
        config=config,
        browsers=args.browsers,
        node_replicas=args.nodes,
    )

    if args.output:
        output_path = Path(args.output)
        output_path.write_text(compose_yaml)
        logger.info("Docker Compose file written to %s", output_path)
        logger.info("Start with: docker compose -f %s up -d", output_path)
    else:
        print(compose_yaml)


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Deploy Selenium Grid for distributed test execution.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Topologies:
  standalone    All-in-one mode (simplest, single process)
  hub-node      Hub with separate Node processes (horizontal scaling)
  distributed   Fully distributed components (maximum flexibility)

Examples:
  %(prog)s standalone
  %(prog)s hub-node --browsers chrome firefox --nodes 3
  %(prog)s distributed --docker --output docker-compose.yaml
  %(prog)s standalone --config config/standalone.toml --dry-run
        """,
    )

    parser.add_argument(
        "topology",
        choices=["standalone", "hub-node", "distributed"],
        help="Grid deployment topology",
    )
    parser.add_argument(
        "--config",
        type=str,
        default=None,
        help="Path to TOML configuration file",
    )
    parser.add_argument(
        "--port",
        type=int,
        default=None,
        help="Grid server port (default: 4444)",
    )
    parser.add_argument(
        "--host",
        type=str,
        default=None,
        help="Grid server host (default: 0.0.0.0)",
    )
    parser.add_argument(
        "--browsers",
        nargs="+",
        default=["chrome"],
        choices=["chrome", "firefox", "edge"],
        help="Browsers for Node containers (default: chrome)",
    )
    parser.add_argument(
        "--nodes",
        type=int,
        default=1,
        help="Number of Node instances (default: 1)",
    )
    parser.add_argument(
        "--max-sessions",
        type=int,
        default=None,
        help="Max concurrent sessions per Node (default: 4)",
    )
    parser.add_argument(
        "--jar",
        type=str,
        default=None,
        help="Path to selenium-server JAR (auto-resolved if omitted)",
    )
    parser.add_argument(
        "--version",
        type=str,
        default="4.27.0",
        help="Selenium Server version for JAR download (default: 4.27.0)",
    )
    parser.add_argument(
        "--docker",
        action="store_true",
        help="Generate Docker Compose instead of running JAR",
    )
    parser.add_argument(
        "--output",
        type=str,
        default=None,
        help="Output file for Docker Compose YAML",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Print commands without executing",
    )
    parser.add_argument(
        "--timeout",
        type=int,
        default=60,
        help="Startup timeout in seconds (default: 60)",
    )
    parser.add_argument(
        "--verbose",
        action="store_true",
        help="Enable debug logging",
    )

    args = parser.parse_args()

    if args.verbose:
        logging.getLogger().setLevel(logging.DEBUG)

    # Load configuration
    cli_overrides = {}
    if args.port:
        cli_overrides["server.port"] = args.port
    if args.host:
        cli_overrides["server.host"] = args.host
    if args.max_sessions:
        cli_overrides["node.max-sessions"] = args.max_sessions

    if args.config:
        config = GridConfig.from_toml(Path(args.config), cli_overrides=cli_overrides)
    else:
        config = GridConfig.from_defaults()
        if cli_overrides:
            # Apply CLI overrides to defaults
            if "server.port" in cli_overrides:
                config.server.port = cli_overrides["server.port"]
            if "server.host" in cli_overrides:
                config.server.host = cli_overrides["server.host"]
            if "node.max-sessions" in cli_overrides:
                config.node.max_sessions = cli_overrides["node.max-sessions"]

    # Deploy
    if args.docker:
        deploy_docker(args, config)
    else:
        deploy_jar(args, config)


if __name__ == "__main__":
    main()
