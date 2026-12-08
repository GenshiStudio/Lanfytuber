from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QButtonGroup,
    QCheckBox,
    QComboBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QProgressBar,
    QPushButton,
    QSlider,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from .audio_page import AudioPage
from .character_page import CharacterPage
from .widgets.character_preview import CharacterPreview


class MainWindow(QMainWindow):
    """Main configuration window for Lanfytuber."""

    NAV_ITEMS = (
        ("Personaje", "Personaje"),
        ("Audio", "Audio"),
        ("Movimiento", "Movimiento"),
        ("Salida", "Salida"),
        ("Avanzado", "Avanzado"),
    )

    def __init__(self) -> None:
        super().__init__()

        self.setWindowTitle("Lanfytuber")
        self.resize(1100, 680)
        self.setMinimumSize(940, 580)

        root = QWidget(self)
        root_layout = QVBoxLayout(root)
        root_layout.setContentsMargins(10, 10, 10, 10)
        root_layout.setSpacing(8)

        body = QHBoxLayout()
        body.setSpacing(8)

        self.sidebar = self._build_sidebar()
        self.controls_panel, self.page_stack = self._build_controls_panel()
        self.preview_panel = self._build_preview_panel()

        body.addWidget(self.sidebar)
        body.addWidget(self.controls_panel)
        body.addWidget(self.preview_panel, 1)

        root_layout.addLayout(body, 1)
        root_layout.addWidget(self._build_footer())

        self.setCentralWidget(root)
        self._select_page(0)

    def _build_sidebar(self) -> QFrame:
        frame = QFrame()
        frame.setObjectName("sidebar")
        frame.setFixedWidth(160)

        layout = QVBoxLayout(frame)
        layout.setContentsMargins(12, 14, 12, 12)
        layout.setSpacing(4)

        brand = QLabel("LANFYTUBER")
        brand.setObjectName("brand")
        layout.addWidget(brand)

        self.nav_group = QButtonGroup(self)
        self.nav_group.setExclusive(True)

        for index, (label, _) in enumerate(self.NAV_ITEMS):
            button = QPushButton(label)
            button.setCheckable(True)
            button.setProperty("navButton", True)
            self.nav_group.addButton(button, index)
            layout.addWidget(button)

        self.nav_group.idClicked.connect(self._select_page)
        layout.addStretch(1)

        version = QLabel("v0.5 · audio engine")
        version.setObjectName("muted")
        layout.addWidget(version)

        return frame

    def _build_controls_panel(self) -> tuple[QFrame, QStackedWidget]:
        frame = QFrame()
        frame.setObjectName("controlsPanel")
        frame.setFixedWidth(380)

        layout = QVBoxLayout(frame)
        layout.setContentsMargins(16, 16, 16, 16)

        stack = QStackedWidget()

        self.character_page = CharacterPage()
        self.character_page.previewRequested.connect(self._show_preview)
        self.character_page.previewCleared.connect(self._clear_preview)
        self.character_page.statusChanged.connect(self._set_status)

        self.audio_page = AudioPage()
        self.audio_page.levelChanged.connect(self._set_audio_level)
        self.audio_page.modeRequested.connect(self._audio_mode_requested)
        self.character_page.manualOverrideRequested.connect(
            self._manual_audio_override
        )

        stack.addWidget(self.character_page)
        stack.addWidget(self.audio_page)
        stack.addWidget(self._movement_page())
        stack.addWidget(self._output_page())
        stack.addWidget(self._advanced_page())

        layout.addWidget(stack)
        return frame, stack

    def _build_preview_panel(self) -> QFrame:
        frame = QFrame()
        frame.setObjectName("previewPanel")
        frame.setMinimumWidth(390)

        layout = QVBoxLayout(frame)
        layout.setContentsMargins(16, 14, 16, 16)
        layout.setSpacing(10)

        title_row = QHBoxLayout()
        title = QLabel("Preview")
        title.setObjectName("sectionTitle")
        title_row.addWidget(title)
        title_row.addStretch(1)

        self.preview_state_label = QLabel("Sin selección")
        self.preview_state_label.setObjectName("muted")
        title_row.addWidget(self.preview_state_label)
        layout.addLayout(title_row)

        canvas = QFrame()
        canvas.setObjectName("previewCanvas")
        canvas.setFrameShape(QFrame.Shape.StyledPanel)

        canvas_layout = QVBoxLayout(canvas)
        canvas_layout.setContentsMargins(12, 12, 12, 12)

        self.character_preview = CharacterPreview()
        canvas_layout.addWidget(self.character_preview)

        layout.addWidget(canvas, 1)

        hint = QLabel(
            "Selecciona un clip para reproducirlo en loop; selecciona una imagen para pausar el preview."
        )
        hint.setObjectName("muted")
        hint.setWordWrap(True)
        layout.addWidget(hint)

        return frame

    def _build_footer(self) -> QFrame:
        frame = QFrame()
        frame.setObjectName("footer")
        frame.setFixedHeight(50)

        layout = QHBoxLayout(frame)
        layout.setContentsMargins(12, 8, 10, 8)
        layout.setSpacing(10)

        layout.addWidget(QLabel("Audio"))

        self.footer_audio_meter = QProgressBar()
        self.footer_audio_meter.setRange(0, 100)
        self.footer_audio_meter.setValue(0)
        self.footer_audio_meter.setTextVisible(False)
        self.footer_audio_meter.setFixedWidth(190)
        layout.addWidget(self.footer_audio_meter)

        layout.addStretch(1)

        self.status_label = QLabel("●  Configurando personaje")
        self.status_label.setObjectName("muted")
        layout.addWidget(self.status_label)

        self.start_button = QPushButton("Iniciar")
        self.start_button.setEnabled(False)
        self.start_button.setToolTip(
            "Se habilitará al conectar el runtime de streaming."
        )
        layout.addWidget(self.start_button)

        return frame

    def _show_preview(self, path: str, label: str) -> None:
        if self.character_preview.set_image(path):
            self.preview_state_label.setText(label)

    def _clear_preview(self) -> None:
        self.character_preview.clear()
        self.preview_state_label.setText("Sin selección")

    def _set_status(self, text: str) -> None:
        self.status_label.setText(text)

    def _set_audio_level(self, level: int) -> None:
        self.footer_audio_meter.setValue(level)

    def _audio_mode_requested(self, mode: str) -> None:
        self.character_page.apply_audio_mode(mode)

    def _manual_audio_override(self) -> None:
        self.audio_page.set_automatic(False)

    def _select_page(self, index: int) -> None:
        self.page_stack.setCurrentIndex(index)
        button = self.nav_group.button(index)
        if button is not None:
            button.setChecked(True)

    def _section_header(self, title: str, subtitle: str) -> QVBoxLayout:
        header = QVBoxLayout()
        header.setSpacing(4)

        title_label = QLabel(title)
        title_label.setObjectName("sectionTitle")
        header.addWidget(title_label)

        subtitle_label = QLabel(subtitle)
        subtitle_label.setObjectName("sectionSubtitle")
        subtitle_label.setWordWrap(True)
        header.addWidget(subtitle_label)

        return header

    def _separator(self) -> QFrame:
        line = QFrame()
        line.setObjectName("separator")
        return line

    def _slider_block(
        self,
        label: str,
        value: int,
        minimum: int = 0,
        maximum: int = 100,
    ) -> QVBoxLayout:
        block = QVBoxLayout()
        block.setSpacing(3)

        header = QHBoxLayout()
        caption = QLabel(label)
        value_label = QLabel(str(value))
        value_label.setObjectName("muted")
        header.addWidget(caption)
        header.addStretch(1)
        header.addWidget(value_label)
        block.addLayout(header)

        slider = QSlider(Qt.Orientation.Horizontal)
        slider.setRange(minimum, maximum)
        slider.setValue(value)
        slider.valueChanged.connect(
            lambda current, target=value_label: target.setText(str(current))
        )
        block.addWidget(slider)

        return block

    def _audio_page(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(13)

        layout.addLayout(
            self._section_header(
                "Audio",
                "Fuente y respuesta de voz. El medidor será sólo de configuración.",
            )
        )
        layout.addWidget(self._separator())

        layout.addWidget(QLabel("Fuente de audio"))
        source = QComboBox()
        source.addItem("Sin fuente seleccionada")
        source.addItem("Micrófono")
        source.addItem("Loopback del sistema")
        source.addItem("Cable virtual")
        layout.addWidget(source)

        layout.addWidget(QLabel("Nivel"))
        meter = QProgressBar()
        meter.setRange(0, 100)
        meter.setValue(0)
        meter.setTextVisible(False)
        layout.addWidget(meter)

        layout.addLayout(self._slider_block("Sensibilidad", 50))
        layout.addLayout(self._slider_block("Umbral", 35))
        layout.addLayout(self._slider_block("Suavizado", 60))

        gate = QCheckBox("Noise gate")
        gate.setChecked(True)
        layout.addWidget(gate)
        layout.addStretch(1)
        return page

    def _movement_page(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(13)

        layout.addLayout(
            self._section_header(
                "Movimiento",
                "Respuesta visual simple basada en la energía de la voz.",
            )
        )
        layout.addWidget(self._separator())

        layout.addLayout(self._slider_block("Rebote", 35))
        layout.addLayout(self._slider_block("Inclinación", 20))
        layout.addLayout(self._slider_block("Intensidad", 50))
        layout.addLayout(self._slider_block("Suavizado", 65))

        blink = QCheckBox("Parpadeo automático")
        blink.setChecked(True)
        layout.addWidget(blink)
        layout.addStretch(1)
        return page

    def _output_page(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(12)

        layout.addLayout(
            self._section_header(
                "Salida",
                "Ventana limpia que OBS capturará sin mostrar la interfaz.",
            )
        )
        layout.addWidget(self._separator())

        layout.addWidget(QLabel("FPS"))
        fps = QComboBox()
        fps.addItems(["15", "30", "60"])
        fps.setCurrentText("30")
        layout.addWidget(fps)

        layout.addWidget(QLabel("Fondo"))
        background = QComboBox()
        background.addItems(["Transparente", "Verde", "Azul", "Personalizado"])
        layout.addWidget(background)

        layout.addWidget(QLabel("Resolución"))
        resolution = QComboBox()
        resolution.addItems(["Auto", "1280 × 720", "1920 × 1080"])
        layout.addWidget(resolution)

        always_on_top = QCheckBox("Ventana siempre visible")
        click_through = QCheckBox("Click-through")
        layout.addWidget(always_on_top)
        layout.addWidget(click_through)

        layout.addWidget(self._separator())

        start = QPushButton("Iniciar modo Stream")
        start.setEnabled(False)
        start.setToolTip("Pendiente del runtime de salida.")
        layout.addWidget(start)
        layout.addStretch(1)
        return page

    def _advanced_page(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(11)

        layout.addLayout(
            self._section_header(
                "Avanzado",
                "Diagnóstico ligero para desarrollo y reportes de rendimiento.",
            )
        )
        layout.addWidget(self._separator())

        rows = (
            ("FPS actual", "—"),
            ("Frame time", "—"),
            ("CPU", "—"),
            ("RAM", "—"),
            ("Audio latency", "—"),
            ("Dropped frames", "0"),
        )

        for name, value in rows:
            row = QHBoxLayout()
            row.addWidget(QLabel(name))
            row.addStretch(1)
            value_label = QLabel(value)
            value_label.setObjectName("muted")
            row.addWidget(value_label)
            layout.addLayout(row)

        layout.addWidget(self._separator())

        diagnostic = QPushButton("Copiar diagnóstico")
        diagnostic.setEnabled(False)
        layout.addWidget(diagnostic)
        layout.addStretch(1)
        return page
