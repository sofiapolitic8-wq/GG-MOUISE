DARK_QSS = """
* { font-family: 'Segoe UI', sans-serif; font-size: 13px; color: #d8dce3; }
QMainWindow, QWidget#root { background: #14161a; }
QListWidget#nav { background: #101216; border: none; outline: none; padding-top: 6px; }
QListWidget#nav::item { padding: 9px 14px; border-left: 3px solid transparent; }
QListWidget#nav::item:selected { background: #1c2027; border-left: 3px solid #3d8bfd; color: #fff; }
QListWidget#nav::item:disabled { color: #5a606b; }
QGroupBox { border: 1px solid #2a2f38; border-radius: 6px; margin-top: 10px; padding: 10px; }
QGroupBox::title { subcontrol-origin: margin; left: 10px; padding: 0 4px; color: #8fa3bf; }
QPushButton { background: #232830; border: 1px solid #343a45; border-radius: 4px; padding: 6px 14px; }
QPushButton:hover { background: #2c323c; }
QPushButton:disabled { color: #5a606b; background: #1a1d23; }
QPushButton#primary { background: #2563c9; border-color: #3d8bfd; color: #fff; }
QPushButton#primary:disabled { background: #1d2a40; color: #6d7788; }
QTableWidget, QPlainTextEdit, QLineEdit, QComboBox, QSpinBox {
    background: #1a1d23; border: 1px solid #2a2f38; border-radius: 4px; selection-background-color: #2563c9; }
QPlainTextEdit { font-family: Consolas, monospace; font-size: 12px; }
QHeaderView::section { background: #1c2027; border: none; padding: 5px; color: #8fa3bf; }
QStatusBar { background: #101216; }
QStatusBar::item { border: none; }
QLabel#credit { color: #6d7788; font-size: 11px; letter-spacing: 1px; padding-right: 8px; }
QLabel#h1 { font-size: 18px; font-weight: 600; color: #fff; }
QLabel#muted { color: #8b93a1; }
QLabel#ok { color: #4cc38a; } QLabel#bad { color: #f0646c; } QLabel#warn { color: #e8b04a; }
"""
