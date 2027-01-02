"""What is tried again when a download fails, and what fails at once."""

import io
import os
import subprocess
import sys
import tempfile
import time
import unittest
import urllib.error
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[2]
sys.path.append(str(ROOT / "scripts/minecraft"))
from download import Missing, retried

GET = "> Could not GET 'https://repo.maven.apache.org/maven2/a/a/1/a-1.pom'."
TRANSIENT = [
    f"{GET} Received status code 429 from server: Too Many Requests",
    f"{GET} Received status code 502 from server: Bad Gateway",
    f"{GET}\n   > Read timed out",
    "> Failed to download default tool: minecraft-mavenizer-0.5.21.jar",
    "Caused by: java.net.http.HttpTimeoutException: request timed out",
    "Exception in thread \"main\" java.net.UnknownHostException: services.gradle.org",
]
PERMANENT = {
    "error: cannot find symbol\n> Compilation failed; see the compiler output below.": 65,
    f"import java.net.SocketException;\n{GET}\n> Compilation failed; see the compiler error output for details.": 65,
    "> Could not find net.fabricmc:fabric-loader:0.99.0.": 1,
    "There were failing tests. See the report": 1,
}
# Fails until it was started often enough
COMMAND = 'echo >> "$0"; [ "$(wc -l < "$0")" -gt "$1" ] || { echo "$2"; exit 1; }'
# Takes an error page for the library the first time, and keeps what it made with that
FORGE_GRADLE = """
cd "$GRADLE_USER_HOME/caches/minecraftforge/forgegradle/mavenizer/caches"
if [ -e "$GRADLE_USER_HOME/tried" ]; then [ ! -e forge.jar ]; exit; fi
touch "$GRADLE_USER_HOME/tried" forge.jar; mkdir maven; echo "Bad Gateway" > maven/library.jar
echo "> Compilation failed; see the compiler output below."
"""


class RetriedCommand(unittest.TestCase):

    def run_failing(self, output, failures, seconds=60):
        """Return the exit code and how often the command was started."""
        with tempfile.NamedTemporaryFile() as starts:
            script = [ROOT / ".github/scripts/retry-download.sh", "bash", "-c", COMMAND, starts.name, str(failures), output]
            environment = {**os.environ, "RETRY_PAUSE": "0", "RETRY_UNTIL": str(int(time.time()) + seconds)}
            result = subprocess.run(script, env=environment, stdout=subprocess.DEVNULL)
            return result.returncode, len(starts.read())

    def test_a_download_that_failed_is_tried_again(self):
        for output in TRANSIENT:
            with self.subTest(output):
                self.assertEqual((0, 3), self.run_failing(output, 2))

    def test_gives_up_when_the_time_is_over(self):
        self.assertEqual((1, 1), self.run_failing(TRANSIENT[0], 1, seconds=0))

    def test_other_errors_fail_at_once(self):
        for output, status in PERMANENT.items():
            with self.subTest(output):
                self.assertEqual((status, 1), self.run_failing(output, 1))

    def test_what_forge_gradle_made_with_a_broken_library_is_removed(self):
        with tempfile.TemporaryDirectory() as home:
            caches = Path(home, "caches/minecraftforge/forgegradle/mavenizer/caches")
            caches.mkdir(parents=True)
            environment = {**os.environ, "GRADLE_USER_HOME": home, "RETRY_PAUSE": "0", "RETRY_UNTIL": str(int(time.time()) + 60)}
            script = [ROOT / ".github/scripts/retry-download.sh", "bash", "-c", FORGE_GRADLE]
            self.assertEqual(0, subprocess.run(script, env=environment, stdout=subprocess.DEVNULL).returncode)
            self.assertEqual([], list(caches.rglob("*.jar")))


class RetriedFunction(unittest.TestCase):

    def setUp(self):
        sleep = mock.patch("time.sleep")
        self.sleep = sleep.start()
        self.addCleanup(sleep.stop)

    def tries(self, *results, seconds=None):
        """Return the result or the error, and how many tries it took."""
        action = mock.Mock(side_effect=results)
        environment = {} if seconds is None else {"RETRY_UNTIL": str(time.time() + seconds)}
        with mock.patch.dict(os.environ, environment, clear=True), mock.patch("sys.stderr", io.StringIO()):
            try:
                return retried(action), action.call_count
            except OSError as error:
                return error, action.call_count

    def test_a_source_that_is_away_is_tried_again(self):
        errors = http_error(429), http_error(503), TimeoutError(), OSError(), OSError()
        self.assertEqual(("content", 3), self.tries(*errors[:2], "content"))
        self.assertEqual((errors[2], 3), self.tries(*errors, "content"))
        self.assertEqual(("content", 6), self.tries(*errors, "content", seconds=600))
        self.assertEqual((errors[2], 3), self.tries(*errors, "content", seconds=0))

    def test_what_is_missing_fails_at_once(self):
        for error in http_error(404), Missing():
            self.assertEqual((error, 1), self.tries(error, "content", seconds=600))


def http_error(code):
    return urllib.error.HTTPError("https://maven.minecraftforge.net", code, "", None, None)


if __name__ == "__main__":
    unittest.main()
