APP_STYLESHEET = """
QWidget {
    background: #17191c;
    color: #e8e8e8;
    font-family: "Segoe UI", "Noto Sans", sans-serif;
    font-size: 13px;
}

QMainWindow {
    background: #17191c;
}

QFrame#sidebar,
QFrame#controlsPanel,
QFrame#previewPanel,
QFrame#footer {
    background: #202328;
    border: 1px solid #2e3238;
}

QFrame#previewCanvas {
    background: #111316;
    border: 1px solid #30343a;
}

QLabel#brand {
    font-size: 17px;
    font-weight: 700;
    padding: 2px 0 10px 0;
}

QLabel#sectionTitle {
    font-size: 18px;
    font-weight: 650;
}

QLabel#sectionSubtitle,
QLabel#muted {
    color: #9ca3ad;
}

QLabel#previewPlaceholder {
    color: #7f8791;
    font-size: 14px;
}

QPushButton {
    min-height: 28px;
    padding: 3px 10px;
    background: #2a2e34;
    border: 1px solid #3a3f47;
    border-radius: 4px;
}

QPushButton:hover {
    background: #30353c;
}

QPushButton:pressed {
    background: #25292f;
}

QPushButton:disabled {
    color: #6f757d;
    background: #23262b;
    border-color: #30343a;
}

QPushButton[navButton="true"] {
    text-align: left;
    border: 0;
    background: transparent;
    min-height: 34px;
    padding: 4px 10px;
}

QPushButton[navButton="true"]:hover {
    background: #292d33;
}

QPushButton[navButton="true"]:checked {
    background: #30353c;
    font-weight: 600;
}

QToolButton[outlinerTool="true"] {
    min-width: 0;
    min-height: 22px;
    padding: 1px 5px;
    margin: 0;
    background: transparent;
    border: 0;
    border-radius: 3px;
    color: #b9c0c8;
}

QToolButton[outlinerTool="true"]:hover {
    background: #2a2e34;
    color: #ffffff;
}

QToolButton[outlinerTool="true"]:pressed {
    background: #343941;
}

QToolButton[outlinerTool="true"]:disabled {
    background: transparent;
    color: #596069;
}

QLineEdit,
QComboBox,
QSpinBox {
    min-height: 24px;
    background: #181a1e;
    border: 1px solid #353a42;
    border-radius: 4px;
    padding: 2px 7px;
}

QLineEdit:focus,
QComboBox:focus,
QSpinBox:focus {
    border-color: #59616c;
}

QComboBox::drop-down {
    border: 0;
    width: 24px;
}

QTreeWidget {
    background: #15171a;
    border: 1px solid #30343a;
    border-radius: 4px;
    outline: 0;
}

QTreeWidget::item {
    min-height: 24px;
    padding: 1px 3px;
}

QHeaderView::section {
    background: #202328;
    color: #9ca3ad;
    border: 0;
    border-bottom: 1px solid #343941;
    padding: 3px 5px;
}

QSlider::groove:horizontal {
    height: 4px;
    background: #343941;
    border-radius: 2px;
}

QSlider::handle:horizontal {
    width: 12px;
    margin: -4px 0;
    background: #d6d9dd;
    border-radius: 6px;
}

QProgressBar {
    min-height: 9px;
    max-height: 9px;
    background: #15171a;
    border: 1px solid #30343a;
    border-radius: 4px;
    text-align: center;
}

QProgressBar::chunk {
    background: #9ba2aa;
    border-radius: 3px;
}

QCheckBox {
    spacing: 7px;
}

QCheckBox::indicator {
    width: 15px;
    height: 15px;
}

QFrame#separator {
    background: #30343a;
    min-height: 1px;
    max-height: 1px;
}
QToolButton[movementTab="true"] {
    min-height: 24px;
    padding: 2px 8px;
    border: 0;
    border-radius: 3px;
    background: transparent;
    color: #9ca3ad;
}

QToolButton[movementTab="true"]:hover {
    background: #292d33;
    color: #ffffff;
}

QToolButton[movementTab="true"]:checked {
    background: #343941;
    color: #ffffff;
    font-weight: 600;
}

QToolButton[modeControl="idle"] {
    min-width: 18px;
    min-height: 18px;
    padding: 0 2px;
    border: 0;
    background: transparent;
    color: #9a3b43;
}

QToolButton[modeControl="idle"]:hover {
    color: #d85a64;
}

QToolButton[modeControl="idle"][active="true"] {
    color: #ff6b75;
    background: #5a2027;
    border-radius: 3px;
}

QToolButton[modeControl="talk"] {
    min-width: 18px;
    min-height: 18px;
    padding: 0 2px;
    border: 0;
    background: transparent;
    color: #3f8f5d;
}

QToolButton[modeControl="talk"]:hover {
    color: #68c987;
}

QToolButton[modeControl="talk"][active="true"] {
    color: #7ee69b;
    background: #1f5a36;
    border-radius: 3px;
}

QToolButton[modeMenu="true"] {
    min-width: 14px;
    min-height: 18px;
    padding: 0 2px;
    border: 0;
    background: transparent;
    color: #9ca3ad;
}
"""
