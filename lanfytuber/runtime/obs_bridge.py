from __future__ import annotations

from collections import OrderedDict
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import mimetypes
from pathlib import Path
import threading
from typing import Any

from PySide6.QtCore import QObject, Signal


class ObsBridge(QObject):
    """Local transparent Browser Source bridge for OBS."""

    runningChanged = Signal(bool, str)
    clientCountChanged = Signal(int)

    DEFAULT_PORT = 17321
    PORT_TRIES = 12
    MAX_IMAGE_CACHE_BYTES = 256 * 1024 * 1024

    def __init__(self, parent=None) -> None:
        super().__init__(parent)

        self._condition = threading.Condition()
        self._state: dict[str, Any] = {
            "image_rev": 0,
            "has_image": False,
            "scale_x": 1.0,
            "scale_y": 1.0,
            "rotation": 0.0,
            "offset_y": 0.0,
            "anchor": "base",
        }
        self._version = 0
        self._image_path = ""

        self._server: ThreadingHTTPServer | None = None
        self._thread: threading.Thread | None = None
        self._port = 0
        self._running = False
        self._client_count = 0

        self._cache_lock = threading.Lock()
        self._image_cache: OrderedDict[
            str,
            tuple[bytes, str],
        ] = OrderedDict()
        self._image_cache_bytes = 0

    @property
    def is_running(self) -> bool:
        with self._condition:
            return self._running

    @property
    def url(self) -> str:
        with self._condition:
            port = self._port
        if port <= 0:
            port = self.DEFAULT_PORT
        return f"http://127.0.0.1:{port}/"

    def start(self) -> bool:
        if self.is_running:
            return True

        handler = self._handler_class()

        server = None
        port = 0

        for candidate in range(
            self.DEFAULT_PORT,
            self.DEFAULT_PORT + self.PORT_TRIES,
        ):
            try:
                server = ThreadingHTTPServer(
                    ("127.0.0.1", candidate),
                    handler,
                )
                port = candidate
                break
            except OSError:
                continue

        if server is None:
            self.runningChanged.emit(
                False,
                "No se encontró un puerto local disponible",
            )
            return False

        server.daemon_threads = True

        with self._condition:
            self._server = server
            self._port = port
            self._running = True
            self._condition.notify_all()

        self._thread = threading.Thread(
            target=server.serve_forever,
            name="LanfytuberOBSBridge",
            daemon=True,
        )
        self._thread.start()

        self.runningChanged.emit(True, self.url)
        return True

    def stop(self) -> None:
        with self._condition:
            server = self._server
            was_running = self._running
            self._running = False
            self._condition.notify_all()

        if server is not None:
            try:
                server.shutdown()
            except Exception:
                pass
            try:
                server.server_close()
            except Exception:
                pass

        thread = self._thread
        if (
            thread is not None
            and thread.is_alive()
            and thread is not threading.current_thread()
        ):
            thread.join(timeout=1.0)

        with self._condition:
            self._server = None
            self._thread = None
            self._port = 0
            self._client_count = 0

        if was_running:
            self.clientCountChanged.emit(0)
            self.runningChanged.emit(False, "")

    def set_image(self, path: str) -> None:
        normalized = str(Path(path).expanduser()) if path else ""

        with self._condition:
            if normalized == self._image_path:
                return

            self._image_path = normalized
            self._state["has_image"] = bool(normalized)
            self._state["image_rev"] = (
                int(self._state["image_rev"]) + 1
            )
            self._version += 1
            self._condition.notify_all()

    def clear_image(self) -> None:
        self.set_image("")

    def set_transform(
        self,
        scale_x: float,
        scale_y: float,
        rotation: float,
        offset_y: float,
        anchor: str,
    ) -> None:
        next_state = {
            "scale_x": round(float(scale_x), 6),
            "scale_y": round(float(scale_y), 6),
            "rotation": round(float(rotation), 5),
            "offset_y": round(float(offset_y), 6),
            "anchor": (
                anchor
                if anchor in ("base", "center")
                else "base"
            ),
        }

        with self._condition:
            changed = any(
                self._state[key] != value
                for key, value in next_state.items()
            )
            if not changed:
                return

            self._state.update(next_state)
            self._version += 1
            self._condition.notify_all()

    def _snapshot(self) -> tuple[int, dict[str, Any]]:
        with self._condition:
            return self._version, dict(self._state)

    def _wait_for_update(
        self,
        last_version: int,
        timeout: float,
    ) -> tuple[bool, int, dict[str, Any]]:
        with self._condition:
            self._condition.wait_for(
                lambda: (
                    self._version != last_version
                    or not self._running
                ),
                timeout=timeout,
            )

            if not self._running:
                return False, self._version, dict(self._state)

            return True, self._version, dict(self._state)

    def _client_opened(self) -> None:
        with self._condition:
            self._client_count += 1
            count = self._client_count
        self.clientCountChanged.emit(count)

    def _client_closed(self) -> None:
        with self._condition:
            self._client_count = max(
                0,
                self._client_count - 1,
            )
            count = self._client_count
        self.clientCountChanged.emit(count)

    def _image_payload(self) -> tuple[bytes, str] | None:
        with self._condition:
            path = self._image_path

        if not path:
            return None

        with self._cache_lock:
            cached = self._image_cache.get(path)
            if cached is not None:
                self._image_cache.move_to_end(path)
                return cached

        source = Path(path)
        try:
            data = source.read_bytes()
        except OSError:
            return None

        mime = (
            mimetypes.guess_type(source.name)[0]
            or "image/png"
        )

        with self._cache_lock:
            self._image_cache[path] = (data, mime)
            self._image_cache.move_to_end(path)
            self._image_cache_bytes += len(data)
            self._trim_image_cache_locked()

        return data, mime

    def _trim_image_cache_locked(self) -> None:
        while (
            self._image_cache_bytes
            > self.MAX_IMAGE_CACHE_BYTES
            and len(self._image_cache) > 1
        ):
            _, (data, _) = self._image_cache.popitem(
                last=False
            )
            self._image_cache_bytes -= len(data)

    def _handler_class(self):
        bridge = self

        class Handler(BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"

            def do_GET(self) -> None:
                path = self.path.split("?", 1)[0]

                if path in ("/", "/index.html"):
                    self._send_html()
                    return

                if path == "/events":
                    self._send_events()
                    return

                if path == "/image":
                    self._send_image()
                    return

                if path == "/health":
                    self._send_bytes(
                        b"ok",
                        "text/plain; charset=utf-8",
                    )
                    return

                self.send_error(404)

            def log_message(self, format, *args) -> None:
                return

            def _send_html(self) -> None:
                data = bridge._html().encode("utf-8")
                self._send_bytes(
                    data,
                    "text/html; charset=utf-8",
                )

            def _send_image(self) -> None:
                payload = bridge._image_payload()
                if payload is None:
                    self.send_error(404)
                    return

                data, mime = payload
                self.send_response(200)
                self.send_header("Content-Type", mime)
                self.send_header(
                    "Cache-Control",
                    "public, max-age=31536000, immutable",
                )
                self.send_header(
                    "Content-Length",
                    str(len(data)),
                )
                self.end_headers()
                try:
                    self.wfile.write(data)
                except (
                    BrokenPipeError,
                    ConnectionResetError,
                ):
                    pass

            def _send_events(self) -> None:
                self.send_response(200)
                self.send_header(
                    "Content-Type",
                    "text/event-stream",
                )
                self.send_header("Cache-Control", "no-cache")
                self.send_header("Connection", "keep-alive")
                self.end_headers()

                bridge._client_opened()
                last_version = -1

                try:
                    while True:
                        running, version, state = (
                            bridge._wait_for_update(
                                last_version,
                                timeout=12.0,
                            )
                        )

                        if not running:
                            break

                        if version == last_version:
                            payload = b": ping\n\n"
                        else:
                            encoded = json.dumps(
                                state,
                                separators=(",", ":"),
                            ).encode("utf-8")
                            payload = (
                                b"data: "
                                + encoded
                                + b"\n\n"
                            )
                            last_version = version

                        self.wfile.write(payload)
                        self.wfile.flush()

                except (
                    BrokenPipeError,
                    ConnectionResetError,
                    OSError,
                ):
                    pass
                finally:
                    bridge._client_closed()

            def _send_bytes(
                self,
                data: bytes,
                content_type: str,
            ) -> None:
                self.send_response(200)
                self.send_header(
                    "Content-Type",
                    content_type,
                )
                self.send_header(
                    "Cache-Control",
                    "no-store",
                )
                self.send_header(
                    "Content-Length",
                    str(len(data)),
                )
                self.end_headers()
                try:
                    self.wfile.write(data)
                except (
                    BrokenPipeError,
                    ConnectionResetError,
                ):
                    pass

        return Handler

    @staticmethod
    def _html() -> str:
        return """<!doctype html>
<html>
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<style>
html, body {
    width: 100%;
    height: 100%;
    margin: 0;
    overflow: hidden;
    background: rgba(0, 0, 0, 0);
}
#stage {
    position: fixed;
    inset: 0;
    display: flex;
    align-items: center;
    justify-content: center;
    background: rgba(0, 0, 0, 0);
}
#motion {
    width: 100%;
    height: 100%;
    display: flex;
    align-items: center;
    justify-content: center;
    will-change: transform;
}
#character {
    display: none;
    max-width: 100%;
    max-height: 100%;
    width: auto;
    height: auto;
    object-fit: contain;
    transform-origin: 50% 100%;
    will-change: transform;
    user-select: none;
    -webkit-user-drag: none;
}
</style>
</head>
<body>
<div id="stage">
  <div id="motion">
    <img id="character" draggable="false">
  </div>
</div>
<script>
(() => {
    const image = document.getElementById("character");
    const motion = document.getElementById("motion");
    let imageRev = -1;

    function apply(state) {
        if (state.has_image && state.image_rev !== imageRev) {
            imageRev = state.image_rev;
            image.src = "/image?rev=" + encodeURIComponent(imageRev);
            image.style.display = "block";
        } else if (!state.has_image) {
            imageRev = state.image_rev;
            image.removeAttribute("src");
            image.style.display = "none";
        }

        image.style.transformOrigin =
            state.anchor === "center" ? "50% 50%" : "50% 100%";

        motion.style.transform =
            "translateY(" + (state.offset_y * 100) + "vh)";

        image.style.transform =
            "rotate(" + state.rotation + "deg) " +
            "scale(" + state.scale_x + "," + state.scale_y + ")";
    }

    const events = new EventSource("/events");
    events.onmessage = event => {
        try {
            apply(JSON.parse(event.data));
        } catch (_) {}
    };
})();
</script>
</body>
</html>"""

    def close(self) -> None:
        self.stop()
