"""Manage named shader extension files."""

from pathlib import Path

from tuicolors_config import shader_name
from tuicolors_files import file_lock, write_text
from tuicolors_themes import theme_directory


# @implements s-r6v8hj
# @implements s-f3w5pn
# @implements s-q9d5vf
# @implements s-a7z4mt
# @tested-by #ut-rc6v2j
# #im-9f0531ca
def shader_command(args):
    directory = theme_directory().with_name("shaders")
    if args.action == "list":
        for path in sorted(directory.glob("*.glsl")):
            if path.is_file():
                print(path.stem)
        return
    if args.action == "uninstall":
        target = directory / f"{shader_name(args.name)}.glsl"
        with file_lock(target):
            target.unlink()
        return

    source = Path(args.file).expanduser()
    if source.suffix != ".glsl" or not source.is_file():
        raise ValueError(f"{source}: provide a .glsl shader file")
    target = directory / f"{shader_name(source.stem)}.glsl"
    content = source.read_text(encoding="utf-8")
    if not content.strip():
        raise ValueError(f"{source}: shader file is empty")
    with file_lock(target):
        if (target.exists() or target.is_symlink()) and not args.replace:
            raise ValueError(f"shader {target.stem!r} already exists; use --replace")
        write_text(target, content)
