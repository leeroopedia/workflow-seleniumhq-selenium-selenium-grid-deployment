"""Selenium Server JAR resolution and download.

Handles locating or downloading the selenium-server JAR needed to
run Grid components. Supports local paths, version-based downloads
from Maven Central, and Bazel-built artifacts.
"""

import logging
import os
import re
import urllib.request
from pathlib import Path
from typing import Optional

logger = logging.getLogger(__name__)

MAVEN_CENTRAL_URL = (
    "https://repo1.maven.org/maven2/org/seleniumhq/selenium/selenium-server"
)
DEFAULT_VERSION = "4.27.0"


class JarResolver:
    """Resolves the selenium-server JAR for Grid startup.

    The resolver checks, in order:
      1. Explicit local path (if provided)
      2. Environment variable SE_SERVER_JAR
      3. Bazel build output (bazel-bin/java/src/.../selenium-server.jar)
      4. Downloaded JAR in a local cache directory

    Example:
        resolver = JarResolver(version="4.27.0")
        jar_path = resolver.resolve()
        # Returns Path to the JAR, downloading if necessary
    """

    def __init__(
        self,
        version: str = DEFAULT_VERSION,
        local_path: Optional[str] = None,
        cache_dir: Optional[Path] = None,
    ) -> None:
        """Initialize the JAR resolver.

        Args:
            version: Selenium Server version to download if needed.
            local_path: Explicit path to a local JAR file.
            cache_dir: Directory for caching downloaded JARs.
        """
        self.version = version
        self.local_path = local_path
        self.cache_dir = cache_dir or Path.home() / ".selenium" / "cache"

    def resolve(self) -> Path:
        """Resolve the selenium-server JAR path.

        Returns:
            Path to the selenium-server JAR file.

        Raises:
            FileNotFoundError: If the JAR cannot be found or downloaded.
        """
        # 1. Explicit local path
        if self.local_path:
            path = Path(self.local_path)
            if path.exists():
                logger.info("Using local JAR: %s", path)
                return path
            raise FileNotFoundError(f"Specified JAR not found: {self.local_path}")

        # 2. Environment variable
        env_path = os.environ.get("SE_SERVER_JAR")
        if env_path:
            path = Path(env_path)
            if path.exists():
                logger.info("Using JAR from SE_SERVER_JAR: %s", path)
                return path
            logger.warning("SE_SERVER_JAR set but file not found: %s", env_path)

        # 3. Bazel build output
        bazel_jar = self._find_bazel_jar()
        if bazel_jar:
            logger.info("Using Bazel-built JAR: %s", bazel_jar)
            return bazel_jar

        # 4. Download from Maven Central
        cached = self._get_cached_jar()
        if cached:
            logger.info("Using cached JAR: %s", cached)
            return cached

        return self._download_jar()

    def _find_bazel_jar(self) -> Optional[Path]:
        """Search for a Bazel-built selenium-server JAR."""
        patterns = [
            Path("bazel-bin/java/src/org/openqa/selenium/grid/selenium-server.jar"),
            Path("bazel-bin/java/src/org/openqa/selenium/grid/selenium_server_deploy.jar"),
        ]
        for pattern in patterns:
            if pattern.exists():
                return pattern
        return None

    def _get_cached_jar(self) -> Optional[Path]:
        """Check for a previously downloaded JAR in the cache."""
        jar_name = f"selenium-server-{self.version}.jar"
        cached_path = self.cache_dir / jar_name
        if cached_path.exists():
            return cached_path
        return None

    def _download_jar(self) -> Path:
        """Download the selenium-server JAR from Maven Central.

        Returns:
            Path to the downloaded JAR.

        Raises:
            FileNotFoundError: If the download fails.
        """
        jar_name = f"selenium-server-{self.version}.jar"
        url = f"{MAVEN_CENTRAL_URL}/{self.version}/{jar_name}"
        dest = self.cache_dir / jar_name

        self.cache_dir.mkdir(parents=True, exist_ok=True)
        logger.info("Downloading selenium-server %s from Maven Central...", self.version)
        logger.info("URL: %s", url)

        try:
            urllib.request.urlretrieve(url, str(dest))
            logger.info("Downloaded to %s", dest)
            return dest
        except Exception as e:
            raise FileNotFoundError(
                f"Failed to download selenium-server {self.version}: {e}\n"
                f"Download manually from {url} or set SE_SERVER_JAR environment variable."
            ) from e

    @staticmethod
    def detect_version_from_jar(jar_path: Path) -> Optional[str]:
        """Extract version from a JAR filename.

        Args:
            jar_path: Path to a selenium-server JAR.

        Returns:
            Version string if detected, None otherwise.
        """
        match = re.search(r"selenium-server-(\d+\.\d+\.\d+)", jar_path.name)
        return match.group(1) if match else None
