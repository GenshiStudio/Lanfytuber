from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QButtonGroup,
    QCheckBox,
    QComboBox,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QSlider,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from ..core.character_project import CharacterProject, CharacterProjectError
from .widgets.character_preview import CharacterPreview
from .widgets.image_slot import ImageSlot


class MainWindow(QMainWindow):
    """Main configuration window for Lanfytuber."""

    NAV_ITEMS = (
        ("Personaje", "Personaje"),
        ("Audio", "Audio"),
        ("Movimiento", "Movimiento"),
        ("Salida", "Salida"),
        ("Avanzado", "Avanzado"),
    )

    STATE_LABELS = {
        "idle": "Idle",
        "talking": "Talking",
        "blink": "Blink",
        "talking_blink": "Talking + Blink",
    }

    def __init__(self) -> None:
        super().__init__()

        self.character = CharacterProject()
        self.current_character_state = "idle"
        self.current_project_path = ""
        self.image_slots: dict[str, ImageSlot] = {}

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
        self._update_character_controls()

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

        version = QLabel("v0.1 · character loader")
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

        self.preview_state_label = QLabel("Idle")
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
            "PNG y WebP conservan transparencia. El preview mantiene proporción "
            "al redimensionar la ventana."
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

        audio_label = QLabel("Audio")
        layout.addWidget(audio_label)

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

    def _character_page(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(9)

        layout.addLayout(
            self._section_header(
                "Personaje",
                "Carga las imágenes base. También puedes arrastrarlas sobre cada slot.",
            )
        )
        layout.addWidget(self._separator())

        slot_specs = (
            ("idle", "Idle", False),
            ("talking", "Talking", False),
            ("blink", "Blink", True),
            ("talking_blink", "Talking + Blink", True),
        )

        for state, label, optional in slot_specs:
            slot = ImageSlot(label, optional=optional)
            slot.pathSelected.connect(
                lambda path, current_state=state: self._set_character_image(
                    current_state, path
                )
            )
            self.image_slots[state] = slot
            layout.addWidget(slot)

        layout.addWidget(self._separator())

        test_title = QLabel("Probar estado")
        layout.addWidget(test_title)

        test_row = QHBoxLayout()
        self.test_state_group = QButtonGroup(self)
        self.test_state_group.setExclusive(True)

        self.test_idle_button = QPushButton("Idle")
        self.test_idle_button.setCheckable(True)
        self.test_idle_button.setProperty("stateButton", True)
        self.test_idle_button.setChecked(True)

        self.test_talking_button = QPushButton("Talking")
        self.test_talking_button.setCheckable(True)
        self.test_talking_button.setProperty("stateButton", True)

        self.test_state_group.addButton(self.test_idle_button, 0)
        self.test_state_group.addButton(self.test_talking_button, 1)
        self.test_state_group.idClicked.connect(self._test_character_state)

        test_row.addWidget(self.test_idle_button)
        test_row.addWidget(self.test_talking_button)
        layout.addLayout(test_row)

        layout.addWidget(self._separator())

        project_row = QHBoxLayout()
        self.load_project_button = QPushButton("Cargar proyecto")
        self.save_project_button = QPushButton("Guardar")
        self.load_project_button.clicked.connect(self._load_character_project)
        self.save_project_button.clicked.connect(self._save_character_project)

        project_row.addWidget(self.load_project_button)
        project_row.addWidget(self.save_project_button)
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

    def _set_character_image(self, state: str, path: str) -> None:
        try:
            self.character.set_image(state, path)
        except CharacterProjectError as exc:
            QMessageBox.warning(self, "Imagen no válida", str(exc))
            return

        self.image_slots[state].set_path(self.character.images[state])

        if (
            state == self.current_character_state
            or not self.character.has_image(self.current_character_state)
        ):
            self._show_character_state(state)

        self._update_character_controls()

    def _test_character_state(self, button_id: int) -> None:
        state = "idle" if button_id == 0 else "talking"
        self._show_character_state(state)

    def _show_character_state(self, state: str) -> None:
        path = self.character.images.get(state, "")
        if not path or not Path(path).is_file():
            return

        if not self.character_preview.set_image(path):
            QMessageBox.warning(
                self,
                "No se pudo mostrar la imagen",
                f"Qt no pudo cargar:\n{path}",
            )
            return

        self.current_character_state = state
        self.preview_state_label.setText(self.STATE_LABELS.get(state, state))

        self.test_idle_button.setChecked(state == "idle")
        self.test_talking_button.setChecked(state == "talking")

    def _save_character_project(self) -> None:
        if not self.character.has_any_image():
            return

        suggested = self.current_project_path or str(
            Path.cwd() / "lanfytuber_character.json"
        )
        path, _ = QFileDialog.getSaveFileName(
            self,
            "Guardar proyecto de personaje",
            suggested,
            "Proyecto Lanfytuber (*.json)",
        )
        if not path:
            return

        try:
            saved = self.character.save(path)
        except (CharacterProjectError, OSError) as exc:
            QMessageBox.critical(
                self,
                "No se pudo guardar",
                str(exc),
            )
            return

        self.current_project_path = str(saved)
        self.status_label.setText(f"●  Guardado · {saved.name}")

    def _load_character_project(self) -> None:
        start_dir = (
            str(Path(self.current_project_path).parent)
            if self.current_project_path
            else str(Path.cwd())
        )
        path, _ = QFileDialog.getOpenFileName(
            self,
            "Cargar proyecto de personaje",
            start_dir,
            "Proyecto Lanfytuber (*.json)",
        )
        if not path:
            return

        try:
            project = CharacterProject.load(path)
        except CharacterProjectError as exc:
            QMessageBox.critical(
                self,
                "Proyecto no válido",
                str(exc),
            )
            return

        self.character = project
        self.current_project_path = str(Path(path).resolve())

        for state, slot in self.image_slots.items():
            slot.set_path(self.character.images.get(state, ""))

        preferred_state = next(
            (
                state
                for state in ("idle", "talking", "blink", "talking_blink")
                if self.character.has_image(state)
            ),
            "",
        )

        if preferred_state:
            self._show_character_state(preferred_state)
        else:
            self.character_preview.clear()
            self.preview_state_label.setText("Sin imagen")

        self._update_character_controls()

        missing = self.character.missing_files()
        if missing:
            QMessageBox.warning(
                self,
                "Faltan imágenes",
                "El proyecto cargó, pero no se encontraron estas imágenes:\n\n"
                + "\n".join(missing),
            )

    def _update_character_controls(self) -> None:
        self.save_project_button.setEnabled(self.character.has_any_image())
        self.test_idle_button.setEnabled(self.character.has_image("idle"))
        self.test_talking_button.setEnabled(self.character.has_image("talking"))

        if self.character.is_ready():
            self.status_label.setText("●  Personaje listo")
        elif self.character.has_any_image():
            self.status_label.setText("●  Falta Idle o Talking")
        else:
            self.status_label.setText("●  Configurando personaje")
