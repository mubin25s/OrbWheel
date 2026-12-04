"""OrbWheel entry point: launches the round floating radial menu for a file."""

import sys
from pathlib import Path

from PySide6.QtWidgets import QApplication, QFileDialog

from ui import RadialMenuWindow


def main() -> int:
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
