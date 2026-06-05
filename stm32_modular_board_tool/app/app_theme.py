from __future__ import annotations


APP_STYLESHEET = """
QMainWindow {
    background: #f6f7f8;
}
QWidget {
    font-family: Segoe UI, Arial, sans-serif;
    font-size: 10pt;
    color: #202428;
}
QGroupBox {
    border: 1px solid #c9ced6;
    border-radius: 6px;
    margin-top: 10px;
    padding: 10px;
    background: #ffffff;
}
QGroupBox::title {
    subcontrol-origin: margin;
    left: 8px;
    padding: 0 4px;
}
QLineEdit, QSpinBox, QTextEdit, QPlainTextEdit, QTableWidget, QComboBox {
    background: #ffffff;
    border: 1px solid #b9c0c9;
    border-radius: 4px;
    padding: 4px;
}
QPushButton {
    background: #fefefe;
    border: 1px solid #aeb6c2;
    border-radius: 4px;
    padding: 6px 10px;
}
QPushButton:hover {
    background: #eef4fb;
}
QPushButton:pressed {
    background: #dde9f5;
}
QPushButton:disabled {
    color: #8a9098;
    background: #eceff3;
}
QPushButton#primaryButton {
    background: #1769aa;
    border-color: #1769aa;
    color: white;
}
QPushButton#dangerButton {
    background: #a13b30;
    border-color: #a13b30;
    color: white;
}
QLabel#statLabel {
    font-weight: 600;
}
"""
