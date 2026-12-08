from __future__ import annotations

from PySide6.QtCore import QSettings, Qt, Signal
from PySide6.QtMultimedia import QMediaDevices
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QHBoxLayout,
    QLabel,
    QProgressBar,
    QSlider,
    QVBoxLayout,
    QWidget,
)

from ..runtime.audio_engine import AudioEngine


class AudioPage(QWidget):
    """Audio source configuration and live Idle/Talk gate controls."""

    levelChanged = Signal(int)
    modeRequested = Signal(str)
    statusChanged = Signal(str)

    def __init__(self, parent=None) -> None:
        super().__init__(parent)

        self.engine = AudioEngine(self)
        self._settings = QSettings()
        self._migrate_settings()

        self._media_devices = QMediaDevices(self)
        self._sources: list[dict] = []
        self._active_source_key = ""

        self._build_ui()

        self.engine.levelChanged.connect(self._level_changed)
        self.engine.modeRequested.connect(self._mode_requested)
        self.engine.statusChanged.connect(self._status_changed)

        self._media_devices.audioInputsChanged.connect(
            self._reload_devices
        )
        self._media_devices.audioOutputsChanged.connect(
            self._reload_devices
        )

        self._reload_devices()

    def _migrate_settings(self) -> None:
        """Repair old audio preferences and migrate input-only selection."""
        version = int(
            self._settings.value("audio/settings_version", 0) or 0
        )

        if version < 2:
            self._settings.setValue("audio/automatic", True)

        if version < 3:
            legacy_id = str(
                self._settings.value("audio/input_id", "") or ""
            )
            legacy_description = str(
                self._settings.value(
                    "audio/input_description",
                    "",
                )
                or ""
            )

            if legacy_id:
                self._settings.setValue(
                    "audio/source_kind",
                    "input",
                )
                self._settings.setValue(
                    "audio/source_key",
                    f"input:{legacy_id}",
                )
                self._settings.setValue(
                    "audio/source_description",
                    legacy_description,
                )

            self._settings.setValue("audio/settings_version", 3)
            self._settings.sync()

    def _build_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(11)

        title = QLabel("Audio")
        title.setObjectName("sectionTitle")
        layout.addWidget(title)

        self.auto_checkbox = QCheckBox(
            "Control automático Idle / Talk"
        )
        auto_enabled = self._setting_bool(
            "audio/automatic",
            True,
        )
        self.auto_checkbox.setChecked(auto_enabled)
        self.engine.set_automatic(auto_enabled)
        self.auto_checkbox.toggled.connect(
            self._automatic_changed
        )
        layout.addWidget(self.auto_checkbox)

        layout.addWidget(QLabel("Fuente"))
        self.source_combo = QComboBox()
        self.source_combo.currentIndexChanged.connect(
            self._source_changed
        )
        layout.addWidget(self.source_combo)

        row = QHBoxLayout()
        row.addWidget(QLabel("Nivel"))
        self.mode_label = QLabel("IDLE")
        self.mode_label.setObjectName("muted")
        row.addStretch(1)
        row.addWidget(self.mode_label)
        layout.addLayout(row)

        self.meter = QProgressBar()
        self.meter.setRange(0, 100)
        self.meter.setValue(0)
        self.meter.setTextVisible(False)
        layout.addWidget(self.meter)

        self.sensitivity_slider = self._add_slider(
            layout,
            "Sensibilidad",
            0,
            100,
            int(
                self._settings.value(
                    "audio/sensitivity",
                    59,
                )
            ),
            self._sensitivity_changed,
        )
        self.threshold_slider = self._add_slider(
            layout,
            "Umbral",
            1,
            99,
            int(
                self._settings.value(
                    "audio/threshold",
                    9,
                )
            ),
            self._threshold_changed,
        )
        self.hysteresis_slider = self._add_slider(
            layout,
            "Histeresis",
            0,
            40,
            int(
                self._settings.value(
                    "audio/hysteresis",
                    5,
                )
            ),
            self._hysteresis_changed,
        )
        self.attack_slider = self._add_slider(
            layout,
            "Ataque",
            0,
            500,
            int(
                self._settings.value(
                    "audio/attack_ms",
                    30,
                )
            ),
            self._attack_changed,
            suffix=" ms",
        )
        self.release_slider = self._add_slider(
            layout,
            "Release",
            0,
            1000,
            int(
                self._settings.value(
                    "audio/release_ms",
                    180,
                )
            ),
            self._release_changed,
            suffix=" ms",
        )

        self.status_label = QLabel("Sin fuente seleccionada")
        self.status_label.setObjectName("muted")
        self.status_label.setWordWrap(True)
        layout.addWidget(self.status_label)
        layout.addStretch(1)

    def set_automatic(self, enabled: bool) -> None:
        self.auto_checkbox.setChecked(bool(enabled))

    def reapply_current_mode(self) -> None:
        self.engine.request_current_mode()

    def _add_slider(
        self,
        parent_layout: QVBoxLayout,
        label: str,
        minimum: int,
        maximum: int,
        value: int,
        callback,
        *,
        suffix: str = "",
    ) -> QSlider:
        header = QHBoxLayout()
        header.addWidget(QLabel(label))
        header.addStretch(1)

        value_label = QLabel(f"{value}{suffix}")
        value_label.setObjectName("muted")
        header.addWidget(value_label)
        parent_layout.addLayout(header)

        slider = QSlider(Qt.Orientation.Horizontal)
        slider.setRange(minimum, maximum)
        slider.setValue(value)

        def changed(current: int) -> None:
            value_label.setText(f"{current}{suffix}")
            callback(current)

        slider.valueChanged.connect(changed)
        callback(value)
        parent_layout.addWidget(slider)
        return slider

    def _reload_devices(self) -> None:
        current_key = self.source_combo.currentData()
        saved_key = str(
            self._settings.value("audio/source_key", "") or ""
        )
        saved_kind = str(
            self._settings.value("audio/source_kind", "") or ""
        )
        saved_description = str(
            self._settings.value(
                "audio/source_description",
                "",
            )
            or ""
        )

        sources: list[dict] = []

        for device in QMediaDevices.audioInputs():
            device_id = bytes(device.id()).hex()
            description = device.description()
            key = f"input:{device_id}"

            label = f"🎙 Mic · {description}"
            if device.isDefault():
                label += " · predeterminado"

            sources.append(
                {
                    "kind": "input",
                    "key": key,
                    "description": description,
                    "label": label,
                    "device": device,
                }
            )

        for info in self.engine.loopback_devices():
            description = str(
                info.get("display_name")
                or info.get("name")
                or "Salida"
            )
            key = self._loopback_key(info)

            label = f"🔊 Salida · {description}"
            if info.get("is_default"):
                label += " · predeterminada"

            sources.append(
                {
                    "kind": "loopback",
                    "key": key,
                    "description": description,
                    "label": label,
                    "device": info,
                }
            )

        self._sources = sources

        self.source_combo.blockSignals(True)
        self.source_combo.clear()
        self.source_combo.addItem("Sin fuente", None)

        selected_index = 0

        for index, source in enumerate(sources, start=1):
            self.source_combo.addItem(
                source["label"],
                source["key"],
            )

            key = source["key"]
            kind = source["kind"]
            description = source["description"]

            if current_key is not None and key == current_key:
                selected_index = index
            elif (
                current_key is None
                and saved_key
                and key == saved_key
            ):
                selected_index = index
            elif (
                current_key is None
                and not saved_key
                and saved_kind == kind
                and saved_description
                and description == saved_description
            ):
                selected_index = index

        self.source_combo.setCurrentIndex(selected_index)
        self.source_combo.blockSignals(False)

        if selected_index > 0:
            selected_key = str(
                self.source_combo.itemData(selected_index)
                or ""
            )
            if (
                not self.engine.is_running
                or selected_key != self._active_source_key
            ):
                self._source_changed(selected_index)
        elif self.engine.is_running:
            self.engine.stop()
            self._active_source_key = ""
            self.status_label.setText("Fuente desconectada")

    def _source_changed(self, index: int) -> None:
        if index <= 0:
            self._settings.remove("audio/source_kind")
            self._settings.remove("audio/source_key")
            self._settings.remove(
                "audio/source_description"
            )
            self._settings.sync()

            self.engine.stop()
            self._active_source_key = ""
            self.status_label.setText(
                "Sin fuente seleccionada"
            )
            return

        source_index = index - 1
        if source_index >= len(self._sources):
            return

        source = self._sources[source_index]
        kind = str(source["kind"])
        key = str(source["key"])
        description = str(source["description"])

        self._settings.setValue("audio/source_kind", kind)
        self._settings.setValue("audio/source_key", key)
        self._settings.setValue(
            "audio/source_description",
            description,
        )
        self._settings.sync()

        if kind == "loopback":
            started = self.engine.start_loopback(
                source["device"]
            )
        else:
            started = self.engine.start_input(
                source["device"]
            )

        self._active_source_key = key if started else ""

    def _automatic_changed(self, enabled: bool) -> None:
        self._settings.setValue(
            "audio/automatic",
            bool(enabled),
        )
        self.engine.set_automatic(enabled)

    def _sensitivity_changed(self, value: int) -> None:
        self._settings.setValue(
            "audio/sensitivity",
            int(value),
        )
        self.engine.set_sensitivity(value)

    def _threshold_changed(self, value: int) -> None:
        self._settings.setValue(
            "audio/threshold",
            int(value),
        )
        self.engine.set_threshold(value)

    def _hysteresis_changed(self, value: int) -> None:
        self._settings.setValue(
            "audio/hysteresis",
            int(value),
        )
        self.engine.set_hysteresis(value)

    def _attack_changed(self, value: int) -> None:
        self._settings.setValue(
            "audio/attack_ms",
            int(value),
        )
        self.engine.set_attack_ms(value)

    def _release_changed(self, value: int) -> None:
        self._settings.setValue(
            "audio/release_ms",
            int(value),
        )
        self.engine.set_release_ms(value)

    def _setting_bool(
        self,
        key: str,
        default: bool,
    ) -> bool:
        value = self._settings.value(key, default)

        if isinstance(value, bool):
            return value
        if isinstance(value, str):
            return value.strip().lower() in (
                "1",
                "true",
                "yes",
                "on",
            )
        return bool(value)

    def _level_changed(self, level: int) -> None:
        self.meter.setValue(level)
        self.levelChanged.emit(level)

    def _status_changed(self, text: str) -> None:
        self.status_label.setText(text)
        self.statusChanged.emit(text)

    def _mode_requested(self, mode: str) -> None:
        self.mode_label.setText(mode.upper())
        self.modeRequested.emit(mode)

    @staticmethod
    def _loopback_key(info: dict) -> str:
        name = str(info.get("name", "") or "").casefold()
        channels = int(info.get("channels", 0) or 0)
        rate = int(info.get("rate", 0) or 0)
        return f"loopback:{name}|{channels}|{rate}"
