"""Tests for Docker Compose generation."""

import yaml

from src.config_parser.grid_config import GridConfig
from src.topology.base import TopologyType
from src.utils.docker_compose import generate_docker_compose


class TestDockerCompose:
    def test_standalone_compose(self) -> None:
        config = GridConfig.from_defaults()
        output = generate_docker_compose(TopologyType.STANDALONE, config)
        parsed = yaml.safe_load(output)
        assert "services" in parsed
        assert "selenium-standalone" in parsed["services"]
        service = parsed["services"]["selenium-standalone"]
        assert "selenium/standalone-chrome" in service["image"]

    def test_hub_node_compose(self) -> None:
        config = GridConfig.from_defaults()
        output = generate_docker_compose(
            TopologyType.HUB_NODE, config, browsers=["chrome", "firefox"]
        )
        parsed = yaml.safe_load(output)
        services = parsed["services"]
        assert "selenium-hub" in services
        assert "chrome-node" in services
        assert "firefox-node" in services

    def test_distributed_compose(self) -> None:
        config = GridConfig.from_defaults()
        output = generate_docker_compose(TopologyType.DISTRIBUTED, config)
        parsed = yaml.safe_load(output)
        services = parsed["services"]
        assert "event-bus" in services
        assert "sessions" in services
        assert "session-queue" in services
        assert "distributor" in services
        assert "router" in services

    def test_custom_port(self) -> None:
        config = GridConfig.from_defaults()
        config.server.port = 8080
        output = generate_docker_compose(TopologyType.STANDALONE, config)
        parsed = yaml.safe_load(output)
        ports = parsed["services"]["selenium-standalone"]["ports"]
        assert "8080:4444" in ports

    def test_node_replicas(self) -> None:
        config = GridConfig.from_defaults()
        output = generate_docker_compose(
            TopologyType.HUB_NODE, config, node_replicas=3
        )
        parsed = yaml.safe_load(output)
        chrome_node = parsed["services"]["chrome-node"]
        assert chrome_node["deploy"]["replicas"] == 3
