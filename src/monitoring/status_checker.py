"""Grid status monitoring and health checking.

Provides structured access to the Grid's /status endpoint and GraphQL
API for monitoring node availability, session counts, and queue depth.
"""

import logging
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

import requests

logger = logging.getLogger(__name__)


@dataclass
class NodeInfo:
    """Information about a Grid Node."""

    node_id: str
    uri: str
    status: str
    max_sessions: int
    slot_count: int
    stereotypes: List[Dict[str, Any]] = field(default_factory=list)
    sessions: List[Dict[str, Any]] = field(default_factory=list)


@dataclass
class GridStatus:
    """Parsed Grid status response."""

    ready: bool
    message: str
    nodes: List[NodeInfo] = field(default_factory=list)

    @property
    def total_slots(self) -> int:
        return sum(n.slot_count for n in self.nodes)

    @property
    def active_sessions(self) -> int:
        return sum(len(n.sessions) for n in self.nodes)

    @property
    def available_slots(self) -> int:
        return self.total_slots - self.active_sessions


class GridStatusChecker:
    """Monitors Selenium Grid health via HTTP endpoints.

    Queries the /status endpoint (JSON) and optionally the GraphQL
    API at /graphql for detailed session and node information.

    Example:
        checker = GridStatusChecker("http://localhost:4444")
        status = checker.get_status()
        print(f"Grid ready: {status.ready}")
        print(f"Available slots: {status.available_slots}")

        # Continuous monitoring
        for status in checker.watch(interval=10):
            print(f"Sessions: {status.active_sessions}/{status.total_slots}")
    """

    def __init__(self, grid_url: str, timeout: int = 10) -> None:
        """Initialize the status checker.

        Args:
            grid_url: Base URL of the Grid (e.g., http://localhost:4444).
            timeout: HTTP request timeout in seconds.
        """
        self.grid_url = grid_url.rstrip("/")
        self.timeout = timeout

    def get_status(self) -> GridStatus:
        """Fetch and parse the Grid status.

        Returns:
            GridStatus with node and session information.

        Raises:
            ConnectionError: If the Grid is unreachable.
        """
        try:
            response = requests.get(
                f"{self.grid_url}/status",
                timeout=self.timeout,
            )
            response.raise_for_status()
            data = response.json()
        except requests.ConnectionError as e:
            raise ConnectionError(
                f"Cannot connect to Grid at {self.grid_url}: {e}"
            ) from e
        except requests.RequestException as e:
            raise ConnectionError(
                f"Error querying Grid status: {e}"
            ) from e

        return self._parse_status(data)

    def is_ready(self) -> bool:
        """Quick readiness check via /readyz endpoint.

        Returns:
            True if Grid is ready to accept sessions.
        """
        try:
            response = requests.get(
                f"{self.grid_url}/readyz",
                timeout=self.timeout,
            )
            return response.status_code == 200
        except requests.RequestException:
            return False

    def get_sessions(self) -> List[Dict[str, Any]]:
        """Query active sessions via GraphQL.

        Returns:
            List of active session details.
        """
        query = """
        {
            sessionsInfo {
                sessions {
                    id
                    capabilities
                    startTime
                    uri
                    nodeId
                    nodeUri
                    sessionDurationMillis
                }
            }
        }
        """
        return self._graphql_query(query).get("sessionsInfo", {}).get("sessions", [])

    def get_queue_info(self) -> Dict[str, Any]:
        """Query session queue status via GraphQL.

        Returns:
            Queue information including size and request details.
        """
        query = """
        {
            grid {
                sessionQueueSize
                maxSession
                nodeCount
                sessionCount
            }
        }
        """
        return self._graphql_query(query).get("grid", {})

    def watch(self, interval: int = 10, max_iterations: Optional[int] = None):
        """Generator that yields Grid status at regular intervals.

        Args:
            interval: Seconds between status checks.
            max_iterations: Maximum number of checks (None for infinite).

        Yields:
            GridStatus on each check.
        """
        import time

        count = 0
        while max_iterations is None or count < max_iterations:
            try:
                yield self.get_status()
            except ConnectionError as e:
                logger.warning("Status check failed: %s", e)
                yield GridStatus(ready=False, message=str(e))
            count += 1
            if max_iterations is None or count < max_iterations:
                time.sleep(interval)

    def _graphql_query(self, query: str) -> Dict[str, Any]:
        """Execute a GraphQL query against the Grid.

        Args:
            query: GraphQL query string.

        Returns:
            Parsed response data.
        """
        try:
            response = requests.post(
                f"{self.grid_url}/graphql",
                json={"query": query},
                timeout=self.timeout,
            )
            response.raise_for_status()
            result = response.json()
            return result.get("data", {})
        except requests.RequestException as e:
            logger.debug("GraphQL query failed: %s", e)
            return {}

    @staticmethod
    def _parse_status(data: Dict[str, Any]) -> GridStatus:
        """Parse the raw /status JSON response into a GridStatus.

        Args:
            data: Raw JSON response from /status.

        Returns:
            Parsed GridStatus object.
        """
        value = data.get("value", data)
        ready = value.get("ready", False)
        message = value.get("message", "")

        nodes = []
        for node_data in value.get("nodes", []):
            node = NodeInfo(
                node_id=node_data.get("id", ""),
                uri=node_data.get("uri", ""),
                status=node_data.get("status", "unknown"),
                max_sessions=node_data.get("maxSessions", 0),
                slot_count=len(node_data.get("slots", [])),
                stereotypes=node_data.get("stereotypes", []),
                sessions=[
                    s.get("session", {})
                    for s in node_data.get("slots", [])
                    if s.get("session")
                ],
            )
            nodes.append(node)

        return GridStatus(ready=ready, message=message, nodes=nodes)
