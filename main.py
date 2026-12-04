"""OrbWheel entry point: launches the round floating radial menu for a file."""

import sys
from pathlib import Path

from PySide6.QtWidgets import QApplication, QFileDialog, QMessageBox

from context_menu import install_context_menu, uninstall_context_menu
from ui import RadialMenuWindow


def main() -> int:
    if len(sys.argv) >= 2 and sys.argv[1] == "--install":
        install_context_menu()
        return 0
    if len(sys.argv) >= 2 and sys.argv[1] == "--uninstall":
        uninstall_context_menu()
        return 0

    app = QApplication(sys.argv)
    app.setApplicationName("OrbWheel")
    app.setQuitOnLastWindowClosed(True)

    if len(sys.argv) >= 2 and sys.argv[1].strip():
        target = Path(sys.argv[1].strip().strip('"'))
    else:
        selected, _ = QFileDialog.getOpenFileName(
            None,
            "OrbWheel — Select a file to convert",
            str(Path.home()),
            "All Supported (*.*)",
        )
        if not selected:
            return 0
        target = Path(selected)

    if not target.exists() or not target.is_file():
        return 1

    window = RadialMenuWindow(target)
    window.show()
    window.activateWindow()
    window.raise_()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
