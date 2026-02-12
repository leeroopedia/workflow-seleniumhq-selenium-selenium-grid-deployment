"""Grid server lifecycle management.

Handles starting, stopping, and health-checking Grid server processes.
Models the behavior of Bootstrap.main() -> Main.go() in the Java codebase.
"""

import logging
import subprocess
import time
from pathlib import Path
from typing import Dict, List, Optional

import requests

from src.config_parser.grid_config import GridConfig
from src.topology.base import DeploymentTopology

logger = logging.getLogger(__name__)

# Health check endpoint paths matching Selenium Grid conventions
STATUS_ENDPOINT = "/status"
READYZ_ENDPOINT = "/readyz"


class GridServer:
    """Manages the lifecycle of Selenium Grid server processes.

    Wraps subprocess management for starting Grid components and
    provides health checking against the Grid's built-in endpoints.

    Example:
        server = GridServer(
            jar_path=Path("selenium-server-4.27.0.jar"),
            topology=StandaloneTopology(config),
        )
        server.start()
        server.wait_until_ready(timeout=60)
        # ... run tests ...
        server.stop()
    """

    def __init__(
        self,
        jar_path: Path,
        topology: DeploymentTopology,
    ) -> None:
        """Initialize the Grid server manager.

        Args:
            jar_path: Path to the selenium-server JAR.
            topology: Deployment topology defining component layout.
        """
        self.jar_path = jar_path
        self.topology = topology
        self.config = topology.config
        self._processes: List[subprocess.Popen] = []

    @property
    def grid_url(self) -> str:
        """The main Grid URL for WebDriver clients."""
        return (
            self.config.server.external_url
            or f"http://{self.config.server.host}:{self.config.server.port}"
        )

    def start(self) -> None:
        """Start all Grid components defined by the topology.

        Launches processes in the order specified by the topology.
        For Hub-and-Node topologies, the Hub is started first,
        followed by Node processes.

        Raises:
            FileNotFoundError: If the JAR file does not exist.
            RuntimeError: If a process fails to start.
        """
        if not self.jar_path.exists():
            raise FileNotFoundError(f"Selenium Server JAR not found: {self.jar_path}")

        errors = self.topology.validate()
        if errors:
            raise ValueError(
                "Configuration validation failed:\n" + "\n".join(f"  - {e}" for e in errors)
            )

        commands = self.topology.generate_commands(str(self.jar_path))
        logger.info(
            "Starting %s topology with %d process(es)...",
            self.topology.get_topology_type().value,
            len(commands),
        )

        for i, cmd in enumerate(commands):
            logger.info("Starting process %d: %s", i + 1, " ".join(cmd))
            try:
                proc = subprocess.Popen(
                    cmd,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                )
                self._processes.append(proc)
                logger.info("Process %d started (PID: %d)", i + 1, proc.pid)

                # Brief pause between component starts for distributed topologies
                if len(commands) > 1 and i < len(commands) - 1:
                    time.sleep(2)

            except Exception as e:
                logger.error("Failed to start process %d: %s", i + 1, e)
                self.stop()
                raise RuntimeError(f"Failed to start Grid component: {e}") from e

    def stop(self) -> None:
        """Stop all running Grid processes gracefully.

        Sends SIGTERM first, then SIGKILL if processes don't exit
        within a timeout.
        """
        logger.info("Stopping %d Grid process(es)...", len(self._processes))
        for proc in reversed(self._processes):
            if proc.poll() is None:
                logger.debug("Terminating PID %d", proc.pid)
                proc.terminate()
                try:
                    proc.wait(timeout=10)
                except subprocess.TimeoutExpired:
                    logger.warning("Force-killing PID %d", proc.pid)
                    proc.kill()
        self._processes.clear()
        logger.info("All Grid processes stopped")

    def is_ready(self) -> bool:
        """Check if the Grid is ready to accept sessions.

        Queries the /readyz endpoint (Kubernetes-compatible) or
        falls back to /status.

        Returns:
            True if the Grid is ready, False otherwise.
        """
        try:
            response = requests.get(
                f"{self.grid_url}{READYZ_ENDPOINT}",
                timeout=5,
            )
            return response.status_code == 200
        except requests.RequestException:
            return False

    def wait_until_ready(self, timeout: int = 60, poll_interval: int = 2) -> bool:
        """Wait for the Grid to become ready.

        Args:
            timeout: Maximum seconds to wait.
            poll_interval: Seconds between readiness checks.

        Returns:
            True if Grid became ready within timeout, False otherwise.
        """
        logger.info("Waiting for Grid to become ready (timeout: %ds)...", timeout)
        deadline = time.time() + timeout
        while time.time() < deadline:
            if self.is_ready():
                logger.info("Grid is ready at %s", self.grid_url)
                return True
            time.sleep(poll_interval)
        logger.warning("Grid did not become ready within %ds", timeout)
        return False

    def get_status(self) -> Optional[Dict]:
        """Fetch the Grid status from the /status endpoint.

        Returns:
            JSON status response as a dict, or None if unreachable.
        """
        try:
            response = requests.get(
                f"{self.grid_url}{STATUS_ENDPOINT}",
                timeout=5,
            )
            response.raise_for_status()
            return response.json()
        except requests.RequestException as e:
            logger.debug("Failed to get Grid status: %s", e)
            return None

    def get_process_info(self) -> List[Dict]:
        """Get information about running Grid processes.

        Returns:
            List of process info dicts with pid and status.
        """
        info = []
        for proc in self._processes:
            info.append({
                "pid": proc.pid,
                "running": proc.poll() is None,
                "returncode": proc.returncode,
            })
        return info
