from shortcutkeyboard.actions.launch import app_identity
from shortcutkeyboard.config.models import LaunchAction
from shortcutkeyboard.core.apps import InstalledApp, list_installed_apps, parse_apps, shorten_path

RAW = [
    {"name": "Visual Studio Code", "id": "Microsoft.VisualStudioCode",
     "target": "C:\\Users\\x\\AppData\\Local\\Programs\\Microsoft VS Code\\Code.exe", "args": None},
    {"name": "Claude", "id": "Claude_pzs8sxrjxfjjc!Claude", "target": None, "args": None},
    {"name": "Euro Truck Simulator 2", "id": "Steam.227300", "target": "steam://rungameid/227300"},
    {"name": "Panel de control", "id": "Microsoft.Windows.ControlPanel",
     "target": "::{5399E694-6CE5-4D6C-8FCE-1D8870FDCBA0}"},
    {"name": "Git Bash", "id": "x\\git-bash.exe", "target": "C:\\Git\\git-bash.exe", "args": "--cd-to-home"},
    # ruido
    {"name": "Uninstall Node.js", "id": "a", "target": "C:\\Windows\\SysWOW64\\msiexec.exe"},
    {"name": "Desinstalar Stream Deck", "id": "b", "target": "C:\\x\\setup.exe"},
    {"name": "Uninstall USBip", "id": "c", "target": "C:\\Program Files\\USBip\\unins000.exe"},
    {"name": "Node.js website", "id": "d", "target": "https://nodejs.org/"},
    {"name": "Python Manuals", "id": "e", "target": "C:\\Python\\Doc\\index.html"},
    # duplicado
    {"name": "Git Bash", "id": "y\\git-bash.exe", "target": "C:\\Git\\git-bash.exe", "args": ""},
    {"name": "", "id": "sin-nombre", "target": "C:\\a.exe"},
]


def test_parse_filters_dedupes_and_sorts():
    names = [a.name for a in parse_apps(RAW)]
    assert names == ["Claude", "Euro Truck Simulator 2", "Git Bash", "Panel de control", "Visual Studio Code"]


def test_kinds():
    apps = {a.name: a for a in parse_apps(RAW)}
    assert apps["Visual Studio Code"].kind == "desktop"
    assert apps["Claude"].kind == "store"
    assert apps["Euro Truck Simulator 2"].kind == "other"


def test_to_action(monkeypatch):
    monkeypatch.setenv("LOCALAPPDATA", "C:\\Users\\x\\AppData\\Local")
    apps = {a.name: a for a in parse_apps(RAW)}
    assert apps["Visual Studio Code"].to_action() == LaunchAction(
        "%LOCALAPPDATA%\\Programs\\Microsoft VS Code\\Code.exe"
    )
    assert apps["Git Bash"].to_action() == LaunchAction("C:\\Git\\git-bash.exe", args="--cd-to-home")
    assert apps["Claude"].to_action().target == "shell:AppsFolder\\Claude_pzs8sxrjxfjjc!Claude"
    assert apps["Euro Truck Simulator 2"].to_action().target == "steam://rungameid/227300"
    assert apps["Panel de control"].to_action().target == "shell:AppsFolder\\Microsoft.Windows.ControlPanel"


def test_shorten_path(monkeypatch):
    monkeypatch.setenv("LOCALAPPDATA", "C:\\Users\\x\\AppData\\Local")
    monkeypatch.setenv("APPDATA", "C:\\Users\\x\\AppData\\Roaming")
    monkeypatch.setenv("USERPROFILE", "C:\\Users\\x")
    assert shorten_path("c:\\users\\x\\appdata\\local\\a.exe") == "%LOCALAPPDATA%\\a.exe"
    assert shorten_path("C:\\Users\\x\\tools\\b.exe") == "%USERPROFILE%\\tools\\b.exe"
    assert shorten_path("C:\\Users\\xyz\\b.exe") == "C:\\Users\\xyz\\b.exe"  # no es la misma carpeta
    assert shorten_path("C:\\Program Files\\c.exe") == "C:\\Program Files\\c.exe"


def test_app_identity_only_store_apps_use_family():
    assert app_identity(LaunchAction("shell:AppsFolder\\Microsoft.Windows.ControlPanel")) == (None, None)


def test_list_installed_apps_real():
    apps = list_installed_apps()
    assert len(apps) > 10
    assert all(isinstance(a, InstalledApp) and a.name for a in apps)
    assert not any("uninstall" in a.name.lower() for a in apps)
