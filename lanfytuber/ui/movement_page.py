from __future__ import annotations

from PySide6.QtCore import QSettings, Qt
from PySide6.QtWidgets import (
    QButtonGroup,
    QCheckBox,
    QComboBox,
    QHBoxLayout,
    QLabel,
    QSlider,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from ..runtime.movement_engine import MovementEngine, MovementProfile


class MovementPage(QWidget):
    """Editor for mode, clip and frame transition movement profiles."""

    LEVEL_LABELS = {
        "mode": "Modo",
        "clip": "Clip",
        "frame": "Imagen",
    }

    DEFAULTS = {
        "mode": MovementProfile(
            intensity=55,
            bounce=30,
            squash=25,
            tilt=3,
            smoothing=72,
        ),
        "clip": MovementProfile(
            intensity=38,
            bounce=18,
            squash=15,
            tilt=2,
            smoothing=64,
        ),
        "frame": MovementProfile(
            intensity=22,
            bounce=8,
            squash=7,
            tilt=1,
            smoothing=55,
        ),
    }

    def __init__(self, parent=None) -> None:
        super().__init__(parent)

        self._settings = QSettings()
        self.engine = MovementEngine(self)
        self._current_level = "mode"
        self._loading_controls = False
        self._profiles = {
            level: self._load_profile(level)
            for level in self.engine.LEVELS
        }

        self.engine.set_master_enabled(
            self._setting_bool(
                "movement/enabled",
                True,
            )
        )
        for level, profile in self._profiles.items():
            self.engine.set_profile(level, profile)

        self._value_labels: dict[str, QLabel] = {}
        self._sliders: dict[str, QSlider] = {}

        self._build_ui()
        self._load_controls("mode")

    def trigger_event(self, level: str) -> None:
        self.engine.trigger(level)

    def reset(self) -> None:
        self.engine.reset()

    def _build_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(10)

        title = QLabel("Movimiento")
        title.setObjectName("sectionTitle")
        layout.addWidget(title)

        self.master_checkbox = QCheckBox("Activar movimiento")
        self.master_checkbox.setChecked(
            self.engine.master_enabled
        )
        self.master_checkbox.toggled.connect(
            self._master_changed
        )
        layout.addWidget(self.master_checkbox)

        tabs = QHBoxLayout()
        tabs.setSpacing(2)

        self.tab_group = QButtonGroup(self)
        self.tab_group.setExclusive(True)

        for index, level in enumerate(
            self.engine.LEVELS
        ):
            button = QToolButton()
            button.setText(self.LEVEL_LABELS[level])
            button.setCheckable(True)
            button.setProperty("movementTab", True)
            button.setAutoRaise(True)
            self.tab_group.addButton(button, index)
            tabs.addWidget(button)

        tabs.addStretch(1)
        self.tab_group.idClicked.connect(
            self._tab_changed
        )
        layout.addLayout(tabs)

        self.profile_checkbox = QCheckBox(
            "Activar esta escala"
        )
        self.profile_checkbox.toggled.connect(
            self._profile_enabled_changed
        )
        layout.addWidget(self.profile_checkbox)

        self._add_slider(
            layout,
            "intensity",
            "Intensidad",
            0,
            100,
        )
        self._add_slider(
            layout,
            "bounce",
            "Rebote",
            0,
            100,
        )
        self._add_slider(
            layout,
            "squash",
            "Squash",
            0,
            100,
        )
        self._add_slider(
            layout,
            "tilt",
            "Inclinación",
            0,
            10,
            suffix="°",
        )
        self._add_slider(
            layout,
            "smoothing",
            "Suavizado",
            0,
            100,
        )

        anchor_row = QHBoxLayout()
        anchor_row.addWidget(QLabel("Ancla"))
        anchor_row.addStretch(1)

        self.anchor_combo = QComboBox()
        self.anchor_combo.addItem("Base", "base")
        self.anchor_combo.addItem("Centro", "center")
        self.anchor_combo.currentIndexChanged.connect(
            self._anchor_changed
        )
        anchor_row.addWidget(self.anchor_combo)
        layout.addLayout(anchor_row)

        hint = QLabel(
            "Modo > Clip > Imagen. Los impulsos se suman y "
            "Lanfytuber limita la transformación final."
        )
        hint.setObjectName("muted")
        hint.setWordWrap(True)
        layout.addWidget(hint)

        layout.addStretch(1)

        first = self.tab_group.button(0)
        if first is not None:
            first.setChecked(True)

    def _add_slider(
        self,
        parent_layout: QVBoxLayout,
        key: str,
        label: str,
        minimum: int,
        maximum: int,
        *,
        suffix: str = "",
    ) -> None:
        row = QHBoxLayout()
        row.addWidget(QLabel(label))
        row.addStretch(1)

        value_label = QLabel("")
        value_label.setObjectName("muted")
        row.addWidget(value_label)
        parent_layout.addLayout(row)

        slider = QSlider(Qt.Orientation.Horizontal)
        slider.setRange(minimum, maximum)
        slider.valueChanged.connect(
            lambda value, profile_key=key, unit=suffix:
                self._slider_changed(
                    profile_key,
                    value,
                    unit,
                )
        )
        parent_layout.addWidget(slider)

        self._sliders[key] = slider
        self._value_labels[key] = value_label

    def _tab_changed(self, index: int) -> None:
        if not 0 <= index < len(self.engine.LEVELS):
            return
        self._load_controls(
            self.engine.LEVELS[index]
        )
        self.engine.preview(self._current_level)

    def _load_controls(self, level: str) -> None:
        self._current_level = level
        profile = self._profiles[level]

        self._loading_controls = True
        try:
            self.profile_checkbox.setChecked(
                profile.enabled
            )

            values = {
                "intensity": profile.intensity,
                "bounce": profile.bounce,
                "squash": profile.squash,
                "tilt": profile.tilt,
                "smoothing": profile.smoothing,
            }

            for key, value in values.items():
                slider = self._sliders[key]
                slider.blockSignals(True)
                slider.setValue(value)
                slider.blockSignals(False)

                suffix = "°" if key == "tilt" else ""
                self._value_labels[key].setText(
                    f"{value}{suffix}"
                )

            anchor_index = self.anchor_combo.findData(
                profile.anchor
            )
            self.anchor_combo.blockSignals(True)
            self.anchor_combo.setCurrentIndex(
                max(0, anchor_index)
            )
            self.anchor_combo.blockSignals(False)
        finally:
            self._loading_controls = False

    def _master_changed(self, enabled: bool) -> None:
        self._settings.setValue(
            "movement/enabled",
            bool(enabled),
        )
        self._settings.sync()
        self.engine.set_master_enabled(enabled)
        if enabled:
            self.engine.preview(self._current_level)

    def _profile_enabled_changed(
        self,
        enabled: bool,
    ) -> None:
        if self._loading_controls:
            return

        profile = self._profiles[
            self._current_level
        ]
        profile.enabled = bool(enabled)
        self._commit_profile()
        if profile.enabled:
            self.engine.preview(self._current_level)
        else:
            self.engine.reset()

    def _slider_changed(
        self,
        key: str,
        value: int,
        suffix: str,
    ) -> None:
        self._value_labels[key].setText(
            f"{value}{suffix}"
        )
        if self._loading_controls:
            return

        profile = self._profiles[
            self._current_level
        ]
        setattr(profile, key, int(value))
        self._commit_profile()
        self.engine.preview(
            self._current_level,
            key,
        )

    def _anchor_changed(self, index: int) -> None:
        if self._loading_controls:
            return

        value = str(
            self.anchor_combo.itemData(index)
            or "base"
        )
        profile = self._profiles[
            self._current_level
        ]
        profile.anchor = value
        self._commit_profile()
        self.engine.preview(self._current_level)

    def _commit_profile(self) -> None:
        level = self._current_level
        profile = self._profiles[level]

        self.engine.set_profile(level, profile)

        prefix = f"movement/{level}"
        self._settings.setValue(
            f"{prefix}/enabled",
            profile.enabled,
        )
        self._settings.setValue(
            f"{prefix}/intensity",
            profile.intensity,
        )
        self._settings.setValue(
            f"{prefix}/bounce",
            profile.bounce,
        )
        self._settings.setValue(
            f"{prefix}/squash",
            profile.squash,
        )
        self._settings.setValue(
            f"{prefix}/tilt",
            profile.tilt,
        )
        self._settings.setValue(
            f"{prefix}/smoothing",
            profile.smoothing,
        )
        self._settings.setValue(
            f"{prefix}/anchor",
            profile.anchor,
        )
        self._settings.sync()

    def _load_profile(
        self,
        level: str,
    ) -> MovementProfile:
        default = self.DEFAULTS[level]
        prefix = f"movement/{level}"

        return MovementProfile(
            enabled=self._setting_bool(
                f"{prefix}/enabled",
                default.enabled,
            ),
            intensity=int(
                self._settings.value(
                    f"{prefix}/intensity",
                    default.intensity,
                )
            ),
            bounce=int(
                self._settings.value(
                    f"{prefix}/bounce",
                    default.bounce,
                )
            ),
            squash=int(
                self._settings.value(
                    f"{prefix}/squash",
                    default.squash,
                )
            ),
            tilt=int(
                self._settings.value(
                    f"{prefix}/tilt",
                    default.tilt,
                )
            ),
            smoothing=int(
                self._settings.value(
                    f"{prefix}/smoothing",
                    default.smoothing,
                )
            ),
            anchor=str(
                self._settings.value(
                    f"{prefix}/anchor",
                    default.anchor,
                )
                or default.anchor
            ),
        )

    def _setting_bool(
        self,
        key: str,
        default: bool,
    ) -> bool:
        value = self._settings.value(
            key,
            default,
        )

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
