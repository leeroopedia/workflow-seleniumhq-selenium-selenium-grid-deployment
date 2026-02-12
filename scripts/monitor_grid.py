#!/usr/bin/env python3
"""Monitor a running Selenium Grid instance.

Queries the Grid's /status and GraphQL endpoints to display
node availability, active sessions, and queue status.

Usage:
    # One-time status check
    python scripts/monitor_grid.py http://localhost:4444

    # Continuous monitoring
    python scripts/monitor_grid.py http://localhost:4444 --watch --interval 10

    # JSON output
    python scripts/monitor_grid.py http://localhost:4444 --json

    # See all options
    python scripts/monitor_grid.py --help
"""

import argparse
import json
import logging
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.monitoring.status_checker import GridStatusChecker, GridStatus

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
)
logger = logging.getLogger(__name__)


def format_status(status: GridStatus) -> str:
    """Format Grid status for human-readable display.

    Args:
        status: Parsed Grid status.

    Returns:
        Formatted multi-line string.
    """
    lines = [
        "=" * 60,
        f"  Grid Status: {'READY' if status.ready else 'NOT READY'}",
        f"  Message: {status.message}",
        "-" * 60,
        f"  Nodes: {len(status.nodes)}",
        f"  Total Slots: {status.total_slots}",
        f"  Active Sessions: {status.active_sessions}",
        f"  Available Slots: {status.available_slots}",
    ]

    if status.nodes:
        lines.append("-" * 60)
        lines.append("  Node Details:")
        for node in status.nodes:
            lines.append(f"    [{node.status.upper()}] {node.uri}")
            lines.append(f"      ID: {node.node_id}")
            lines.append(
                f"      Sessions: {len(node.sessions)}/{node.max_sessions}"
            )
            if node.stereotypes:
                browsers = [
                    s.get("browserName", "unknown")
                    for s in node.stereotypes
                ]
                lines.append(f"      Browsers: {', '.join(browsers)}")

    lines.append("=" * 60)
    return "\n".join(lines)


def status_to_dict(status: GridStatus) -> dict:
    """Convert GridStatus to a JSON-serializable dict.

    Args:
        status: Parsed Grid status.

    Returns:
        Dictionary representation.
    """
    return {
        "ready": status.ready,
        "message": status.message,
        "total_slots": status.total_slots,
        "active_sessions": status.active_sessions,
        "available_slots": status.available_slots,
        "nodes": [
            {
                "id": n.node_id,
                "uri": n.uri,
                "status": n.status,
                "max_sessions": n.max_sessions,
                "slot_count": n.slot_count,
                "active_sessions": len(n.sessions),
            }
            for n in status.nodes
        ],
    }


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Monitor a Selenium Grid instance.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  %(prog)s http://localhost:4444
  %(prog)s http://grid.example.com:4444 --watch --interval 5
  %(prog)s http://localhost:4444 --json
  %(prog)s http://localhost:4444 --sessions
        """,
    )

    parser.add_argument(
        "grid_url",
        help="Grid URL (e.g., http://localhost:4444)",
    )
    parser.add_argument(
        "--watch",
        action="store_true",
        help="Continuously monitor (Ctrl+C to stop)",
    )
    parser.add_argument(
        "--interval",
        type=int,
        default=10,
        help="Watch interval in seconds (default: 10)",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        dest="json_output",
        help="Output in JSON format",
    )
    parser.add_argument(
        "--sessions",
        action="store_true",
        help="Show active session details via GraphQL",
    )
    parser.add_argument(
        "--queue",
        action="store_true",
        help="Show session queue status via GraphQL",
    )
    parser.add_argument(
        "--timeout",
        type=int,
        default=10,
        help="HTTP request timeout in seconds (default: 10)",
    )

    args = parser.parse_args()
    checker = GridStatusChecker(args.grid_url, timeout=args.timeout)

    if args.sessions:
        sessions = checker.get_sessions()
        if args.json_output:
            print(json.dumps(sessions, indent=2))
        else:
            if not sessions:
                print("No active sessions.")
            else:
                for s in sessions:
                    print(f"  Session: {s.get('id', 'N/A')}")
                    print(f"    Node: {s.get('nodeUri', 'N/A')}")
                    print(f"    Duration: {s.get('sessionDurationMillis', 0)}ms")
                    print()
        return

    if args.queue:
        queue_info = checker.get_queue_info()
        if args.json_output:
            print(json.dumps(queue_info, indent=2))
        else:
            print(f"Queue Size: {queue_info.get('sessionQueueSize', 0)}")
            print(f"Max Sessions: {queue_info.get('maxSession', 0)}")
            print(f"Node Count: {queue_info.get('nodeCount', 0)}")
            print(f"Session Count: {queue_info.get('sessionCount', 0)}")
        return

    if args.watch:
        logger.info("Monitoring Grid at %s (interval: %ds)", args.grid_url, args.interval)
        try:
            for status in checker.watch(interval=args.interval):
                if args.json_output:
                    print(json.dumps(status_to_dict(status)))
                else:
                    print(format_status(status))
        except KeyboardInterrupt:
            print("\nMonitoring stopped.")
    else:
        try:
            status = checker.get_status()
            if args.json_output:
                print(json.dumps(status_to_dict(status), indent=2))
            else:
                print(format_status(status))
            sys.exit(0 if status.ready else 1)
        except ConnectionError as e:
            logger.error("%s", e)
            sys.exit(1)


if __name__ == "__main__":
    main()
