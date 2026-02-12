"""Tests for deployment topologies."""

import pytest

from src.config_parser.grid_config import GridConfig
from src.topology.base import TopologyType
from src.topology.standalone import StandaloneTopology
from src.topology.hub_node import HubNodeTopology
from src.topology.distributed import DistributedTopology


class TestStandaloneTopology:
    def test_topology_type(self) -> None:
        config = GridConfig.from_defaults()
        topo = StandaloneTopology(config)
        assert topo.get_topology_type() == TopologyType.STANDALONE

    def test_components(self) -> None:
        config = GridConfig.from_defaults()
        topo = StandaloneTopology(config)
        components = topo.get_components()
        assert "router" in components
        assert "distributor" in components
        assert "node" in components

    def test_generate_single_command(self) -> None:
        config = GridConfig.from_defaults()
        topo = StandaloneTopology(config)
        commands = topo.generate_commands("/path/to/selenium.jar")
        assert len(commands) == 1
        cmd = commands[0]
        assert "standalone" in cmd
        assert "--port" in cmd
        assert "4444" in cmd

    def test_docker_env(self) -> None:
        config = GridConfig.from_defaults()
        topo = StandaloneTopology(config)
        env = topo.generate_docker_env()
        assert "selenium-standalone" in env
        assert "SE_NODE_MAX_SESSIONS" in env["selenium-standalone"]

    def test_validate_valid(self) -> None:
        config = GridConfig.from_defaults()
        topo = StandaloneTopology(config)
        errors = topo.validate()
        assert len(errors) == 0

    def test_validate_invalid_port(self) -> None:
        config = GridConfig.from_defaults()
        config.server.port = -1
        topo = StandaloneTopology(config)
        errors = topo.validate()
        assert len(errors) > 0

    def test_describe(self) -> None:
        config = GridConfig.from_defaults()
        topo = StandaloneTopology(config)
        desc = topo.describe()
        assert "standalone" in desc.lower()


class TestHubNodeTopology:
    def test_topology_type(self) -> None:
        config = GridConfig.from_defaults()
        topo = HubNodeTopology(config)
        assert topo.get_topology_type() == TopologyType.HUB_NODE

    def test_generates_hub_plus_node_commands(self) -> None:
        config = GridConfig.from_defaults()
        topo = HubNodeTopology(config, node_count=2)
        commands = topo.generate_commands("/path/to/selenium.jar")
        # 1 hub + 2 nodes
        assert len(commands) == 3
        assert "hub" in commands[0]
        assert "node" in commands[1]
        assert "node" in commands[2]

    def test_multi_browser(self) -> None:
        config = GridConfig.from_defaults()
        topo = HubNodeTopology(config, browsers=["chrome", "firefox"])
        components = topo.get_components()
        assert "node-chrome" in components
        assert "node-firefox" in components

    def test_docker_env_includes_all_browsers(self) -> None:
        config = GridConfig.from_defaults()
        topo = HubNodeTopology(config, browsers=["chrome", "firefox"])
        env = topo.generate_docker_env()
        assert "selenium-hub" in env
        assert "chrome-node" in env
        assert "firefox-node" in env

    def test_validate_unsupported_browser(self) -> None:
        config = GridConfig.from_defaults()
        topo = HubNodeTopology(config, browsers=["opera"])
        errors = topo.validate()
        assert any("opera" in e.lower() for e in errors)


class TestDistributedTopology:
    def test_topology_type(self) -> None:
        config = GridConfig.from_defaults()
        topo = DistributedTopology(config)
        assert topo.get_topology_type() == TopologyType.DISTRIBUTED

    def test_generates_all_component_commands(self) -> None:
        config = GridConfig.from_defaults()
        topo = DistributedTopology(config, node_count=1)
        commands = topo.generate_commands("/path/to/selenium.jar")
        # event-bus + sessions + sessionqueue + distributor + router + 1 node
        assert len(commands) == 6

    def test_components_include_all_roles(self) -> None:
        config = GridConfig.from_defaults()
        topo = DistributedTopology(config)
        components = topo.get_components()
        assert "event-bus" in components
        assert "session-map" in components
        assert "session-queue" in components
        assert "distributor" in components
        assert "router" in components

    def test_docker_env_for_all_services(self) -> None:
        config = GridConfig.from_defaults()
        topo = DistributedTopology(config)
        env = topo.generate_docker_env()
        assert "event-bus" in env
        assert "sessions" in env
        assert "distributor" in env
        assert "router" in env
        assert "node" in env
