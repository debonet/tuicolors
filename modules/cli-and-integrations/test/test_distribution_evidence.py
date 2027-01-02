import hashlib
import json
import os
from pathlib import Path
import pty
import select
import shlex
import subprocess
import sys
import tempfile
import time
import unittest

import yaml


ROOT = Path(__file__).resolve().parents[3]
VISUAL_PACK = Path("theme-packs/visual-styles")
THEME_PACKS = (Path("modules/default-theme-pack"),
               Path("theme-packs/coolors-trending"), VISUAL_PACK)
APP_PACKAGES = Path("modules/cli-and-integrations/src/tuicolors_apps")
SHELLS = ("bash", "fish", "tcsh", "zsh")
APP_FILES = {
    APP_PACKAGES / app / filename
    for app in (*SHELLS, "claude", "codex")
    for filename in ("__init__.py", "install.py")
} | {APP_PACKAGES / shell / f"setup.{shell}" for shell in SHELLS}
CODEX_THEME = APP_PACKAGES / "codex/theme"
RETIRED_STYLES = {"wallpaper_blocked", "wallpaper_error", "style_alert"}


def theme_files(directory):
    return sorted(path for path in directory.iterdir()
                  if path.is_file() and not path.suffix and path.name[0].islower())


class DistributionEvidenceTests(unittest.TestCase):
    def setUp(self):
        workspace = tempfile.TemporaryDirectory(dir=ROOT / "tmp")
        self.addCleanup(workspace.cleanup)
        self.workspace = Path(workspace.name)
        self.home = self.workspace / "home"
        self.home.mkdir()
        self.bin = self.workspace / "commands"
        self.bin.mkdir()
        self.env = {
            **os.environ,
            "HOME": str(self.home),
            "XDG_CONFIG_HOME": str(self.home / "config"),
            "XDG_STATE_HOME": str(self.home / "state"),
            "PATH": f"{self.bin}:{os.environ['PATH']}",
        }

    def command(self, name, source):
        target = self.bin / name
        target.write_text("#!/bin/sh\n" + source)
        target.chmod(0o755)
        return target

    def run_command(self, *args, env=None):
        result = subprocess.run(
            args, cwd=ROOT, env=self.env if env is None else env,
            stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            text=True, timeout=15, check=True,
        )
        return result.stdout

    # @proves s-gv7k4a
    # {#ut-jmz6v2}
    def test_npm_declares_both_manual_pages_and_packs_them(self):
        manifest = json.loads((ROOT / "package.json").read_text())
        expected = ["man/man1/tuicolors.1", "man/man5/tuicolors.5"]
        self.assertEqual(manifest["man"], expected)
        for target in expected:
            self.assertIn(target, manifest["files"])
            self.assertIn(".Dt TUICOLORS " + target[-1], (ROOT / target).read_text())

    def npm_package_files(self):
        packed, = json.loads(self.run_command(
            "npm", "pack", "--dry-run", "--json", "--ignore-scripts",
            env={**self.env,
                 "npm_config_cache": str(self.workspace / "npm-cache")},
        ))
        return {Path(file["path"]) for file in packed["files"]}

    # @proves s-x9m3p2
    # @proves s-t5w7nk
    # @proves s-w4j2xp
    # @proves s-p4q8mv
    # @proves s-t3n7yx
    # {#ut-m7r4x9}
    def test_npm_packages_the_supported_visual_styles(self):
        manifest = json.loads((ROOT / "package.json").read_text())
        self.assertIn(str(VISUAL_PACK / "[a-z]*"), manifest["files"])
        files = self.npm_package_files()
        for pack in (VISUAL_PACK, Path("theme-packs/coolors-trending"), Path("modules/default-theme-pack")):
            for theme in theme_files(ROOT / pack):
                self.assertIn(pack / theme.name, files)
        self.assertFalse(any(path.suffix == ".yml" for path in files))
        self.assertTrue(CODEX_THEME in files, CODEX_THEME)
        self.assertEqual(APP_FILES - files, set())

    # @proves s-5c0074
    # {#ut-d8v4hw}
    def test_bundled_themes_use_canonical_state_selectors(self):
        packs = (VISUAL_PACK, Path("theme-packs/coolors-trending"), Path("modules/default-theme-pack"))
        for path in [ROOT / CODEX_THEME, *(theme for pack in packs for theme in theme_files(ROOT / pack))]:
            with self.subTest(path=path.name):
                self.assertNotIn("status(", path.read_text(encoding="utf-8"))
        self.assertIn("state(working*)", self.visual_theme("title_app_status"))

    def verify_app_packages(self, installation):
        for path in sorted(APP_FILES | {CODEX_THEME}):
            with self.subTest(path=path):
                self.assertEqual((installation / path).read_bytes(),
                                 (ROOT / path).read_bytes())

    def visual_theme(self, name):
        return yaml.safe_load((ROOT / VISUAL_PACK / name).read_text())

    # @proves s-f5v8c2
    # {#ut-c3r9w5}
    def test_visual_styles_supply_independent_cursor_shapes(self):
        for shape in ("block", "bar", "underline", "box"):
            with self.subTest(shape=shape):
                preset = self.visual_theme(f"cursor_{shape}")
                self.assertEqual(preset["state(*)"]["cursor"]["shape"], shape)

    # @proves s-n4q8m2
    # {#ut-t5m2g7}
    def test_visual_styles_supply_app_and_directory_title_formats(self):
        app = self.visual_theme("title_app_status")
        directory = self.visual_theme("title_directory")
        self.assertIn("$app", app["state(working*)"]["title"])
        self.assertRegex(directory["state(*)"]["title"], r"\$(dir|\{dir\})")

    # @proves s-u8m4y9
    # @proves s-b2n9z7
    # {#ut-v8h3s6}
    def test_bundled_packs_exclude_wallpaper_and_shader_themes_and_assets(self):
        packs = (ROOT / "modules/default-theme-pack", *(ROOT / "theme-packs").iterdir())
        themes = {path.stem: yaml.safe_load(path.read_text())
                  for pack in packs for path in theme_files(pack)}
        self.assertTrue(themes)
        self.assertTrue(RETIRED_STYLES.isdisjoint(themes))
        for theme in themes.values():
            nodes = [theme]
            while nodes:
                node = nodes.pop()
                if isinstance(node, list):
                    nodes.extend(node)
                if isinstance(node, dict):
                    self.assertTrue({"wallpaper", "shader"}.isdisjoint(node))
                    if "include" in node:
                        reference = node["include"]
                        name = reference.removeprefix("theme(").removesuffix(")")
                        self.assertIn(name, themes.keys())
                    nodes.extend(node.values())
        for pack in packs:
            self.assertFalse(any(pack.rglob("*.glsl")))
            self.assertFalse(any(pack.rglob("*.png")))
        for path in self.npm_package_files():
            self.assertNotIn(path.stem, RETIRED_STYLES)
            self.assertFalse({"wallpapers", "shaders"}.intersection(path.parts))
            self.assertNotIn(path.suffix, {".glsl", ".png"})

    # @proves s-c6p9r2
    # {#ut-k6q8x4}
    def test_visual_styles_compose_palette_title_and_cursor_themes(self):
        includes = {row["include"] for row in self.visual_theme("style_focus")
                    if "include" in row}
        self.assertLessEqual({"theme(nord)", "theme(title_app_status)",
                              "theme(cursor_bar)"}, includes)

    # @proves s-x5q3b8
    # @proves s-r6t4m2
    # @proves s-j7d2n5
    # @proves s-y3j8xq
    # @proves s-f7k4pq
    # @proves s-v6x8tn
    # @proves s-j2w5me
    # {#ut-r7w3qc}
    def test_npm_targets_dispatch_to_global_concord_and_unittest(self):
        manifest = json.loads((ROOT / "package.json").read_text())
        self.assertNotIn("@debonet/concord", manifest.get("dependencies", {}))
        self.assertNotIn("@debonet/concord", manifest.get("devDependencies", {}))
        log = self.workspace / "commands.log"
        self.env["TEST_COMMAND_LOG"] = str(log)
        self.command("concord", 'printf "global %s %s\\n" "$PWD" "$*" >> "$TEST_COMMAND_LOG"\n')
        self.command("python3", 'printf "python %s\\n" "$*" >> "$TEST_COMMAND_LOG"\n')
        npm = "npm"
        self.run_command(npm, "run", "validate", "--", "--dirty")
        self.run_command(npm, "run", "spec-coverage")
        self.run_command(npm, "test")
        self.run_command(npm, "run", "test:full")
        self.run_command(npm, "run", "test:unittest")
        self.assertEqual(log.read_text().splitlines(), [
            f"global {ROOT} validate --dirty",
            f"global {ROOT}/modules/default-theme-pack spec-coverage",
            f"global {ROOT} spec-coverage",
            f"global {ROOT} test",
            f"global {ROOT} test --full",
            "python -B -m unittest discover -s test",
        ])

    # @proves s-j8z4fv
    # @proves s-w7r3kx
    # {#ut-w5q9mv}
    def test_pre_commit_validates_staged_theme_pack_with_the_full_gate(self):
        self.command(
            "git", 'printf "git %s\\n" "$*"; exit "$TEST_GIT_STATUS"\n',
        )
        self.command(
            "concord",
            'printf "concord %s\\n" "$*"; exit "$TEST_CONCORD_STATUS"\n',
        )
        for staged, validation in ((0, "validate"), (1, "validate --full")):
            for validator_status in (0, 3):
                with self.subTest(staged=staged, validator=validator_status):
                    result = subprocess.run(
                        [ROOT / ".githooks/pre-commit"], cwd=ROOT, env={
                            **self.env,
                            "TEST_GIT_STATUS": str(staged),
                            "TEST_CONCORD_STATUS": str(validator_status),
                        },
                        capture_output=True, text=True, timeout=5,
                    )
                    self.assertEqual(result.stdout.splitlines(), [
                        "git diff --cached --quiet -- modules/default-theme-pack/",
                        f"concord {validation}",
                    ])
                    self.assertEqual(result.returncode, validator_status)

    # @proves s-c8h2df
    # @proves s-f6k3zp
    # {#ut-fj3k8t}
    def test_concord_declares_python_programs_and_pytest_suites(self):
        config = json.loads((ROOT / "concord.json").read_text())
        self.assertIn("python", config["languages"])
        self.assertIn(".", config["read_directories"])
        covered = config["coverage"]
        for source, filename in (
            ("bin", "tuicolors_bootstrap.py"),
            ("modules/session-state/src", "tuicolors_state.py"),
            ("modules/terminal-monitor/src", "tuicolors_monitor.py"),
            ("modules/configuration-and-color-rules/src", "tuicolors_config.py"),
            ("modules/ghostty-support/src", "tuicolors_platforms/macos_ghostty.py"),
            ("modules/cli-and-integrations/src", "tuicolors_cli.py"),
        ):
            self.assertIn(source, covered["source_directories"])
            self.assertTrue((ROOT / source / filename).is_file())
        suites = {
            suite["name"]: suite["directories"] for suite in config["suites"]
            if any(list((ROOT / directory).glob("test_*.py"))
                   for directory in suite["directories"])
        }
        for run in covered["runs"]:
            if run["name"] not in suites:
                continue
            self.assertEqual(run["runner"], "pytest")
            self.assertIn(run["directory"], suites.pop(run["name"]))
            self.assertTrue(list((ROOT / run["directory"]).glob("test_*.py")))
        self.assertFalse(suites)

    def use_existing_python_environment(self):
        interpreter = shlex.quote(sys.executable)
        self.command("python3", f"""\
if [ "$1 $2" = '-m venv' ]; then
    mkdir -p "$3/bin"
    cat > "$3/bin/python" <<'PYTHON'
#!/bin/sh
if [ "$1 $2" = '-m pip' ]; then exit 0; fi
exec {interpreter} "$@"
PYTHON
    chmod +x "$3/bin/python"
else
    exec {interpreter} "$@"
fi
""")

    def register_existing_theme(self):
        registry = self.home / "config/tuicolors/themes"
        registry.mkdir(parents=True)
        coolors = ROOT / "theme-packs/coolors-trending"
        current = theme_files(coolors)[0]
        local = registry / current.name
        local.write_text("# local theme override\n")
        return local

    def verify_listed_theme_packs(self, command):
        names = self.run_command(*command, "theme", "list").splitlines()
        self.assertEqual(len(names), len(set(names)))
        for pack in THEME_PACKS:
            expected = {theme.name for theme in theme_files(ROOT / pack)}
            self.assertTrue(expected)
            self.assertLessEqual(expected, set(names))

    def verify_preserved_personal_themes(self, local, previous):
        self.assertEqual(local.read_text(), "# local theme override\n")
        self.assertEqual((local.parent / "default").read_text(), previous)
        self.assertEqual(set(theme_files(local.parent)),
                         {local, local.parent / "default"})

    def verify_visual_theme_pack(self, registry):
        expected = {path.name for path in theme_files(ROOT / VISUAL_PACK)}
        self.assertTrue({"style_focus", "cursor_bar", "title_app_status"} <= expected)
        self.assertTrue(expected <= {path.name for path in theme_files(registry)})
        for name in RETIRED_STYLES:
            self.assertFalse((registry / name).exists())
            self.assertFalse((registry / f"{name}.yml").exists())
        self.assertFalse(any((registry / "wallpapers").rglob("*.png")))

    def write_previous_default(self, registry):
        source = ROOT / "modules/default-theme-pack/default"
        current = yaml.safe_load(source.read_text())
        for variant in ("darker", "lighter"):
            del current["theme"][variant]["palette"]
            del current["theme"][variant]["cursor"]
        previous = registry / source.name
        content = yaml.safe_dump(current, sort_keys=False)
        previous.write_text(content)
        return content

    def verify_default_has_palette(self, registry):
        default = yaml.safe_load((registry / "default").read_text())
        for variant in ("darker", "lighter"):
            self.assertIn("red", default["theme"][variant]["palette"])
            self.assertIn("colors", default["theme"][variant]["cursor"])

    def verify_no_enabled_apps(self):
        for name in (".zshrc", ".bashrc", ".tcshrc", ".codex/hooks.json",
                     ".claude/settings.json", "config/fish/config.fish"):
            self.assertFalse((self.home / name).exists(), name)

    def verify_versioned_home_config(self):
        version = json.loads((ROOT / "package.json").read_text())["version"]
        config = yaml.safe_load((self.home / ".tuicolors").read_text())
        self.assertEqual(config["version"], version)
        self.assertIn({"include": "theme(default)"}, config["rules"])

    # @proves s-k2b6dx
    # @proves s-u4qh8p
    # @proves s-pr7x2g
    # @proves s-u8m4y9
    # @proves s-b2n9z7
    # @proves s-n6d4yf
    # @proves s-m9j4pz
    # @proves s-p4q8mv
    # @proves s-t3n7yx
    # @proves s-w7k3pc
    # {#ut-t3f8rx}
    def test_checkout_packages_manuals_and_shared_themes_without_app_edits(self):
        self.use_existing_python_environment()
        local = self.register_existing_theme()
        previous = self.write_previous_default(local.parent)
        installed_app = self.home / ".local/share/tuicolors/app"
        old_styles = installed_app / VISUAL_PACK
        for status in ("blocked", "error"):
            old_assets = old_styles / "wallpapers" / f"wallpaper_{status}"
            old_assets.mkdir(parents=True)
            (old_assets / f"{status}.png").touch()
        for name in RETIRED_STYLES:
            (old_styles / f"{name}.yml").touch()
        self.run_command("/bin/sh", str(ROOT / "install.sh"))
        self.verify_versioned_home_config()
        for section in ("1", "5"):
            path = f"man{section}/tuicolors.{section}"
            installed = self.home / ".local/share/man" / path
            self.assertEqual(installed.read_bytes(), (ROOT / "man" / path).read_bytes())
        cli = self.home / ".local/bin/tuicolors"
        self.verify_listed_theme_packs((cli,))
        self.verify_preserved_personal_themes(local, previous)
        for pack in THEME_PACKS:
            self.assertEqual({file.name for file in theme_files(ROOT / pack)},
                             {file.name for file in theme_files(installed_app / pack)})
        stock = installed_app / THEME_PACKS[0]
        self.verify_default_has_palette(stock)
        self.verify_visual_theme_pack(installed_app / VISUAL_PACK)
        self.verify_app_packages(installed_app)
        self.verify_no_enabled_apps()
        profile = self.workspace / "other-user"
        profile.mkdir()
        env = {**self.env, "HOME": str(profile),
               "XDG_CONFIG_HOME": str(profile / "config"),
               "XDG_STATE_HOME": str(profile / "state")}
        before = self.run_command(cli, "find", "themes", "shared-pack-fixture", env=env)
        self.assertNotIn("default", yaml.safe_load(before))
        updated = yaml.safe_load((stock / "default").read_text())
        updated["theme"]["description"] = "shared-pack-fixture"
        (stock / "default").write_text(yaml.safe_dump(updated))
        for profile_env in (self.env, env):
            after = self.run_command(cli, "find", "themes", "shared-pack-fixture",
                                     env=profile_env)
            self.assertEqual(yaml.safe_load(after)["default"], "shared-pack-fixture")
            description = self.run_command(cli, "describe", "theme", "default",
                                           env=profile_env)
            self.assertEqual(description.splitlines()[0], "shared-pack-fixture")
        self.assertFalse((profile / "config/tuicolors/themes").exists())

    # @proves s-v3rf9k
    # @proves s-w7k3pc
    # {#ut-vw4rm7}
    def test_npm_launcher_lists_shared_themes_and_keeps_existing_themes(self):
        self.use_existing_python_environment()
        local = self.register_existing_theme()
        previous = self.write_previous_default(local.parent)
        manifest = json.loads((ROOT / "package.json").read_text())
        stale_stamp = local.parent.parent / "npm-setup"
        stale_stamp.write_text(f"{manifest['version']}:6", encoding="utf-8")
        python = self.home / ".local/share/tuicolors/npm/venv/bin/python"
        python.parent.mkdir(parents=True)
        python.write_text(
            f"#!/bin/sh\nexec {shlex.quote(sys.executable)} \"$@\"\n"
        )
        python.chmod(0o755)
        cli = (sys.executable, "bin/tuicolors-npm")
        self.verify_listed_theme_packs(cli)
        self.verify_versioned_home_config()
        self.verify_preserved_personal_themes(local, previous)
        description = self.run_command(*cli, "describe", "theme", "default")
        self.assertIn("palette:", description)
        self.verify_no_enabled_apps()

    # @proves s-h5q8zb
    # @proves s-n6d4yf
    # {#ut-s7v4mq}
    def test_checkout_prompts_in_a_terminal_and_declining_preserves_app_files(self):
        self.use_existing_python_environment()
        zsh = self.home / ".zshrc"
        zsh.write_text("# user's existing startup\n")
        self.env["ZDOTDIR"] = str(self.home)
        master, terminal = pty.openpty()
        with subprocess.Popen(
            ["/bin/sh", ROOT / "install.sh"], cwd=ROOT, env=self.env,
            stdin=terminal, stdout=terminal, stderr=terminal,
        ) as installer:
            try:
                os.close(terminal)
                deadline = time.monotonic() + 15
                out = bytearray()
                while b"[A]ll / [s]elected / [n]one" not in out:
                    remaining = deadline - time.monotonic()
                    self.assertGreater(remaining, 0, out.decode(errors="replace"))
                    self.assertTrue(select.select([master], [], [], remaining)[0])
                    out.extend(os.read(master, 4096))
                os.write(master, b"N\n")
                self.assertEqual(installer.wait(timeout=5), 0, out.decode(errors="replace"))
            finally:
                os.close(master)
                if installer.poll() is None:
                    installer.terminate()
        self.assertEqual(zsh.read_text(), "# user's existing startup\n")
        self.assertFalse((self.home / ".codex/hooks.json").exists())

    # @proves s-u9x7rk
    # {#ut-s2m6xr}
    def test_tap_command_runs_setup_at_the_selected_keg(self):
        keg = self.workspace / "keg with spaces"
        binary = keg / "bin/tuicolors"
        binary.parent.mkdir(parents=True)
        binary.write_text('#!/bin/sh\nprintf "%s:%s" "$1" "$(test -t 0 && echo tty)"\n')
        binary.chmod(0o755)
        brew_log = self.workspace / "brew.log"
        brew = self.command("brew", """\
printf '%s\n' "$*" >> "$TEST_BREW_LOG"
case "$1" in
    install) exit 0;;
    --prefix) printf '%s\n' "$TEST_KEG";;
esac
""")
        env = {**self.env, "HOMEBREW_BREW_FILE": str(brew),
               "TEST_BREW_LOG": str(brew_log), "TEST_KEG": str(keg)}
        master, terminal = pty.openpty()
        try:
            subprocess.run([ROOT / "homebrew/brew-install-tuicolors"], cwd=ROOT,
                           env=env, stdin=terminal, stdout=terminal, check=True,
                           timeout=5)
            self.assertEqual(os.read(master, 100), b"setup:tty")
        finally:
            os.close(master)
            os.close(terminal)
        self.assertEqual(brew_log.read_text().splitlines(), [
            "install debonet/tap/tuicolors", "--prefix debonet/tap/tuicolors",
        ])

    def brew_recipe(self):
        archive = b"pinned source"
        checksum = hashlib.sha256(archive).hexdigest()
        version = "v3.2.0"
        release = f"https://github.com/debonet/tuicolors/archive/refs/tags/{version}.tar.gz"
        tap = self.workspace / "tap"
        self.run_command("git", "init", "--quiet", tap)
        self.command("curl", 'printf "%s" "$TEST_SOURCE" > "$7"\n')
        self.run_command(ROOT / "homebrew/prepare-tap", version, tap,
                         env={**self.env, "TEST_SOURCE": archive.decode()})
        return tap / "Formula/tuicolors.rb", release, checksum

    def install_formula(self, keg, recipe):
        helper = Path(__file__).with_name("trace_homebrew_install.rb")
        runner = 'HOMEBREW_PREFIX = ENV.fetch("TEST_PREFIX"); load ARGV.shift'
        result = self.run_command("ruby", "-e", runner, helper, recipe, env={
            **self.env, "TEST_KEG": str(keg), "TEST_PREFIX": str(self.workspace),
        })
        return json.loads(result)

    # @proves s-c4j7vg
    # @proves s-a9z6t4
    # @proves s-b2f6qd
    # @proves s-n6d4yf
    # @proves s-v8k3am
    # @proves s-xp6s9v
    # @proves s-b4q8ht
    # @proves s-p4q8mv
    # @proves s-t3n7yx
    # {#ut-c9fr2k}
    def test_formula_stages_release_contents_without_touching_user_settings(self):
        recipe, release, checksum = self.brew_recipe()
        first = self.workspace / "Cellar/tuicolors/3.2.0"
        second = self.workspace / "Cellar/tuicolors/3.2.1"
        config = self.home / ".tuicolors"
        config.write_text("# user settings\n")
        local = self.register_existing_theme()
        trace = self.install_formula(first, recipe)
        self.assertEqual((trace["release"], trace["checksum"]), (release, checksum))
        wheel = trace["wheel_install"]
        self.assertTrue(wheel["isolated"])
        self.assertTrue(wheel["interpreter"].endswith("/python@3.14/bin/python3.14"))
        self.assertRegex(wheel["wheel"], r"^pyyaml-.*-cp314-.*_arm64\.whl$")
        for name in ("man1/tuicolors.1", "man5/tuicolors.5"):
            self.assertEqual((first / "share/man" / name).read_bytes(),
                             (ROOT / "man" / name).read_bytes())
        for pack in ("modules/default-theme-pack", "theme-packs/coolors-trending"):
            expected = {file.name for file in theme_files(ROOT / pack)}
            self.assertTrue(expected)
            self.assertEqual(expected, {file.name for file in
                                        theme_files(first / "libexec" / pack)})
        self.verify_visual_theme_pack(first / "libexec" / VISUAL_PACK)
        self.verify_app_packages(first / "libexec")
        self.assertEqual(config.read_text(), "# user settings\n")
        self.assertEqual(local.read_text(), "# local theme override\n")
        self.verify_no_enabled_apps()
        self.install_formula(second, recipe)
        for keg in (first, second):
            interpreter = keg / "libexec/venv/bin/python"
            with interpreter.open("a", encoding="utf-8") as output:
                output.write('printf "%s\\n" "$TUICOLORS_HOMEBREW_PREFIX"\n')
        opt = self.workspace / "opt/tuicolors"
        opt.parent.mkdir()
        opt.symlink_to(first, target_is_directory=True)
        launcher = opt / "bin/tuicolors"
        original = self.run_command("/bin/sh", launcher).splitlines()
        opt.unlink()
        opt.symlink_to(second, target_is_directory=True)
        updated = self.run_command("/bin/sh", launcher).splitlines()
        self.assertEqual(original, [
            str(launcher), str(first / "libexec/bin/tuicolors"),
            str(self.workspace),
        ])
        self.assertEqual(updated, [
            str(launcher), str(second / "libexec/bin/tuicolors"),
            str(self.workspace),
        ])

    # @proves s-z6m2ap
    # {#ut-k9w2cz}
    def test_formula_caveats_point_to_interactive_setup(self):
        recipe, _, _ = self.brew_recipe()
        trace = self.install_formula(self.workspace / "payload", recipe)
        self.assertIn("Run tuicolors setup", trace["caveats"])
