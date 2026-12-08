from __future__ import annotations

from array import array
from collections import deque
from math import isfinite, log10, sqrt

from PySide6.QtCore import QObject, QTimer, Signal
from PySide6.QtMultimedia import QAudioDevice, QAudioFormat, QAudioSource

try:
    import pyaudiowpatch as pyaudio
except ImportError:  # Non-Windows or optional dependency not installed.
    pyaudio = None


class AudioEngine(QObject):
    """Audio level detector for microphones and Windows WASAPI loopback."""

    levelChanged = Signal(int)
    modeRequested = Signal(str)
    statusChanged = Signal(str)

    def __init__(self, parent=None) -> None:
        super().__init__(parent)

        self.sensitivity = 50
        self.threshold = 35
        self.hysteresis = 8
        self.attack_ms = 40
        self.release_ms = 220
        self.automatic = True

        # Qt microphone capture.
        self._source: QAudioSource | None = None
        self._io = None
        self._format: QAudioFormat | None = None

        # Windows WASAPI loopback capture.
        self._loopback_pa = None
        self._loopback_stream = None
        self._loopback_rms: deque[float] = deque(maxlen=1)
        self._loopback_poll_timer = QTimer(self)
        self._loopback_poll_timer.setInterval(20)
        self._loopback_poll_timer.timeout.connect(
            self._consume_loopback_rms
        )

        self._capture_kind = ""
        self._raw_rms = 0.0
        self._level = 0
        self._mode = "idle"

        self._attack_timer = QTimer(self)
        self._attack_timer.setSingleShot(True)
        self._attack_timer.timeout.connect(self._commit_talk)

        self._release_timer = QTimer(self)
        self._release_timer.setSingleShot(True)
        self._release_timer.timeout.connect(self._commit_idle)

        self._startup_guard_timer = QTimer(self)
        self._startup_guard_timer.setSingleShot(True)
        self._startup_guard_timer.timeout.connect(
            self._finish_startup_guard
        )

    @property
    def level(self) -> int:
        return self._level

    @property
    def mode(self) -> str:
        return self._mode

    @property
    def is_running(self) -> bool:
        return (
            (self._source is not None and self._io is not None)
            or self._loopback_stream is not None
        )

    @classmethod
    def loopback_devices(cls) -> list[dict]:
        """Return Windows WASAPI output endpoints exposed as loopback inputs."""
        if pyaudio is None:
            return []

        devices: list[dict] = []
        manager = None

        try:
            manager = pyaudio.PyAudio()

            default_index = -1
            try:
                default = manager.get_default_wasapi_loopback()
                default_index = int(default.get("index", -1))
            except (OSError, LookupError):
                pass

            for info in manager.get_loopback_device_info_generator():
                channels = int(info.get("maxInputChannels", 0) or 0)
                if channels <= 0:
                    continue

                name = str(info.get("name", "") or "").strip()
                display_name = cls._clean_loopback_name(name)

                devices.append(
                    {
                        "index": int(info["index"]),
                        "name": name,
                        "display_name": display_name,
                        "channels": channels,
                        "rate": int(
                            float(info.get("defaultSampleRate", 48000))
                        ),
                        "is_default": int(info["index"]) == default_index,
                    }
                )
        except Exception:
            return []
        finally:
            if manager is not None:
                try:
                    manager.terminate()
                except Exception:
                    pass

        return devices

    def start(self, device: QAudioDevice) -> bool:
        """Compatibility alias for microphone/input capture."""
        return self.start_input(device)

    def start_input(self, device: QAudioDevice) -> bool:
        self.stop()

        if device.isNull():
            self.statusChanged.emit("Sin entrada de audio")
            return False

        audio_format = device.preferredFormat()
        if not audio_format.isValid():
            self.statusChanged.emit("Formato de audio no válido")
            return False

        try:
            source = QAudioSource(device, audio_format, self)
            io_device = source.start()
        except Exception as exc:
            self.statusChanged.emit(f"No se pudo abrir el audio: {exc}")
            return False

        if io_device is None:
            source.deleteLater()
            self.statusChanged.emit("No se pudo abrir la entrada de audio")
            return False

        self._source = source
        self._io = io_device
        self._format = audio_format
        self._capture_kind = "input"

        self._prepare_started_capture()

        io_device.readyRead.connect(self._read_ready)
        self.statusChanged.emit(
            f"Audio activo · Mic · {device.description()}"
        )
        return True

    def start_loopback(self, device_info: dict) -> bool:
        """Capture what is being played through a Windows output device."""
        self.stop()

        if pyaudio is None:
            self.statusChanged.emit(
                "Captura de salidas no disponible · falta PyAudioWPatch"
            )
            return False

        manager = None
        stream = None

        try:
            manager = pyaudio.PyAudio()

            device_index = int(device_info["index"])
            channels = max(1, int(device_info.get("channels", 2)))
            rate = max(8000, int(device_info.get("rate", 48000)))

            stream = manager.open(
                format=pyaudio.paInt16,
                channels=channels,
                rate=rate,
                input=True,
                input_device_index=device_index,
                frames_per_buffer=512,
                stream_callback=self._loopback_callback,
            )
        except Exception as exc:
            if stream is not None:
                try:
                    stream.close()
                except Exception:
                    pass
            if manager is not None:
                try:
                    manager.terminate()
                except Exception:
                    pass

            self.statusChanged.emit(
                f"No se pudo abrir la salida: {exc}"
            )
            return False

        self._loopback_pa = manager
        self._loopback_stream = stream
        self._capture_kind = "loopback"
        self._loopback_rms.clear()
        self._loopback_poll_timer.start()

        self._prepare_started_capture()

        name = str(
            device_info.get("display_name")
            or device_info.get("name")
            or "Salida"
        )
        self.statusChanged.emit(f"Audio activo · Salida · {name}")
        return True

    def stop(self) -> None:
        self._attack_timer.stop()
        self._release_timer.stop()
        self._startup_guard_timer.stop()
        self._loopback_poll_timer.stop()

        if self._source is not None:
            self._source.stop()
            self._source.deleteLater()

        self._source = None
        self._io = None
        self._format = None

        stream = self._loopback_stream
        manager = self._loopback_pa
        self._loopback_stream = None
        self._loopback_pa = None
        self._loopback_rms.clear()

        if stream is not None:
            try:
                if stream.is_active():
                    stream.stop_stream()
            except Exception:
                pass
            try:
                stream.close()
            except Exception:
                pass

        if manager is not None:
            try:
                manager.terminate()
            except Exception:
                pass

        self._capture_kind = ""
        self._raw_rms = 0.0
        self._level = 0
        self._mode = "idle"
        self.levelChanged.emit(0)

    def set_automatic(self, enabled: bool) -> None:
        self.automatic = bool(enabled)
        self._attack_timer.stop()
        self._release_timer.stop()

        if self.automatic and self.is_running:
            self._evaluate_gate(immediate=True)
            self.modeRequested.emit(self._mode)

    def request_current_mode(self) -> None:
        if self.automatic and self.is_running:
            self.modeRequested.emit(self._mode)

    def _prepare_started_capture(self) -> None:
        self._raw_rms = 0.0
        self._level = 0
        self._mode = "idle"

        self._startup_guard_timer.start(500)
        self.levelChanged.emit(0)

        if self.automatic:
            self.modeRequested.emit("idle")

    def _finish_startup_guard(self) -> None:
        if not self.automatic or not self.is_running:
            return

        self._evaluate_gate(immediate=False)

    def set_sensitivity(self, value: int) -> None:
        self.sensitivity = max(0, min(int(value), 100))
        self._publish_level_from_rms()

    def set_threshold(self, value: int) -> None:
        self.threshold = max(1, min(int(value), 99))
        self._evaluate_gate(immediate=False)

    def set_hysteresis(self, value: int) -> None:
        self.hysteresis = max(0, min(int(value), 40))
        self._evaluate_gate(immediate=False)

    def set_attack_ms(self, value: int) -> None:
        self.attack_ms = max(0, min(int(value), 1000))

    def set_release_ms(self, value: int) -> None:
        self.release_ms = max(0, min(int(value), 3000))

    def _read_ready(self) -> None:
        if self._io is None or self._format is None:
            return

        raw = bytes(self._io.readAll())
        if not raw:
            return

        if len(raw) > 65536:
            raw = raw[-65536:]

        rms = self._rms_from_bytes(raw, self._format)
        if rms is None:
            return

        self._raw_rms = rms
        self._publish_level_from_rms()

    def _loopback_callback(
        self,
        in_data,
        frame_count,
        time_info,
        status,
    ):
        if in_data:
            rms = self._rms_int16_bytes(in_data)
            if rms is not None:
                self._loopback_rms.append(rms)

        if pyaudio is None:
            return (None, 0)
        return (None, pyaudio.paContinue)

    def _consume_loopback_rms(self) -> None:
        if self._loopback_stream is None or not self._loopback_rms:
            return

        self._raw_rms = self._loopback_rms[-1]
        self._publish_level_from_rms()

    def _publish_level_from_rms(self) -> None:
        rms = self._raw_rms

        if rms <= 0.0:
            dbfs = -60.0
        else:
            dbfs = max(-60.0, min(0.0, 20.0 * log10(rms)))

        dbfs += (self.sensitivity - 50) * 0.30
        level = int(round((dbfs + 60.0) * (100.0 / 60.0)))
        level = max(0, min(100, level))

        if level != self._level:
            self._level = level
            self.levelChanged.emit(level)

        self._evaluate_gate(immediate=False)

    def _evaluate_gate(self, *, immediate: bool) -> None:
        if not self.automatic or not self.is_running:
            return

        if self._startup_guard_timer.isActive():
            return

        high = self.threshold
        low = max(0, self.threshold - self.hysteresis)

        if self._level >= high:
            self._release_timer.stop()

            if self._mode == "talk":
                return

            if immediate or self.attack_ms == 0:
                self._commit_talk()
            elif not self._attack_timer.isActive():
                self._attack_timer.start(self.attack_ms)
            return

        if self._level <= low:
            self._attack_timer.stop()

            if self._mode == "idle":
                return

            if immediate or self.release_ms == 0:
                self._commit_idle()
            elif not self._release_timer.isActive():
                self._release_timer.start(self.release_ms)
            return

        self._attack_timer.stop()
        self._release_timer.stop()

    def _commit_talk(self) -> None:
        if (
            not self.automatic
            or not self.is_running
            or self._level < self.threshold
        ):
            return

        if self._mode != "talk":
            self._mode = "talk"
            self.modeRequested.emit("talk")

    def _commit_idle(self) -> None:
        low = max(0, self.threshold - self.hysteresis)
        if (
            not self.automatic
            or not self.is_running
            or self._level > low
        ):
            return

        if self._mode != "idle":
            self._mode = "idle"
            self.modeRequested.emit("idle")

    @staticmethod
    def _rms_int16_bytes(raw: bytes) -> float | None:
        usable = len(raw) - (len(raw) % 2)
        if usable <= 0:
            return None

        values = array("h")
        values.frombytes(raw[:usable])
        if not values:
            return None

        return sqrt(
            sum((value / 32768.0) ** 2 for value in values)
            / len(values)
        )

    @staticmethod
    def _rms_from_bytes(
        raw: bytes,
        audio_format: QAudioFormat,
    ) -> float | None:
        sample_format = audio_format.sampleFormat()

        if sample_format == QAudioFormat.SampleFormat.UInt8:
            values = raw
            if not values:
                return None
            squares = [((value - 128) / 128.0) ** 2 for value in values]

        elif sample_format == QAudioFormat.SampleFormat.Int16:
            return AudioEngine._rms_int16_bytes(raw)

        elif sample_format == QAudioFormat.SampleFormat.Int32:
            usable = len(raw) - (len(raw) % 4)
            if usable <= 0:
                return None
            values = array("i")
            values.frombytes(raw[:usable])
            squares = [(value / 2147483648.0) ** 2 for value in values]

        elif sample_format == QAudioFormat.SampleFormat.Float:
            usable = len(raw) - (len(raw) % 4)
            if usable <= 0:
                return None
            values = array("f")
            values.frombytes(raw[:usable])
            squares = [
                float(value) * float(value)
                for value in values
                if isfinite(value)
            ]

        else:
            return None

        if not squares:
            return None

        return sqrt(sum(squares) / len(squares))

    @staticmethod
    def _clean_loopback_name(name: str) -> str:
        cleaned = name.replace("[Loopback]", "")
        cleaned = cleaned.replace("(Loopback)", "")
        return " ".join(cleaned.split()).strip() or name
