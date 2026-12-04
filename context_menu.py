"""Windows Explorer right-click context menu registration for OrbWheel."""

import argparse
import sys
import winreg
from pathlib import Path

from PIL import Image, ImageDraw

APP_NAME = "OrbWheel"
REG_SHELL_KEY = rf"Software\Classes\*\shell\{APP_NAME}"
REG_CMD_KEY = rf"{REG_SHELL_KEY}\command"


def ensure_icon(icon_path: Path) -> Path:
    """Generate a clean circular OrbWheel .ico file if it does not exist."""
    if icon_path.exists():
        return icon_path

    size = 256
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    # Outer glowing ring
    draw.ellipse((12, 12, size - 12, size - 12), fill=(15, 23, 42, 255), outline=(56, 189, 248, 255), width=18)
    # Inner accent ring
    draw.ellipse((58, 58, size - 58, size - 58), fill=(30, 41, 59, 255), outline=(139, 92, 246, 255), width=10)
    # Center orb dot
    draw.ellipse((100, 100, size - 100, size - 100), fill=(16, 185, 129, 255))

    icon_path.parent.mkdir(parents=True, exist_ok=True)
    img.save(icon_path, format="ICO", sizes=[(256, 256), (64, 64), (32, 32), (16, 16)])
    return icon_path


def get_pythonw_path() -> Path:
    """Return pythonw.exe next to the current Python interpreter (no console flash)."""
    exe = Path(sys.executable)
    pythonw = exe.with_name("pythonw.exe")
    return pythonw if pythonw.exists() else exe


def install_context_menu() -> None:
    """Register OrbWheel in HKCU Explorer right-click menu for all files."""
    if getattr(sys, "frozen", False):
        exe_path = Path(sys.executable).resolve()
        icon_path = ensure_icon(exe_path.parent / "assets" / "orbwheel.ico")
        command = f'"{exe_path}" "%1"'
    else:
        project_dir = Path(__file__).resolve().parent
        main_py = project_dir / "main.py"
        icon_path = ensure_icon(project_dir / "assets" / "orbwheel.ico")
        pythonw = get_pythonw_path()
        command = f'"{pythonw}" "{main_py}" "%1"'

    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, REG_SHELL_KEY) as key:
        winreg.SetValueEx(key, "", 0, winreg.REG_SZ, APP_NAME)
        winreg.SetValueEx(key, "Icon", 0, winreg.REG_SZ, str(icon_path))

    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, REG_CMD_KEY) as cmd_key:
        winreg.SetValueEx(cmd_key, "", 0, winreg.REG_SZ, command)

    print(f"Installed '{APP_NAME}' to Windows Explorer right-click menu.")
    print(f"Command: {command}")


def _delete_key_tree(root: int, subkey: str) -> None:
    try:
        with winreg.OpenKey(root, subkey, 0, winreg.KEY_ALL_ACCESS) as key:
            while True:
                try:
                    child = winreg.EnumKey(key, 0)
                    _delete_key_tree(root, f"{subkey}\\{child}")
                except OSError:
                    break
        winreg.DeleteKey(root, subkey)
    except FileNotFoundError:
        pass


def uninstall_context_menu() -> None:
    """Remove OrbConvert from HKCU Explorer right-click menu."""
    _delete_key_tree(winreg.HKEY_CURRENT_USER, REG_SHELL_KEY)
    print(f"Removed '{APP_NAME}' from Windows Explorer right-click menu.")


def main() -> None:
    parser = argparse.ArgumentParser(description="Manage OrbWheel Windows context menu.")
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--install", action="store_true", help="Register right-click menu entry")
    group.add_argument("--uninstall", action="store_true", help="Remove right-click menu entry")
    args = parser.parse_args()

    if args.install:
        install_context_menu()
    elif args.uninstall:
        uninstall_context_menu()


if __name__ == "__main__":
    main()
