"""
A web server on localhost that stands in for the GitHub events feed and for any other JSON source,
so that no test depends on the network.
"""

import json
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Dict, List, Tuple
from urllib.parse import parse_qs, urlsplit


class LocalServer(ThreadingHTTPServer):
    """
    Answers GET requests with JSON.

    '/events' behaves like the GitHub events feed: one list of events per page,
    and a Link header naming the next and the last page. Any other path answers with 'document'.
    """

    def __init__(self):
        super().__init__(("127.0.0.1", 0), _Handler)
        self.pages: List[List[Dict]] = []
        self.document: Dict = {}
        self.rate_limited = False
        self.body_delay = 0.0  # seconds between the headers and the body
        self.requests: List[Tuple[str, Dict]] = []  # (path, headers) of what was asked

    @property
    def url(self) -> str:
        host, port = self.server_address[:2]
        return f"http://{host}:{port}"


class _Handler(BaseHTTPRequestHandler):

    def do_GET(self):  # pylint: disable=C0103
        server: LocalServer = self.server
        parts = urlsplit(self.path)
        query = parse_qs(parts.query)
        server.requests.append((self.path, dict(self.headers)))

        status, payload, links = 200, server.document, None
        if server.rate_limited:
            status, payload = 403, {"message": "API rate limit exceeded"}
        elif parts.path == "/events":
            page = int(query.get("page", ["1"])[0])
            last = len(server.pages)
            payload = server.pages[page - 1]
            if page < last:
                per_page = query["per_page"][0].replace("\r", "").replace("\n", "")
                base = f"{server.url}/events?per_page={per_page}&page="
                links = f'<{base}{page + 1}>; rel="next", <{base}{last}>; rel="last"'

        body = json.dumps(payload).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        if links:
            self.send_header("Link", links)
        self.end_headers()
        time.sleep(server.body_delay)
        self.wfile.write(body)

    def log_message(self, format, *args):  # pylint: disable=W0622
        """Keeps the test output quiet."""
