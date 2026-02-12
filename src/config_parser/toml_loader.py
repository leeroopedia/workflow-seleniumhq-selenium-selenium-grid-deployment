"""TOML configuration file loader.

Reads TOML configuration files and merges them with CLI flags and
environment variables following the Selenium Grid precedence order:
  1. Environment variables (highest)
  2. CLI flags
  3. TOML file values
  4. Built-in defaults (lowest)
"""

import logging
import os
from pathlib import Path
from typing import Any, Dict, Optional

import toml

logger = logging.getLogger(__name__)

# Environment variable prefix for Grid config overrides
ENV_PREFIX = "SE_"

# Mapping from TOML section.key to environment variable names
# Follows Selenium Grid conventions
ENV_MAP: Dict[str, str] = {
    "server.port": "SE_PORT",
    "server.host": "SE_HOST",
    "node.max-sessions": "SE_NODE_MAX_SESSIONS",
    "node.session-timeout": "SE_NODE_SESSION_TIMEOUT",
    "node.detect-drivers": "SE_NODE_DETECT_DRIVERS",
    "distributor.healthcheck-interval": "SE_DISTRIBUTOR_HEALTHCHECK_INTERVAL",
    "distributor.reject-unsupported-caps": "SE_REJECT_UNSUPPORTED_CAPS",
    "sessionqueue.session-request-timeout": "SE_SESSION_REQUEST_TIMEOUT",
    "sessionqueue.session-retry-interval": "SE_SESSION_RETRY_INTERVAL",
    "events.publish": "SE_EVENT_BUS_PUBLISH",
    "events.subscribe": "SE_EVENT_BUS_SUBSCRIBE",
    "events.bind": "SE_EVENT_BUS_BIND",
    "router.disable-ui": "SE_DISABLE_UI",
}


def load_toml_config(config_path: Path) -> Dict[str, Any]:
    """Load a TOML configuration file.

    Args:
        config_path: Path to the TOML file.

    Returns:
        Parsed configuration as a nested dictionary.

    Raises:
        FileNotFoundError: If the config file does not exist.
        toml.TomlDecodeError: If the file contains invalid TOML.
    """
    if not config_path.exists():
        raise FileNotFoundError(f"Configuration file not found: {config_path}")

    logger.info("Loading configuration from %s", config_path)
    config = toml.load(str(config_path))
    logger.debug("Loaded config sections: %s", list(config.keys()))
    return config


def apply_env_overrides(config: Dict[str, Any]) -> Dict[str, Any]:
    """Apply environment variable overrides to configuration.

    Environment variables take the highest precedence in the
    configuration hierarchy, matching Selenium Grid behavior.

    Args:
        config: Base configuration dictionary to override.

    Returns:
        Configuration with environment overrides applied.
    """
    for toml_key, env_var in ENV_MAP.items():
        env_value = os.environ.get(env_var)
        if env_value is None:
            continue

        section, key = toml_key.split(".", 1)
        if section not in config:
            config[section] = {}

        config[section][key] = _coerce_type(env_value, config.get(section, {}).get(key))
        logger.debug("Environment override: %s=%s (from %s)", toml_key, env_value, env_var)

    return config


def apply_cli_overrides(
    config: Dict[str, Any], cli_args: Dict[str, Any]
) -> Dict[str, Any]:
    """Apply CLI argument overrides to configuration.

    CLI arguments have second-highest precedence, below environment
    variables but above TOML file values.

    Args:
        config: Base configuration dictionary.
        cli_args: Parsed CLI arguments as section.key -> value.

    Returns:
        Configuration with CLI overrides applied.
    """
    for key, value in cli_args.items():
        if value is None:
            continue
        if "." in key:
            section, option = key.split(".", 1)
        else:
            section, option = "server", key

        if section not in config:
            config[section] = {}
        config[section][option] = value
        logger.debug("CLI override: [%s] %s = %s", section, option, value)

    return config


def _coerce_type(value: str, reference: Optional[Any] = None) -> Any:
    """Coerce a string environment variable to the appropriate type.

    Uses the reference value's type as a hint when available.

    Args:
        value: String value to coerce.
        reference: Optional reference value for type inference.

    Returns:
        Coerced value matching the expected type.
    """
    if reference is not None:
        if isinstance(reference, bool):
            return value.lower() in ("true", "1", "yes")
        if isinstance(reference, int):
            try:
                return int(value)
            except ValueError:
                return value
        if isinstance(reference, float):
            try:
                return float(value)
            except ValueError:
                return value

    # Auto-detect common types
    if value.lower() in ("true", "false"):
        return value.lower() == "true"
    try:
        return int(value)
    except ValueError:
        pass
    try:
        return float(value)
    except ValueError:
        pass
    return value
