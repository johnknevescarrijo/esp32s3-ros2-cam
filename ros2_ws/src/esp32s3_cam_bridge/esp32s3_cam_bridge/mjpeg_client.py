"""Pure-stdlib HTTP MJPEG stream client with automatic reconnection."""

from __future__ import annotations

import http.client
import logging
import re
import threading
import urllib.error
import urllib.request
from typing import Callable, Iterator, Optional

JPEG_SOI = b'\xff\xd8'
JPEG_EOI = b'\xff\xd9'
_CONTENT_LENGTH_RE = re.compile(rb'content-length:\s*(\d+)', re.IGNORECASE)
_MAX_PREAMBLE_BUFFER = 65536
_RETAIN_TAIL_BYTES = 1024


class MjpegClient:
    """Reads an HTTP multipart/x-mixed-replace MJPEG stream and yields JPEG frames."""

    def __init__(
        self,
        stream_url: str,
        reconnect_interval_sec: float = 2.0,
        request_timeout_sec: float = 5.0,
        chunk_size: int = 4096,
        stop_event: Optional[threading.Event] = None,
        logger: Optional[logging.Logger] = None,
        on_connect: Optional[Callable[[str], None]] = None,
        on_disconnect: Optional[Callable[[str, Exception], None]] = None,
    ) -> None:
        if not stream_url:
            raise ValueError('stream_url must be a non-empty string')

        self.stream_url = stream_url
        self.reconnect_interval_sec = max(0.05, float(reconnect_interval_sec))
        self.request_timeout_sec = max(0.1, float(request_timeout_sec))
        self.chunk_size = max(512, int(chunk_size))
        self._stop_event = stop_event if stop_event is not None else threading.Event()
        self._logger = logger or logging.getLogger(__name__)
        self._on_connect = on_connect
        self._on_disconnect = on_disconnect

    @property
    def stop_event(self) -> threading.Event:
        """Return the threading.Event used to signal clean shutdown."""
        return self._stop_event

    def stop(self) -> None:
        """Signal the client to stop streaming and exit cleanly."""
        self._stop_event.set()

    def iter_frames(self) -> Iterator[bytes]:
        """Yield complete JPEG frames, reconnecting automatically until stopped."""
        while not self._stop_event.is_set():
            response = None
            try:
                req = urllib.request.Request(
                    self.stream_url,
                    headers={'Accept': 'multipart/x-mixed-replace, image/jpeg, */*'},
                )
                response = urllib.request.urlopen(req, timeout=self.request_timeout_sec)
                if self._on_connect is not None:
                    self._on_connect(self.stream_url)
                else:
                    self._logger.info('Connected to MJPEG stream: %s', self.stream_url)

                yield from self._read_stream(response)

                if self._stop_event.is_set():
                    break
                raise ConnectionError('MJPEG stream closed by remote host')

            except (
                urllib.error.URLError,
                http.client.HTTPException,
                OSError,
                TimeoutError,
                ValueError,
                ConnectionError,
            ) as exc:
                if self._stop_event.is_set():
                    break
                if self._on_disconnect is not None:
                    self._on_disconnect(self.stream_url, exc)
                else:
                    self._logger.warning(
                        'MJPEG stream disconnected (%s): %s. Reconnecting in %.1fs...',
                        self.stream_url,
                        exc,
                        self.reconnect_interval_sec,
                    )
            finally:
                if response is not None:
                    try:
                        response.close()
                    except Exception:
                        pass

            if self._stop_event.wait(self.reconnect_interval_sec):
                break

    def _read_stream(self, response: http.client.HTTPResponse) -> Iterator[bytes]:
        """Read chunks from an open HTTP response and extract complete JPEG frames."""
        buf = bytearray()
        while not self._stop_event.is_set():
            chunk = response.read(self.chunk_size)
            if not chunk:
                break
            buf.extend(chunk)
            yield from self._extract_frames(buf)

    @staticmethod
    def _extract_frames(buf: bytearray) -> Iterator[bytes]:
        """Extract all complete JPEG frames currently buffered."""
        while True:
            soi = buf.find(JPEG_SOI)
            if soi == -1:
                if len(buf) > _MAX_PREAMBLE_BUFFER:
                    del buf[:-_RETAIN_TAIL_BYTES]
                return

            preamble = bytes(buf[:soi])
            match = _CONTENT_LENGTH_RE.search(preamble)
            if match is not None:
                expected_len = int(match.group(1))
                if expected_len > 0:
                    frame_end = soi + expected_len
                    if len(buf) < frame_end:
                        if soi > 0:
                            # Keep Content-Length preamble intact? No, we can drop everything
                            # before `soi`? No! If we drop preamble before `soi`, next iteration
                            # won't see Content-Length if frame is still incomplete!
                            # So keep from `match.start()` or just return and wait for more data.
                            pass
                        return
                    frame = bytes(buf[soi:frame_end])
                    del buf[:frame_end]
                    yield frame
                    continue

            eoi = buf.find(JPEG_EOI, soi + 2)
            if eoi == -1:
                if soi > 0:
                    del buf[:soi]
                return

            frame_end = eoi + 2
            frame = bytes(buf[soi:frame_end])
            del buf[:frame_end]
            yield frame
