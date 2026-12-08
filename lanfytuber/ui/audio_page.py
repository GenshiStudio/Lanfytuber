from __future__ import annotations

from PySide6.QtCore import Qt, Signal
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

    def _build_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(11)

        title = QLabel("Audio")
        title.setObjectName("sectionTitle")
        layout.addWidget(title)

        self.auto_checkbox = QCheckBox("Control automático Idle / Talk")
        self.auto_checkbox.setChecked(True)
        self.auto_checkbox.toggled.connect(self.engine.set_automatic)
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
            50,
            self.engine.set_sensitivity,
        )
        self.threshold_slider = self._add_slider(
            layout,
            "Umbral",
            1,
            99,
            35,
            self.engine.set_threshold,
        )
        self.hysteresis_slider = self._add_slider(
            layout,
            "Histeresis",
            0,
            40,
            8,
            self.engine.set_hysteresis,
        )
        self.attack_slider = self._add_slider(
            layout,
            "Ataque",
            0,
            500,
            40,
            self.engine.set_attack_ms,
            suffix=" ms",
        )
        self.release_slider = self._add_slider(
            layout,
            "Release",
            0,
            1000,
            220,
            self.engine.set_release_ms,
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
        parent_layout.addWidget(slider)
        return slider

    def _reload_devices(self) -> None:
        current_id = self.source_combo.currentData()
        self._devices = list(QMediaDevices.audioInputs())

        self.source_combo.blockSignals(True)
        self.source_combo.clear()
        self.source_combo.addItem("Sin entrada", None)

        selected_index = 0
        for index, device in enumerate(self._devices, start=1):
            device_id = bytes(device.id())
            label = device.description()
            if device.isDefault():
                label += " · predeterminado"
            self.source_combo.addItem(label, device_id)

            if current_id is not None and device_id == current_id:
                selected_index = index

        self.source_combo.setCurrentIndex(selected_index)
        self.source_combo.blockSignals(False)

        if selected_index == 0 and self.engine.is_running:
            self.engine.stop()
            self.status_label.setText("Entrada desconectada")

    def _source_changed(self, index: int) -> None:
        if index <= 0:
            self.engine.stop()
            self.status_label.setText("Sin entrada seleccionada")
            return

        device_index = index - 1
        if device_index >= len(self._devices):
            return

        self.engine.start(self._devices[device_index])

    def _level_changed(self, level: int) -> None:
        self.meter.setValue(level)
        self.levelChanged.emit(level)

    def _status_changed(self, text: str) -> None:
        self.status_label.setText(text)
        self.statusChanged.emit(text)

    def _mode_requested(self, mode: str) -> None:
        self.mode_label.setText(mode.upper())
        self.modeRequested.emit(mode)
