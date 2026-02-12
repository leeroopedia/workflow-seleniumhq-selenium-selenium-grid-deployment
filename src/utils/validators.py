"""Pre-flight validation for Grid deployment prerequisites.

Checks for required software (Java, Docker) and validates
configuration before attempting to start Grid components.
"""

import logging
import re
import shutil
import subprocess
from typing import List, Optional, Tuple

logger = logging.getLogger(__name__)

MINIMUM_JAVA_VERSION = 17


def validate_prerequisites(mode: str = "jar") -> Tuple[bool, List[str]]:
    """Validate that all prerequisites for Grid deployment are met.

    Args:
        mode: Deployment mode - 'jar' for local JAR, 'docker' for containers.

    Returns:
        Tuple of (all_valid, list_of_error_messages).
    """
    errors = []

    if mode == "jar":
        java_ok, java_msg = validate_java_version()
        if not java_ok:
            errors.append(java_msg)
    elif mode == "docker":
        docker_ok, docker_msg = validate_docker()
        if not docker_ok:
            errors.append(docker_msg)
        compose_ok, compose_msg = validate_docker_compose()
        if not compose_ok:
            errors.append(compose_msg)

    return len(errors) == 0, errors


def validate_java_version() -> Tuple[bool, str]:
    """Check that Java 17+ is available.

    Returns:
        Tuple of (valid, message).
    """
    java_path = shutil.which("java")
    if not java_path:
        return False, "Java not found in PATH. Selenium Grid requires Java 17+."

    version = _get_java_version()
    if version is None:
        return False, "Could not determine Java version. Selenium Grid requires Java 17+."

    if version < MINIMUM_JAVA_VERSION:
        return False, (
            f"Java {version} found, but Selenium Grid requires Java {MINIMUM_JAVA_VERSION}+. "
            f"Please upgrade your Java installation."
        )

    logger.info("Java %d found at %s", version, java_path)
    return True, f"Java {version} found"


def validate_docker() -> Tuple[bool, str]:
    """Check that Docker is available and running.

    Returns:
        Tuple of (valid, message).
    """
    docker_path = shutil.which("docker")
    if not docker_path:
        return False, "Docker not found in PATH. Install Docker to use container deployments."

    try:
        result = subprocess.run(
            ["docker", "info"],
            capture_output=True,
            text=True,
            timeout=10,
        )
        if result.returncode != 0:
            return False, "Docker is installed but not running. Start the Docker daemon."
        return True, "Docker is available and running"
    except subprocess.TimeoutExpired:
        return False, "Docker command timed out. The Docker daemon may be unresponsive."
    except Exception as e:
        return False, f"Docker check failed: {e}"


def validate_docker_compose() -> Tuple[bool, str]:
    """Check that Docker Compose is available.

    Returns:
        Tuple of (valid, message).
    """
    # Try docker compose (v2 plugin)
    try:
        result = subprocess.run(
            ["docker", "compose", "version"],
            capture_output=True,
            text=True,
            timeout=10,
        )
        if result.returncode == 0:
            return True, "Docker Compose (plugin) is available"
    except (subprocess.TimeoutExpired, FileNotFoundError):
        pass

    # Try docker-compose (standalone v1)
    compose_path = shutil.which("docker-compose")
    if compose_path:
        return True, "Docker Compose (standalone) is available"

    return False, (
        "Docker Compose not found. Install the Docker Compose plugin or standalone binary."
    )


def _get_java_version() -> Optional[int]:
    """Extract the major Java version number.

    Returns:
        Major version number (e.g., 17, 21) or None if undetermined.
    """
    try:
        result = subprocess.run(
            ["java", "-version"],
            capture_output=True,
            text=True,
            timeout=10,
        )
        # Java version appears in stderr
        output = result.stderr + result.stdout
        # Match patterns like: "17.0.1", "21", "1.8.0_312"
        match = re.search(r'"(\d+)[\._]', output)
        if match:
            version = int(match.group(1))
            # Handle legacy 1.x versioning (1.8 = Java 8)
            if version == 1:
                match2 = re.search(r'"1\.(\d+)', output)
                if match2:
                    return int(match2.group(1))
            return version
    except (subprocess.TimeoutExpired, FileNotFoundError):
        pass
    return None
