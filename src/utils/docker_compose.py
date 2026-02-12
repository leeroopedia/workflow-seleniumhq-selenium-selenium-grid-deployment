"""Docker Compose file generation for Grid deployments.

Generates docker-compose.yaml content from Grid configuration
and topology settings, using official Selenium Docker images.
"""

import logging
from typing import Any, Dict, List, Optional

import yaml

from src.config_parser.grid_config import GridConfig
from src.topology.base import TopologyType

logger = logging.getLogger(__name__)

# Official Selenium Docker images
SELENIUM_IMAGES = {
    "hub": "selenium/hub:latest",
    "standalone-chrome": "selenium/standalone-chrome:latest",
    "standalone-firefox": "selenium/standalone-firefox:latest",
    "standalone-edge": "selenium/standalone-edge:latest",
    "node-chrome": "selenium/node-chrome:latest",
    "node-firefox": "selenium/node-firefox:latest",
    "node-edge": "selenium/node-edge:latest",
    "event-bus": "selenium/event-bus:latest",
    "sessions": "selenium/sessions:latest",
    "session-queue": "selenium/session-queue:latest",
    "distributor": "selenium/distributor:latest",
    "router": "selenium/router:latest",
    "node-docker": "selenium/node-docker:latest",
}


def generate_docker_compose(
    topology_type: TopologyType,
    config: GridConfig,
    browsers: Optional[List[str]] = None,
    node_replicas: int = 1,
) -> str:
    """Generate a docker-compose.yaml for the given topology.

    Args:
        topology_type: Grid topology to generate for.
        config: Grid configuration.
        browsers: List of browsers (chrome, firefox, edge).
        node_replicas: Number of node replicas per browser.

    Returns:
        YAML string for docker-compose.yaml.
    """
    browsers = browsers or ["chrome"]

    if topology_type == TopologyType.STANDALONE:
        compose = _standalone_compose(config, browsers[0])
    elif topology_type == TopologyType.HUB_NODE:
        compose = _hub_node_compose(config, browsers, node_replicas)
    elif topology_type == TopologyType.DISTRIBUTED:
        compose = _distributed_compose(config, browsers, node_replicas)
    else:
        raise ValueError(f"Unknown topology type: {topology_type}")

    return yaml.dump(compose, default_flow_style=False, sort_keys=False)


def _standalone_compose(config: GridConfig, browser: str) -> Dict[str, Any]:
    """Generate standalone Docker Compose configuration."""
    image = SELENIUM_IMAGES.get(f"standalone-{browser}", SELENIUM_IMAGES["standalone-chrome"])
    return {
        "version": "3.8",
        "services": {
            "selenium-standalone": {
                "image": image,
                "ports": [
                    f"{config.server.port}:4444",
                    "7900:7900",
                ],
                "environment": [
                    f"SE_NODE_MAX_SESSIONS={config.node.max_sessions}",
                    f"SE_SESSION_REQUEST_TIMEOUT={config.sessionqueue.session_request_timeout}",
                    f"SE_NODE_SESSION_TIMEOUT={config.node.session_timeout}",
                ],
                "shm_size": "2g",
                "healthcheck": {
                    "test": ["CMD", "curl", "-f", "http://localhost:4444/readyz"],
                    "interval": "15s",
                    "timeout": "5s",
                    "retries": 5,
                },
            }
        },
    }


def _hub_node_compose(
    config: GridConfig, browsers: List[str], node_replicas: int
) -> Dict[str, Any]:
    """Generate Hub-and-Node Docker Compose configuration."""
    services: Dict[str, Any] = {
        "selenium-hub": {
            "image": SELENIUM_IMAGES["hub"],
            "ports": [
                "4442:4442",
                "4443:4443",
                f"{config.server.port}:4444",
            ],
            "environment": [
                f"SE_SESSION_REQUEST_TIMEOUT={config.sessionqueue.session_request_timeout}",
                f"SE_SESSION_RETRY_INTERVAL={config.sessionqueue.session_retry_interval}",
            ],
            "healthcheck": {
                "test": ["CMD", "curl", "-f", "http://localhost:4444/readyz"],
                "interval": "15s",
                "timeout": "5s",
                "retries": 5,
            },
        }
    }

    for browser in browsers:
        image_key = f"node-{browser}"
        service_name = f"{browser}-node"
        node_service: Dict[str, Any] = {
            "image": SELENIUM_IMAGES.get(image_key, SELENIUM_IMAGES["node-chrome"]),
            "depends_on": {
                "selenium-hub": {"condition": "service_healthy"},
            },
            "environment": [
                "SE_EVENT_BUS_HOST=selenium-hub",
                "SE_EVENT_BUS_PUBLISH_PORT=4442",
                "SE_EVENT_BUS_SUBSCRIBE_PORT=4443",
                f"SE_NODE_MAX_SESSIONS={config.node.max_sessions}",
            ],
            "shm_size": "2g",
        }
        if node_replicas > 1:
            node_service["deploy"] = {"replicas": node_replicas}
        services[service_name] = node_service

    return {"version": "3.8", "services": services}


def _distributed_compose(
    config: GridConfig, browsers: List[str], node_replicas: int
) -> Dict[str, Any]:
    """Generate fully distributed Docker Compose configuration."""
    services: Dict[str, Any] = {}

    # Event Bus
    services["event-bus"] = {
        "image": SELENIUM_IMAGES["event-bus"],
        "ports": ["4442:4442", "4443:4443", "5557:5557"],
    }

    # Session Map
    services["sessions"] = {
        "image": SELENIUM_IMAGES["sessions"],
        "depends_on": ["event-bus"],
        "environment": [
            "SE_EVENT_BUS_HOST=event-bus",
            "SE_EVENT_BUS_PUBLISH_PORT=4442",
            "SE_EVENT_BUS_SUBSCRIBE_PORT=4443",
        ],
        "ports": ["5556:5556"],
    }

    # Session Queue
    services["session-queue"] = {
        "image": SELENIUM_IMAGES["session-queue"],
        "depends_on": ["event-bus"],
        "environment": [
            "SE_EVENT_BUS_HOST=event-bus",
            "SE_EVENT_BUS_PUBLISH_PORT=4442",
            "SE_EVENT_BUS_SUBSCRIBE_PORT=4443",
        ],
        "ports": ["5559:5559"],
    }

    # Distributor
    services["distributor"] = {
        "image": SELENIUM_IMAGES["distributor"],
        "depends_on": ["event-bus", "sessions", "session-queue"],
        "environment": [
            "SE_EVENT_BUS_HOST=event-bus",
            "SE_EVENT_BUS_PUBLISH_PORT=4442",
            "SE_EVENT_BUS_SUBSCRIBE_PORT=4443",
            "SE_SESSIONS_MAP_HOST=sessions",
            "SE_SESSIONS_MAP_PORT=5556",
            "SE_SESSION_QUEUE_HOST=session-queue",
            "SE_SESSION_QUEUE_PORT=5559",
        ],
        "ports": ["5553:5553"],
    }

    # Router
    services["router"] = {
        "image": SELENIUM_IMAGES["router"],
        "depends_on": ["distributor", "sessions", "session-queue"],
        "environment": [
            "SE_DISTRIBUTOR_HOST=distributor",
            "SE_DISTRIBUTOR_PORT=5553",
            "SE_SESSIONS_MAP_HOST=sessions",
            "SE_SESSIONS_MAP_PORT=5556",
            "SE_SESSION_QUEUE_HOST=session-queue",
            "SE_SESSION_QUEUE_PORT=5559",
        ],
        "ports": [f"{config.server.port}:4444"],
    }

    # Nodes
    for browser in browsers:
        image_key = f"node-{browser}"
        service_name = f"{browser}-node"
        node_service: Dict[str, Any] = {
            "image": SELENIUM_IMAGES.get(image_key, SELENIUM_IMAGES["node-chrome"]),
            "depends_on": ["event-bus"],
            "environment": [
                "SE_EVENT_BUS_HOST=event-bus",
                "SE_EVENT_BUS_PUBLISH_PORT=4442",
                "SE_EVENT_BUS_SUBSCRIBE_PORT=4443",
                f"SE_NODE_MAX_SESSIONS={config.node.max_sessions}",
            ],
            "shm_size": "2g",
        }
        if node_replicas > 1:
            node_service["deploy"] = {"replicas": node_replicas}
        services[service_name] = node_service

    return {"version": "3.8", "services": services}
