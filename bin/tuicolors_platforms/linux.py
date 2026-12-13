"""Linux terminal integration stub."""


name = "Linux"


def _not_implemented():
    raise RuntimeError(
        "Linux terminal discovery is not implemented yet. "
        "This build cannot safely identify the terminal TTY, title, and working directory."
    )


def get_terminal_records():
    _not_implemented()


def nearest_tty(expected_directory=None):
    _not_implemented()


def write_color(terminal, color):
    _not_implemented()
