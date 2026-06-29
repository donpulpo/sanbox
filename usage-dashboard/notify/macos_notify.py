"""Native macOS notification via osascript -- no extra dependency required."""
import subprocess


def _applescript_quote(text: str) -> str:
    # AppleScript string literals use double quotes; escape backslashes and
    # embedded quotes so injected content can't break out of the literal.
    return '"' + text.replace("\\", "\\\\").replace('"', '\\"') + '"'


def notify(title: str, message: str, subtitle: str = "") -> None:
    parts = [
        f"display notification {_applescript_quote(message)}",
        f"with title {_applescript_quote(title)}",
    ]
    if subtitle:
        parts.append(f"subtitle {_applescript_quote(subtitle)}")
    script = " ".join(parts)
    try:
        subprocess.run(["osascript", "-e", script], check=False)
    except FileNotFoundError:
        pass  # not on macOS / osascript unavailable -- nothing to do
