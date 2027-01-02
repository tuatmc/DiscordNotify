"""Downloads from the sources. Failures raise an exception."""

import functools
import http.client
import itertools
import json
import os
import subprocess
import sys
import time
import urllib.error
import urllib.request
import xml.etree.ElementTree as ElementTree

# The Forge source rejects Python's default user agent
HEADERS = {"User-Agent": "minecraft-version-check"}
LONGEST_PAUSE = 300
# Installers download too, and an answer that broke off cannot be read
DOWNLOAD_ERRORS = (OSError, http.client.HTTPException, subprocess.SubprocessError, ValueError, ElementTree.ParseError)


class Missing(OSError):
    """The source answered, but does not have what was asked for. Trying again does not help."""


def retried(action, *arguments, tries=3, pause=20):
    """Return the result of an action that downloads. Raise its error if every try fails.

    If RETRY_UNTIL (seconds since 1970) is set, there are more tries until then, and the pauses grow.
    """
    until = os.environ.get("RETRY_UNTIL")
    for attempt in itertools.count(1):
        try:
            return action(*arguments)
        except DOWNLOAD_ERRORS as error:
            may_try_again = attempt < tries or until and time.time() + pause < float(until)
            if _is_missing(error) or not may_try_again:
                raise
            print(f"Trying again in {pause} seconds after an error: {error}", file=sys.stderr, flush=True)
            download.cache_clear()
            time.sleep(pause)
            if until:
                pause = min(pause * 2, LONGEST_PAUSE)


def _is_missing(error):
    return isinstance(error, Missing) or isinstance(error, urllib.error.HTTPError) and error.code in (404, 410)


@functools.cache
def download(url):
    """Return the content as bytes. Each URL is read only once."""
    with urllib.request.urlopen(urllib.request.Request(url, headers=HEADERS), timeout=60) as response:
        return response.read()


def download_json(url):
    """Read JSON."""
    return json.loads(download(url))


def maven_versions(url):
    """Read the version list of maven-metadata.xml."""
    return [node.text for node in ElementTree.fromstring(download(url)).iter("version")]
