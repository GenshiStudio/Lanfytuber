from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QButtonGroup,
    QCheckBox,
    QComboBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMainWindow,
    QProgressBar,
    QPushButton,
    QSlider,
    QSpinBox,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)


class MainWindow(QMainWindow):
    """First UI shell for Lanfytuber.

    This intentionally contains no audio capture, rendering backend or stream
    runtime yet. The goal is to lock down navigation, proportions and the
    minimum set of controls before wiring behavior into the application.
    """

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
        self.resize(1040, 650)
        self.setMinimumSize(900, 560)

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

        version = QLabel("v0.1 · UI shell")
        version.setObjectName("muted")
        layout.addWidget(version)

        return frame

    def _build_controls_panel(self) -> tuple[QFrame, QStackedWidget]:
        frame = QFrame()
        frame.setObjectName("controlsPanel")
        frame.setFixedWidth(310)

        layout = QVBoxLayout(frame)
        layout.setContentsMargins(16, 16, 16, 16)

        stack = QStackedWidget()
        stack.addWidget(self._character_page())
        stack.addWidget(self._audio_page())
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

        state = QLabel("Idle")
        state.setObjectName("muted")
        title_row.addWidget(state)
        layout.addLayout(title_row)

        canvas = QFrame()
        canvas.setFrameShape(QFrame.Shape.StyledPanel)
        canvas.setStyleSheet(
            "QFrame { background: #111316; border: 1px solid #30343a; }"
        )

        canvas_layout = QVBoxLayout(canvas)
        placeholder = QLabel(
            "Vista previa del personaje\n\n"
            "El motor de render se conectará en la siguiente etapa."
        )
        placeholder.setObjectName("previewPlaceholder")
        placeholder.setAlignment(Qt.AlignmentFlag.AlignCenter)
        canvas_layout.addWidget(placeholder)

        layout.addWidget(canvas, 1)

        hint = QLabel("El preview permanecerá visible mientras cambias de sección.")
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

        audio_label = QLabel("Audio")
        layout.addWidget(audio_label)

        meter = QProgressBar()
        meter.setRange(0, 100)
        meter.setValue(0)
        meter.setTextVisible(False)
        meter.setFixedWidth(190)
        layout.addWidget(meter)

        layout.addStretch(1)

        status = QLabel("●  Listo · sin backend")
        status.setObjectName("muted")
        layout.addWidget(status)

        start_button = QPushButton("Iniciar")
        start_button.setEnabled(False)
        start_button.setToolTip("Se habilitará al conectar el runtime de streaming.")
        layout.addWidget(start_button)

        return frame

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

    def _file_slot(self, label: str, optional: bool = False) -> QVBoxLayout:
        block = QVBoxLayout()
        block.setSpacing(5)

        text = label + (" · opcional" if optional else "")
        caption = QLabel(text)
        block.addWidget(caption)

        row = QHBoxLayout()
        row.setSpacing(6)

        path = QLineEdit()
        path.setReadOnly(True)
        path.setPlaceholderText("Sin imagen")
        row.addWidget(path, 1)

        choose = QPushButton("Elegir")
        choose.setEnabled(False)
        choose.setToolTip("Se conectará al cargador de personaje en la siguiente etapa.")
        row.addWidget(choose)

        block.addLayout(row)
        return block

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
        slider.valueChanged.connect(lambda current, target=value_label: target.setText(str(current)))
        block.addWidget(slider)

        return block

    def _character_page(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(12)

        layout.addLayout(
            self._section_header(
                "Personaje",
                "Imágenes base del PNGTuber. El rig por piezas vendrá después.",
            )
        )
        layout.addWidget(self._separator())

        layout.addLayout(self._file_slot("Idle"))
        layout.addLayout(self._file_slot("Talking"))
        layout.addLayout(self._file_slot("Blink", optional=True))
        layout.addLayout(self._file_slot("Talking + Blink", optional=True))

        layout.addWidget(self._separator())

        project_row = QHBoxLayout()
        load_project = QPushButton("Cargar proyecto")
        save_project = QPushButton("Guardar")
        load_project.setEnabled(False)
        save_project.setEnabled(False)
        project_row.addWidget(load_project)
        project_row.addWidget(save_project)
        layout.addLayout(project_row)

        layout.addStretch(1)
        return page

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
