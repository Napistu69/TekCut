"""One entry point for both faces of TekStudio.

    tekstudio                          open the window
    tekstudio video.mp4                open the window with that video (or a .tekstudio project)
    tekstudio --diagnose [out.json]    no-window health report (JSON), exit 0 when healthy
    tekstudio --smoke-screenshot out.png [--theme jungle] [--size 1440x900]
                                       render the main window with a demo clip to a PNG and quit
    tekstudio probe|keyframes|cut|export|diagnose ...   the command-line tool (see cli.py)
"""
from __future__ import annotations

import sys

CLI_COMMANDS = {"probe", "keyframes", "cut", "export", "diagnose", "presets", "-h", "--help", "--version"}


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv[:1] == ["--diagnose"]:
        from .core.diagnose import run
        return run(argv[1] if len(argv) > 1 else None)
    if argv[:1] and argv[0] in CLI_COMMANDS:
        from .core.cli import main as cli_main
        return cli_main(argv)
    from .gui.app import main as gui_main
    return gui_main(argv)


if __name__ == "__main__":
    sys.exit(main())
