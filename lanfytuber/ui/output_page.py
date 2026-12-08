from __future__ import annotations

from PySide6.QtCore import QSettings
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import (
    QComboBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from ..runtime.obs_bridge import ObsBridge


class OutputPage(QWidget):
    """Transparent OBS Browser Source output controls."""

    def __init__(self, parent=None) -> None:
        super().__init__(parent)

        self._settings = QSettings()
        self.bridge = ObsBridge(self)
        self._client_count = 0

        self._build_ui()

        self.bridge.runningChanged.connect(
            self._bridge_running_changed
        )
        self.bridge.clientCountChanged.connect(
            self._client_count_changed
        )

    def _build_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(11)

        title = QLabel("Salida")
        title.setObjectName("sectionTitle")
        layout.addWidget(title)

        subtitle = QLabel(
            "Puente local para OBS Browser Source. "
            "Sólo envía el personaje sobre transparencia."
        )
        subtitle.setObjectName("sectionSubtitle")
        subtitle.setWordWrap(True)
        layout.addWidget(subtitle)

        self.status_label = QLabel("●  Puente detenido")
        self.status_label.setObjectName("muted")
        layout.addWidget(self.status_label)

        self.toggle_button = QPushButton("Iniciar puente OBS")
        self.toggle_button.clicked.connect(
            self._toggle_bridge
        )
        layout.addWidget(self.toggle_button)

        layout.addWidget(QLabel("URL para OBS"))

        self.url_edit = QLineEdit()
        self.url_edit.setReadOnly(True)
        self.url_edit.setText(
            "Inicia el puente para obtener la URL"
        )
        layout.addWidget(self.url_edit)

        copy_row = QHBoxLayout()
        self.copy_button = QPushButton("Copiar URL")
        self.copy_button.clicked.connect(self._copy_url)
        copy_row.addWidget(self.copy_button)
        copy_row.addStretch(1)
        layout.addLayout(copy_row)

        layout.addWidget(QLabel("Resolución recomendada"))

        self.resolution_combo = QComboBox()
        self.resolution_combo.addItems(
            [
                "1920 × 1080",
                "1280 × 720",
                "1080 × 1080",
                "720 × 720",
            ]
        )
        saved_resolution = str(
            self._settings.value(
                "output/resolution",
                "1920 × 1080",
            )
            or "1920 × 1080"
        )
        index = self.resolution_combo.findText(
            saved_resolution
        )
        if index >= 0:
            self.resolution_combo.setCurrentIndex(index)
        self.resolution_combo.currentTextChanged.connect(
            self._resolution_changed
        )
        layout.addWidget(self.resolution_combo)

        fps = QLabel("FPS recomendado en OBS: 30")
        fps.setObjectName("muted")
        layout.addWidget(fps)

        steps = QLabel(
            "OBS → Fuentes → + → Navegador\n"
            "Pega la URL y usa la resolución indicada arriba.\n"
            "El fondo de la fuente debe permanecer transparente."
        )
        steps.setObjectName("muted")
        steps.setWordWrap(True)
        layout.addWidget(steps)

        layout.addStretch(1)

    def set_image(self, path: str) -> None:
        self.bridge.set_image(path)

    def clear_image(self) -> None:
        self.bridge.clear_image()

    def set_transform(
        self,
        scale_x: float,
        scale_y: float,
        rotation: float,
        offset_y: float,
        anchor: str,
    ) -> None:
        self.bridge.set_transform(
            scale_x,
            scale_y,
            rotation,
            offset_y,
            anchor,
        )

    def stop_bridge(self) -> None:
        self.bridge.stop()

    def _toggle_bridge(self) -> None:
        if self.bridge.is_running:
            self.bridge.stop()
        else:
            self.bridge.start()

    def _copy_url(self) -> None:
        if not self.bridge.is_running:
            if not self.bridge.start():
                return

        url = self.bridge.url
        QGuiApplication.clipboard().setText(url)
        self.url_edit.setText(url)
        self.status_label.setText(
            "●  URL copiada · esperando OBS"
            if self._client_count <= 0
            else "●  URL copiada · OBS conectado"
        )

    def _bridge_running_changed(
        self,
        running: bool,
        detail: str,
    ) -> None:
        if running:
            self.url_edit.setText(detail)
            self.toggle_button.setText("Detener puente OBS")
            if self._client_count > 0:
                self.status_label.setText(
                    f"●  OBS conectado · {self._client_count}"
                )
            else:
                self.status_label.setText(
                    "●  Puente activo · esperando OBS"
                )
        else:
            self.toggle_button.setText("Iniciar puente OBS")
            self._client_count = 0
            self.status_label.setText(
                "●  Puente detenido"
                if not detail
                else f"●  {detail}"
            )

    def _client_count_changed(self, count: int) -> None:
        self._client_count = max(0, int(count))

        if not self.bridge.is_running:
            return

        if self._client_count > 0:
            self.status_label.setText(
                f"●  OBS conectado · {self._client_count}"
            )
        else:
            self.status_label.setText(
                "●  Puente activo · esperando OBS"
            )

    def _resolution_changed(self, value: str) -> None:
        self._settings.setValue(
            "output/resolution",
            value,
        )
        self._settings.sync()
