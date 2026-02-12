"""Tests for Grid configuration parsing."""

import os
import tempfile
from pathlib import Path

import pytest

from src.config_parser.grid_config import GridConfig, ServerConfig, NodeConfig
from src.config_parser.toml_loader import load_toml_config, apply_env_overrides, _coerce_type


class TestTomlLoader:
    def test_load_valid_toml(self, tmp_path: Path) -> None:
        toml_file = tmp_path / "test.toml"
        toml_file.write_text('[server]\nport = 5555\nhost = "127.0.0.1"\n')
        config = load_toml_config(toml_file)
        assert config["server"]["port"] == 5555
        assert config["server"]["host"] == "127.0.0.1"

    def test_load_missing_file(self) -> None:
        with pytest.raises(FileNotFoundError):
            load_toml_config(Path("/nonexistent/file.toml"))

    def test_env_overrides(self) -> None:
        config = {"server": {"port": 4444}, "node": {"max-sessions": 4}}
        os.environ["SE_PORT"] = "9999"
        try:
            result = apply_env_overrides(config)
            assert result["server"]["port"] == 9999
        finally:
            del os.environ["SE_PORT"]

    def test_coerce_type_bool(self) -> None:
        assert _coerce_type("true", True) is True
        assert _coerce_type("false", True) is False
        assert _coerce_type("1", True) is True

    def test_coerce_type_int(self) -> None:
        assert _coerce_type("42", 0) == 42

    def test_coerce_type_auto(self) -> None:
        assert _coerce_type("true") is True
        assert _coerce_type("42") == 42
        assert _coerce_type("hello") == "hello"


class TestGridConfig:
    def test_defaults(self) -> None:
        config = GridConfig.from_defaults()
        assert config.server.port == 4444
        assert config.server.host == "0.0.0.0"
        assert config.node.max_sessions == 4
        assert config.node.session_timeout == 300

    def test_from_toml(self, tmp_path: Path) -> None:
        toml_file = tmp_path / "grid.toml"
        toml_file.write_text(
            '[server]\nport = 8080\nhost = "localhost"\n\n'
            "[node]\nmax-sessions = 8\nsession-timeout = 600\n"
        )
        config = GridConfig.from_toml(toml_file)
        assert config.server.port == 8080
        assert config.server.host == "localhost"
        assert config.node.max_sessions == 8
        assert config.node.session_timeout == 600

    def test_cli_overrides(self, tmp_path: Path) -> None:
        toml_file = tmp_path / "grid.toml"
        toml_file.write_text("[server]\nport = 4444\n")
        config = GridConfig.from_toml(
            toml_file, cli_overrides={"server.port": 9999}
        )
        assert config.server.port == 9999

    def test_to_cli_args(self) -> None:
        config = GridConfig.from_defaults()
        args = config.to_cli_args()
        assert "--port" in args
        assert "4444" in args
        assert "--host" in args
        assert "0.0.0.0" in args

    def test_to_env_dict(self) -> None:
        config = GridConfig.from_defaults()
        env = config.to_env_dict()
        assert env["SE_PORT"] == "4444"
        assert env["SE_NODE_MAX_SESSIONS"] == "4"
