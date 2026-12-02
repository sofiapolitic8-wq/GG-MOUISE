"""Gaming Control Center - entry point."""
import sys
from PySide6.QtWidgets import QApplication
from gamingcc import APP_NAME
from gamingcc.ui.main_window import MainWindow
from gamingcc.ui.theme import DARK_QSS


def main() -> int:
    app = QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    app.setStyleSheet(DARK_QSS)
    win = MainWindow()
    win.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
