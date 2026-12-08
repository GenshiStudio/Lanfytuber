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
    """Audio input configuration and live voice gate controls."""

    levelChanged = Signal(int)
    modeRequested = Signal(str)
    statusChanged = Signal(str)

    def __init__(self, parent=None) -> None:
        super().__init__(parent)

        self.engine = AudioEngine(self)
        self._settings = QSettings()
        self._migrate_settings()
        self._media_devices = QMediaDevices(self)
        self._devices = []

        self._build_ui()

        self.engine.levelChanged.connect(self._level_changed)
        self.engine.modeRequested.connect(self._mode_requested)
        self.engine.statusChanged.connect(self._status_changed)
        self._media_devices.audioInputsChanged.connect(
            self._reload_devices
        )

        self._reload_devices()

    def _migrate_settings(self) -> None:
        """Repair preferences written by pre-sync V0.5 builds."""
        version = int(
            self._settings.value("audio/settings_version", 0) or 0
        )

        if version < 2:
            # Older builds could persist automatic=False just by clicking
            # the red/green manual preview buttons. That stale value leaves
            # the audio meter alive but disconnects Idle/Talk switching.
            self._settings.setValue("audio/automatic", True)
            self._settings.setValue("audio/settings_version", 2)
            self._settings.sync()

    def _build_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(11)

        title = QLabel("Audio")
        title.setObjectName("sectionTitle")
        layout.addWidget(title)

        self.auto_checkbox = QCheckBox("Control automático Idle / Talk")
        auto_enabled = self._setting_bool("audio/automatic", True)
        self.auto_checkbox.setChecked(auto_enabled)
        self.engine.set_automatic(auto_enabled)
        self.auto_checkbox.toggled.connect(self._automatic_changed)
        layout.addWidget(self.auto_checkbox)

        layout.addWidget(QLabel("Entrada"))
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
            int(self._settings.value("audio/sensitivity", 59)),
            self._sensitivity_changed,
        )
        self.threshold_slider = self._add_slider(
            layout,
            "Umbral",
            1,
            99,
            int(self._settings.value("audio/threshold", 9)),
            self._threshold_changed,
        )
        self.hysteresis_slider = self._add_slider(
            layout,
            "Histeresis",
            0,
            40,
            int(self._settings.value("audio/hysteresis", 5)),
            self._hysteresis_changed,
        )
        self.attack_slider = self._add_slider(
            layout,
            "Ataque",
            0,
            500,
            int(self._settings.value("audio/attack_ms", 30)),
            self._attack_changed,
            suffix=" ms",
        )
        self.release_slider = self._add_slider(
            layout,
            "Release",
            0,
            1000,
            int(self._settings.value("audio/release_ms", 180)),
            self._release_changed,
            suffix=" ms",
        )

        self.status_label = QLabel("Sin entrada seleccionada")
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
        current_id = self.source_combo.currentData()
        saved_id = str(self._settings.value("audio/input_id", "") or "")
        saved_description = str(
            self._settings.value("audio/input_description", "") or ""
        )
        self._devices = list(QMediaDevices.audioInputs())

        self.source_combo.blockSignals(True)
        self.source_combo.clear()
        self.source_combo.addItem("Sin entrada", None)

        selected_index = 0
        for index, device in enumerate(self._devices, start=1):
            device_id = bytes(device.id())
            device_hex = device_id.hex()
            description = device.description()
            label = description
            if device.isDefault():
                label += " · predeterminado"
            self.source_combo.addItem(label, device_id)

            if current_id is not None and device_id == current_id:
                selected_index = index
            elif (
                current_id is None
                and saved_id
                and device_hex == saved_id
            ):
                selected_index = index
            elif (
                current_id is None
                and not saved_id
                and saved_description
                and description == saved_description
            ):
                selected_index = index

        self.source_combo.setCurrentIndex(selected_index)
        self.source_combo.blockSignals(False)

        if selected_index > 0 and not self.engine.is_running:
            self._source_changed(selected_index)
        elif selected_index == 0 and self.engine.is_running:
            self.engine.stop()
            self.status_label.setText("Entrada desconectada")

    def _source_changed(self, index: int) -> None:
        if index <= 0:
            self._settings.remove("audio/input_id")
            self._settings.remove("audio/input_description")
            self.engine.stop()
            self.status_label.setText("Sin entrada seleccionada")
            return

        device_index = index - 1
        if device_index >= len(self._devices):
            return

        device = self._devices[device_index]
        self._settings.setValue(
            "audio/input_id",
            bytes(device.id()).hex(),
        )
        self._settings.setValue(
            "audio/input_description",
            device.description(),
        )
        self.engine.start(device)

    def _automatic_changed(self, enabled: bool) -> None:
        self._settings.setValue("audio/automatic", bool(enabled))
        self.engine.set_automatic(enabled)

    def _sensitivity_changed(self, value: int) -> None:
        self._settings.setValue("audio/sensitivity", int(value))
        self.engine.set_sensitivity(value)

    def _threshold_changed(self, value: int) -> None:
        self._settings.setValue("audio/threshold", int(value))
        self.engine.set_threshold(value)

    def _hysteresis_changed(self, value: int) -> None:
        self._settings.setValue("audio/hysteresis", int(value))
        self.engine.set_hysteresis(value)

    def _attack_changed(self, value: int) -> None:
        self._settings.setValue("audio/attack_ms", int(value))
        self.engine.set_attack_ms(value)

    def _release_changed(self, value: int) -> None:
        self._settings.setValue("audio/release_ms", int(value))
        self.engine.set_release_ms(value)

    def _setting_bool(self, key: str, default: bool) -> bool:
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
