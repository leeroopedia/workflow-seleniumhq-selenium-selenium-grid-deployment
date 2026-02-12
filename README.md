# Selenium Grid Deployment

> Automate the deployment and monitoring of Selenium Grid for distributed browser test execution across multiple machines and topologies.

## Overview

### What is this?

Selenium Grid is the distributed test infrastructure built into the Selenium project. It lets you run browser tests on remote machines by routing WebDriver session requests to nodes that match the desired browser capabilities. This toolkit automates the deployment, configuration, and monitoring of Selenium Grid instances.

### Why use this?

Setting up Selenium Grid involves choosing a topology, writing configuration files, launching multiple processes in the right order, and monitoring health. Without automation, this means manually crafting TOML configs, remembering CLI flags, and writing custom health-check scripts. This toolkit handles all of that through a single command.

### When to use this?

Use this when you need to:

- Run browser tests across multiple machines or browsers simultaneously
- Scale test execution beyond a single machine
- Centralize browser infrastructure for a team
- Integrate browser testing into CI/CD pipelines with remote execution
- Generate Docker Compose files for containerized Grid deployments

**Example use cases:**
- Deploy a standalone Grid for local development with one command
- Generate Hub-and-Node Docker Compose for a CI/CD pipeline with Chrome, Firefox, and Edge
- Monitor a production Grid's node availability and session queue depth
- Create TOML configuration files with validated defaults for different topologies

---

## Quick Start

### Prerequisites

- Python 3.10+
- Java 17+ (for JAR-based deployments)
- Docker and Docker Compose (for container deployments)

### Installation

```bash
git clone https://github.com/leeroopedia/workflow-seleniumhq-selenium-selenium-grid-deployment.git
cd workflow-seleniumhq-selenium-selenium-grid-deployment
pip install -r requirements.txt
```

### Basic Usage

```bash
# Generate a standalone Docker Compose file and start it
python scripts/deploy_grid.py standalone --docker --output docker-compose.yaml
docker compose up -d

# Generate TOML configuration for Hub-and-Node topology
python scripts/generate_config.py hub-node --output hub.toml --node-config node.toml

# Monitor a running Grid
python scripts/monitor_grid.py http://localhost:4444

# Deploy standalone with a local JAR (dry-run to preview commands)
python scripts/deploy_grid.py standalone --jar selenium-server-4.27.0.jar --dry-run
```

---

## Project Structure

```
workflow-seleniumhq-selenium-selenium-grid-deployment/
├── README.md
├── requirements.txt
├── .gitignore
├── config/                              # Pre-built configuration templates
│   ├── standalone.toml                  # All-in-one Grid config
│   ├── hub.toml                         # Hub component config
│   ├── node.toml                        # Node component config
│   ├── docker-compose.standalone.yaml   # Standalone Docker Compose
│   └── docker-compose.hub-node.yaml     # Hub-and-Node Docker Compose
├── src/                                 # Core library
│   ├── config_parser/                   # Configuration loading and merging
│   │   ├── toml_loader.py              # TOML parsing with env/CLI overrides
│   │   └── grid_config.py             # Typed configuration model
│   ├── topology/                        # Deployment topology definitions
│   │   ├── base.py                     # Abstract topology interface
│   │   ├── standalone.py              # All-in-one topology
│   │   ├── hub_node.py               # Hub with remote Nodes
│   │   └── distributed.py            # Fully distributed components
│   ├── components/                      # Grid component lifecycle
│   │   ├── jar_resolver.py            # JAR file resolution and download
│   │   └── grid_server.py            # Process management and health checks
│   ├── monitoring/                      # Grid status monitoring
│   │   └── status_checker.py          # /status and GraphQL querying
│   └── utils/                           # Shared utilities
│       ├── docker_compose.py           # Docker Compose YAML generation
│       └── validators.py              # Prerequisite validation
├── scripts/                             # CLI entry points
│   ├── deploy_grid.py                  # Main deployment script
│   ├── monitor_grid.py                # Grid monitoring script
│   └── generate_config.py            # Configuration file generator
└── tests/                               # Test suite
    ├── test_config.py                  # Configuration parsing tests
    ├── test_topology.py               # Topology generation tests
    └── test_docker_compose.py         # Docker Compose output tests
```

**Why this structure?** Grid deployment is an infrastructure orchestration concern. The code is organized by responsibility: configuration parsing, topology selection (matching Grid's Standalone/Hub/Distributed modes), component lifecycle management, and monitoring. This mirrors how the actual Selenium Grid Java codebase separates `commands/`, `router/`, `distributor/`, and `config/` packages.

---

## Configuration

Configuration follows the same precedence order as Selenium Grid itself:

1. **Environment variables** (highest priority) -- `SE_PORT`, `SE_NODE_MAX_SESSIONS`, etc.
2. **CLI arguments** -- `--port 4444`, `--max-sessions 8`
3. **TOML file values** -- `config/standalone.toml`
4. **Built-in defaults** (lowest priority)

### Key Parameters

| Parameter | Description | Default |
|-----------|-------------|---------|
| `server.port` | Grid HTTP port | `4444` |
| `server.host` | Bind address | `0.0.0.0` |
| `node.max-sessions` | Max concurrent browser sessions per node | `4` |
| `node.session-timeout` | Session idle timeout (seconds) | `300` |
| `distributor.healthcheck-interval` | Node health check interval (seconds) | `120` |
| `sessionqueue.session-request-timeout` | Queue request timeout (seconds) | `300` |
| `router.disable-ui` | Disable the Grid web UI | `false` |

### TOML Configuration Example

```toml
[server]
port = 4444
host = "0.0.0.0"
max-threads = 24

[node]
max-sessions = 4
session-timeout = 300
detect-drivers = true

[distributor]
healthcheck-interval = 120
reject-unsupported-caps = false

[sessionqueue]
session-request-timeout = 300
session-retry-interval = 5
```

---

## Detailed Usage

### Step-by-Step Guide

#### 1. Choose a Deployment Topology

| Topology | Use Case | Components |
|----------|----------|------------|
| **Standalone** | Local dev, small teams | All-in-one process |
| **Hub-and-Node** | Medium scale, multiple machines | Hub + remote Nodes |
| **Distributed** | Production, maximum flexibility | Each role is a separate process |

#### 2. Generate Configuration

```bash
# Standalone TOML
python scripts/generate_config.py standalone --output my-grid.toml

# Hub-and-Node with Docker Compose
python scripts/generate_config.py hub-node --docker --browsers chrome firefox edge --output docker-compose.yaml

# Distributed TOML with custom settings
python scripts/generate_config.py distributed --port 5000 --max-sessions 8 --output grid.toml
```

#### 3. Deploy

```bash
# Option A: Docker Compose (recommended for most users)
python scripts/deploy_grid.py hub-node --docker --browsers chrome firefox --output docker-compose.yaml
docker compose up -d

# Option B: Local JAR
python scripts/deploy_grid.py standalone --jar selenium-server-4.27.0.jar

# Option C: Dry-run to preview commands
python scripts/deploy_grid.py distributed --jar selenium-server-4.27.0.jar --dry-run
```

#### 4. Monitor

```bash
# One-time status check
python scripts/monitor_grid.py http://localhost:4444

# Continuous monitoring
python scripts/monitor_grid.py http://localhost:4444 --watch --interval 5

# JSON output for scripting
python scripts/monitor_grid.py http://localhost:4444 --json

# Query active sessions
python scripts/monitor_grid.py http://localhost:4444 --sessions

# Check queue status
python scripts/monitor_grid.py http://localhost:4444 --queue
```

### Advanced Options

```bash
# Deploy with custom port and session limits
python scripts/deploy_grid.py standalone --port 8080 --max-sessions 8

# Hub-and-Node with 3 nodes
python scripts/deploy_grid.py hub-node --nodes 3 --browsers chrome firefox

# Use environment variables for Docker
export SE_NODE_MAX_SESSIONS=8
export SE_SESSION_REQUEST_TIMEOUT=600
python scripts/deploy_grid.py standalone --docker --output docker-compose.yaml

# Specify Selenium Server version for auto-download
python scripts/deploy_grid.py standalone --version 4.27.0
```

---

## Development

### Running Tests

```bash
pip install pytest
pytest tests/ -v
```

### Code Style

The project uses standard Python conventions with type hints on all function signatures. Run type checking with:

```bash
pip install mypy
mypy src/
```

---

## References

- [Selenium Grid Documentation](https://www.selenium.dev/documentation/grid/)
- [Selenium Source Repository](https://github.com/SeleniumHQ/selenium)
- [Selenium Docker Images](https://github.com/SeleniumHQ/docker-selenium)
- [Grid Architecture Overview](https://www.selenium.dev/documentation/grid/architecture/)

---

## License

This project is provided under the Apache License 2.0, consistent with the Selenium project.
