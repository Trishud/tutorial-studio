"""Tutorial Studio local web workbench server."""

from __future__ import annotations

import argparse
import json
import os
import signal
import sys
import threading
import time
from http.server import HTTPServer, SimpleHTTPRequestHandler
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlparse

# Add parent directory to path for imports
sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

from tutorial_studio.storyboard.loader import draft_storyboard_from_url
from tutorial_studio.tts import (
    DEFAULT_EDGE_EN_VOICE,
    DEFAULT_KOKORO_VOICE,
    KOKORO_VOICES,
    EDGE_VOICES,
    synthesize_single_clip,
)
from tutorial_studio.commands.build import build_storyboard
from tutorial_studio.utils.fs import sanitize_filename_token


class StudioHandler(SimpleHTTPRequestHandler):
    """HTTP handler for the Studio UI."""

    def __init__(self, *args: Any, **kwargs: Any):
        # Serve from studio_ui directory
        self.ui_dir = Path(__file__).resolve().parent.parent.parent / "studio_ui"
        super().__init__(*args, directory=str(self.ui_dir), **kwargs)

    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        path = parsed.path

        if path == "/api/voices":
            self._handle_voices()
        elif path == "/api/draft":
            self._handle_draft(parsed)
        elif path == "/api/tts":
            self._handle_tts(parsed)
        elif path == "/api/build":
            self._handle_build(parsed)
        elif path == "/api/preview":
            self._handle_preview(parsed)
        elif path == "/events":
            self._handle_sse()
        else:
            # Serve static files
            super().do_GET()

    def do_POST(self) -> None:
        parsed = urlparse(self.path)
        path = parsed.path

        if path == "/api/build":
            self._handle_build_post()
        else:
            self.send_error(404)

    def _handle_voices(self) -> None:
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(json.dumps({
            "kokoro": [{"id": v[0], "desc": v[1]} for v in KOKORO_VOICES],
            "edge": [{"id": v[0], "desc": v[1]} for v in EDGE_VOICES],
        }).encode())

    def _handle_draft(self, parsed: Any) -> None:
        qs = parse_qs(parsed.query)
        url = qs.get("url", [""])[0]
        brand = qs.get("brand", [""])[0]
        if not url:
            self.send_error(400, "Missing url parameter")
            return

        try:
            output_dir = self.ui_dir / "drafts"
            output_dir.mkdir(exist_ok=True)
            output = output_dir / f"draft_{sanitize_filename_token(url)}.yaml"
            draft_storyboard_from_url(url, output, brand_name=brand or None, force=True)
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps({"success": True, "path": str(output)}).encode())
        except Exception as e:
            self.send_error(500, str(e))

    def _handle_tts(self, parsed: Any) -> None:
        qs = parse_qs(parsed.query)
        text = qs.get("text", [""])[0]
        provider = qs.get("provider", ["kokoro"])[0]
        voice = qs.get("voice", [""])[0]
        speed = float(qs.get("speed", ["1.0"])[0])
        master = qs.get("master", ["false"])[0].lower() == "true"

        if not text:
            self.send_error(400, "Missing text parameter")
            return

        try:
            output_dir = self.ui_dir / "voice_samples"
            output_dir.mkdir(exist_ok=True)
            output = output_dir / f"preview_{sanitize_filename_token(text[:30])}.mp3"
            dur = synthesize_single_clip(
                text, output,
                provider=provider,
                voice=voice or (DEFAULT_KOKORO_VOICE if provider == "kokoro" else DEFAULT_EDGE_EN_VOICE),
                speed=speed,
                master=master,
            )
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps({"success": True, "path": str(output), "duration": dur}).encode())
        except Exception as e:
            self.send_error(500, str(e))

    def _handle_build(self, parsed: Any) -> None:
        # For GET, just return status
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(json.dumps({"status": "ready"}).encode())

    def _handle_build_post(self) -> None:
        content_length = int(self.headers.get("Content-Length", 0))
        body = self.rfile.read(content_length).decode("utf-8")
        try:
            data = json.loads(body)
        except json.JSONDecodeError:
            self.send_error(400, "Invalid JSON")
            return

        # This would need a proper async build with progress updates
        # For now, return not implemented
        self.send_response(501)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(json.dumps({"error": "Build endpoint not fully implemented in UI server"}).encode())

    def _handle_preview(self, parsed: Any) -> None:
        # Range request for video preview
        qs = parse_qs(parsed.query)
        path = qs.get("path", [""])[0]
        if not path:
            self.send_error(400, "Missing path parameter")
            return

        file_path = Path(path)
        if not file_path.exists():
            self.send_error(404, "File not found")
            return

        self.send_response(200)
        self.send_header("Content-Type", "video/mp4")
        self.send_header("Accept-Ranges", "bytes")
        fs = file_path.stat()
        self.send_header("Content-Length", str(fs.st_size))
        self.end_headers()

        # Simple full file send (range requests would need more work)
        with open(file_path, "rb") as f:
            self.wfile.write(f.read())

    def _handle_sse(self) -> None:
        # Server-Sent Events for live logs
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.send_header("Cache-Control", "no-cache")
        self.send_header("Connection", "keep-alive")
        self.end_headers()

        # Send initial event
        self.wfile.write(b"data: {\"type\": \"connected\"}\n\n")
        self.wfile.flush()

        # Keep connection alive
        try:
            while True:
                time.sleep(1)
                self.wfile.write(b": keepalive\n\n")
                self.wfile.flush()
        except (BrokenPipeError, ConnectionResetError):
            pass

    def log_message(self, format: str, *args: Any) -> None:
        # Suppress default log messages
        pass


def run_server(port: int = 4190, open_browser: bool = True) -> None:
    """Run the Studio UI server."""
    server = HTTPServer(("127.0.0.1", port), StudioHandler)

    # Handle graceful shutdown
    def signal_handler(sig: int, frame: Any) -> None:
        print("\n👋 Shutting down...")
        server.shutdown()
        sys.exit(0)

    signal.signal(signal.SIGINT, signal_handler)
    signal.signal(signal.SIGTERM, signal_handler)

    url = f"http://127.0.0.1:{port}"
    print(f"🌐 Tutorial Studio workbench running at {url}", flush=True)

    if open_browser:
        def open_browser_delayed() -> None:
            time.sleep(0.5)
            import webbrowser
            webbrowser.open(url)

        threading.Thread(target=open_browser_delayed, daemon=True).start()

    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


def main() -> None:
    parser = argparse.ArgumentParser(description="Tutorial Studio UI Server")
    parser.add_argument("--port", type=int, default=4190, help="Port to serve on")
    parser.add_argument("--no-browser", action="store_true", help="Don't open browser")
    args = parser.parse_args()

    run_server(port=args.port, open_browser=not args.no_browser)


if __name__ == "__main__":
    main()