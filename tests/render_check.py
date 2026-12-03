#!/usr/bin/env python3
"""Execute the shipped Calamares writer for a matrix of choices and assert
what lands (runs in CI, needs root for the installer's chown).

Unlike patch_consistency.py (which checks the patch sources agree), this
runs the GENERATED main.py's scoot branch with stubbed Calamares globals,
exactly as the installer would: look x location x user presence. It asserts
the rendered files (look, nh.flake, no leftover markers, user stanzas),
the flake.lock bytes, the git repo with its first commit, ownership, and
the /etc/nixos symlink (home) or real dir (system).

Then the canonical check: render the exact config scripts/qemu-test.sh
installs (scoot-afterglow, home folder, user scoot, host scoot, UTC,
en_US.UTF-8, 25.11, static QEMU hardware) and assert it evaluates to the
same toplevel as nix/target-machine.nix (drvPath match). The ISO ships
that toplevel in isoImage.storeContents, and the offline install
(substitute=false into an empty target store) only works if the two are
identical — so any drift fails here in seconds, not after a 45-minute
QEMU run. SYSTEM env selects the platform (default x86_64-linux, as in
CI's check job); evaluation only, no builds.

Usage (CI runs it with sudo after building calamares-ext-patched-src):
  sudo python3 tests/render_check.py <generated-main.py> <repo-iso-target-dir>
"""

import os
import re
import shutil
import subprocess
import sys
import textwrap

main_py_path, target_dir = sys.argv[1:]

CAN_CHOWN = os.geteuid() == 0
chown_calls = []
_real_check_output = subprocess.check_output


def _check_output(cmd, **kw):
    # Local runs are rarely root: record the installer's chown instead of
    # performing it, and assert on the recorded call. Under sudo (CI) the
    # real chown runs and ownership itself is asserted.
    if cmd[0] == "chown" and not CAN_CHOWN:
        chown_calls.append(tuple(cmd))
        return b""
    return _real_check_output(cmd, **kw)


class FakeSubprocess:
    check_output = staticmethod(_check_output)

src = open(main_py_path).read()
start = src.index('    scoot_choice = gs.value("packagechooser_packagechooser")')
endmark = '    else:\n        libcalamares.utils.host_env_process_output(["cp", "/dev/stdin", config], None, cfg)'
end = src.index(endmark)
branch = textwrap.dedent(src[start:end])
post_start = src.index('    scoot_post_choice = gs.value("packagechooser_packagechooser")')
post_endmark = '    libcalamares.job.setprogress(INSTALL_PROGRESS_END)'
post_end = src.index(post_endmark)
post_branch = textwrap.dedent(src[post_start:post_end])

warnings = []


class FakeGS:
    def __init__(self, choice, loc):
        self.choice, self.loc = choice, loc

    def value(self, k):
        return {
            "packagechooser_packagechooser": self.choice,
            "packagechooser_scoot-location": self.loc,
        }.get(k)


class FakeCal:
    class utils:
        @staticmethod
        def host_env_process_output(cmd, unused, text):
            assert cmd[:2] == ["cp", "/dev/stdin"]
            os.makedirs(os.path.dirname(cmd[2]), exist_ok=True)
            open(cmd[2], "w").write(text)

        @staticmethod
        def warning(msg):
            warnings.append(msg)


CASES = [
    # (desktop id, location id, variables, expected layout, expected look, expected nh.flake, user stanza?)
    ("scoot-afterglow", "home", {"hostname": "t", "username": "u", "fullname": "U T", "timezone": "Etc/UTC", "LANG": "en_US.UTF-8", "nixosversion": "25.11"},
     "home", "afterglow", "/home/u/nixos-config", True),
    ("scoot-matte-ink", "home", {"hostname": "t", "username": "u", "fullname": "U T", "timezone": "Etc/UTC", "LANG": "en_US.UTF-8", "nixosversion": "25.11"},
     "home", "matte-ink", "/home/u/nixos-config", True),
    ("scoot-linen", "system", {"hostname": "t", "username": "u", "fullname": "U T", "timezone": "Etc/UTC", "LANG": "en_US.UTF-8", "nixosversion": "25.11"},
     "system", "linen", "/etc/nixos", True),
    ("scoot-hearth", "system", {"hostname": "nixos", "nixosversion": "25.11"},
     "system", "hearth", "/etc/nixos", False),
    # Fallbacks: home without a user, and an unknown location, both land system-wide.
    ("scoot-afterglow", "home", {"hostname": "nixos", "nixosversion": "25.11"},
     "system", "afterglow", "/etc/nixos", False),
    ("scoot-afterglow", "bogus", {"hostname": "t", "username": "u", "fullname": "U T", "nixosversion": "25.11"},
     "home", "afterglow", "/home/u/nixos-config", True),
]

failures = []


def check(cond, msg):
    if not cond:
        failures.append(msg)
        print("FAIL:", msg)


check("--override-input" not in src, "generated main.py must not carry --override-input")
check('"substitute"' in src, "generated main.py lost substitute=false")


for choice, loc, variables, layout, look, nh_flake, want_user in CASES:
    tag = f"{choice}/{loc}/{'user' if 'username' in variables else 'nouser'}"
    before = len(failures)
    root = f"/tmp/render-check-{choice}-{loc}-{ 'u' if 'username' in variables else 'n'}"
    shutil.rmtree(root, ignore_errors=True)
    os.makedirs(root + "/etc/nixos", exist_ok=True)
    open(root + "/etc/nixos/configuration.nix", "w").write("# classic boilerplate\n")
    open(root + "/etc/nixos/hardware-configuration.nix", "w").write("{ }\n")
    g = {"gs": FakeGS(choice, loc), "libcalamares": FakeCal(),
         "root_mount_point": root, "variables": dict(variables),
         "os": os, "re": re, "subprocess": FakeSubprocess}
    warnings.clear()
    chown_calls.clear()
    exec(branch, g)  # noqa: S102 (test harness for generated installer code)
    exec(post_branch, g)  # post-install ownership handoff, same stubs
    flakedir = root + ("/home/u/nixos-config" if layout == "home" and "username" in variables else "/etc/nixos")
    if layout == "home" and "username" not in variables:
        flakedir = root + "/etc/nixos"
    for name in ("flake.nix", "configuration.nix", "flake.lock", "hardware-configuration.nix"):
        check(os.path.isfile(os.path.join(flakedir, name)), f"{tag}: missing {name}")
    config = open(os.path.join(flakedir, "configuration.nix")).read()
    check(config.count(f'look = "{look}"') == (2 if want_user else 1),
          f"{tag}: look {look} in wrong number of halves")
    check(f'flake = "{nh_flake}"' in config, f"{tag}: nh.flake {nh_flake} missing")
    check("@@" not in config, f"{tag}: leftover marker in configuration.nix")
    check('users.users."u"' in config if want_user else "users.users." not in config,
          f"{tag}: user stanza wrong")
    check(open(os.path.join(flakedir, "flake.lock")).read() == open(os.path.join(target_dir, "flake.lock")).read(),
          f"{tag}: flake.lock bytes differ from the shipped lock")
    # Themed greeter template: every render carries the GTK theme
    # switch on the look's polarity (scoot's own greeter wiring does
    # the rest; values are asserted by evaluation below).
    check("services.displayManager.regreet" in config, f"{tag}: ReGreet theme block missing")
    check("Adwaita-dark" in config and "lookManifest" in config, f"{tag}: polarity GTK theme missing")
    if layout == "home":
        check(os.path.islink(root + "/etc/nixos"), f"{tag}: /etc/nixos is not a symlink")
        if CAN_CHOWN:
            st = os.stat(flakedir)
            check((st.st_uid, st.st_gid) == (1000, 100), f"{tag}: ownership {(st.st_uid, st.st_gid)} != (1000, 100)")
        else:
            check(chown_calls == [("chown", "-R", "1000:100", root + "/home/u")],
                  f"{tag}: chown call wrong (non-root run): {chown_calls}")
    else:
        check(not os.path.islink(root + "/etc/nixos"), f"{tag}: /etc/nixos should be a real dir")
        check(chown_calls == [], f"{tag}: system install must not chown: {chown_calls}")
    log = subprocess.check_output(["git", "-C", flakedir, "log", "--oneline"]).decode()
    check(len(log.strip().splitlines()) == 1 and "Initial scoot system" in log, f"{tag}: git first commit wrong: {log!r}")
    tracked = subprocess.check_output(["git", "-C", flakedir, "ls-files"]).decode().split()
    check(sorted(tracked) == ["configuration.nix", "flake.lock", "flake.nix", "hardware-configuration.nix"],
          f"{tag}: tracked files wrong: {tracked}")
    if len(failures) == before:
        print(f"case OK: {tag}")
    shutil.rmtree(root, ignore_errors=True)

if failures:
    print(f"render-check FAILED ({len(failures)} problems)")
    sys.exit(1)
print("render-check OK")

# --- the installer offers exactly the pinned scoot's shipped looks -----
# The look list, and every per-look expectation below, comes from the
# scoot tree the target flake pins (looks/<name>/look.toml and
# docs/examples/<name>/), never from a copy in this repo: a scoot bump
# that adds, retires or restyles a look fails here, in seconds.
import json as _json

_lock = _json.load(open(os.path.join(target_dir, "flake.lock")))
_scoot_locked = _lock["nodes"]["scoot"]["locked"]
_scoot_ref = (f'github:{_scoot_locked["owner"]}/{_scoot_locked["repo"]}/{_scoot_locked["rev"]}'
              f'?narHash={_scoot_locked["narHash"]}')
_SCOOT_EXPR = 'builtins.getFlake "' + _scoot_ref + '"'
SHIPPED = _json.loads(subprocess.check_output(
    ["nix", "eval", "--impure", "--json", "--expr",
     'let s = ' + _SCOOT_EXPR + '; d = builtins.readDir (s + "/looks"); in '
     'builtins.filter (n: d.${n} == "directory" && builtins.pathExists (s + "/looks/${n}/look.toml")) '
     '(builtins.attrNames d)'],
    stderr=subprocess.DEVNULL).decode())
import ast as _ast

_looks_m = re.search(r"scoot_looks = (\{[^}]*\})", src)
check(_looks_m is not None, "generated main.py lost its scoot_looks table")
_offered = sorted(_ast.literal_eval(_looks_m.group(1)).values()) if _looks_m else []
check(_offered == sorted(SHIPPED), f"installer looks {_offered} != the pinned scoot's shipped looks {sorted(SHIPPED)}")
check("afterglow" in SHIPPED, "the pinned scoot no longer ships afterglow (the installer and live default)")
if failures:
    print(f"catalog-check FAILED ({len(failures)} problems)")
    sys.exit(1)
print(f"catalog-check OK: {', '.join(sorted(SHIPPED))}")


def _render_look(look, kind):
    """Run the writer for scoot-<look> in the home folder; return the flake dir."""
    root = f"/tmp/render-check-{kind}-{look}"
    shutil.rmtree(root, ignore_errors=True)
    os.makedirs(root + "/etc/nixos", exist_ok=True)
    open(root + "/etc/nixos/configuration.nix", "w").write("# classic boilerplate\n")
    open(root + "/etc/nixos/hardware-configuration.nix", "w").write("{ }\n")
    variables = {"hostname": "t", "username": "u", "fullname": "U T", "timezone": "Etc/UTC",
                 "LANG": "en_US.UTF-8", "nixosversion": "25.11"}
    g = {"gs": FakeGS("scoot-" + look, "home"), "libcalamares": FakeCal(),
         "root_mount_point": root, "variables": dict(variables),
         "os": os, "re": re, "subprocess": FakeSubprocess}
    warnings.clear()
    exec(branch, g)  # noqa: S102 (test harness for generated installer code)
    flakedir = root + "/home/u/nixos-config"
    shutil.copyfile(os.path.join(target_dir, "hardware-configuration.nix"),
                    os.path.join(flakedir, "hardware-configuration.nix"))
    return root, flakedir


def _leaves(table, path=()):
    """Every (key path, value) leaf of a TOML table; lists are leaves."""
    for key, val in table.items():
        if isinstance(val, dict):
            yield from _leaves(val, path + (key,))
        else:
            yield path + (key,), val


def _eval(expr):
    """nix eval --json; the evaluation's stderr (warnings) rides along."""
    proc = subprocess.run(["nix", "eval", "--impure", "--json", "--expr", expr],
                          stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    if proc.returncode != 0:
        print(proc.stderr.decode()[-4000:])
        raise SystemExit(f"nix eval failed ({proc.returncode})")
    return _json.loads(proc.stdout.decode()), proc.stderr.decode()


# --- greeter looks check: every look evaluates to its theme --------
# Re-exec the writer once per look and read back the evaluated greeter
# values (backdrop, GTK theme, dark signal, background fit, CSS) beside
# the same look's manifest and ReGreet sheet from the pinned scoot, with
# one nix eval each: the installed login screen must wear every look.
for _look in sorted(SHIPPED):
    _root, _flakedir = _render_look(_look, "greeter")
    _expr = (
        'let f = builtins.getFlake "path:' + _flakedir + '"; '
        's = f.inputs.scoot.outPath; '
        'c = f.nixosConfigurations.scoot.config; '
        'r = c.services.displayManager.regreet; '
        'm = builtins.fromTOML (builtins.readFile (s + "/looks/' + _look + '/look.toml")); '
        'css = r.extraCss; '
        'cssText = if builtins.isPath css || builtins.substring 0 11 (toString css) == "/nix/store/" '
        'then builtins.readFile css else css; in { '
        'look = c.programs.scoot.look; '
        'greeterLook = c.programs.scoot.greeter.look; '
        'bg = if c.programs.scoot.greeter.background == null then null else toString c.programs.scoot.greeter.background; '
        'bgPath = r.settings.background.path or null; '
        'theme = r.theme.name; '
        'dark = r.settings.GTK.application_prefer_dark_theme; '
        'fit = r.settings.background.fit; '
        'css = cssText; '
        'wantCss = builtins.readFile (s + "/docs/examples/' + _look + '/regreet.css"); '
        'polarity = m.polarity; accent = m.palette.accent; '
        'image = m.wallpaper.image or null; }'
    )
    _got, _stderr = _eval(_expr)
    _dark = _got["polarity"] == "dark"
    _theme = "Adwaita-dark" if _dark else "Adwaita"
    check("retired" not in _stderr, f"greeter/{_look}: evaluation warns about a retired look: {_stderr.strip()[-300:]}")
    check(_got["look"] == _look and _got["greeterLook"] == _look,
          f"greeter/{_look}: look {_got['look']} / greeter look {_got['greeterLook']} != {_look}")
    if _got["image"] is None:
        check(_got["bg"] is None, f"greeter/{_look}: background should be null (the look ships no wallpaper), got {_got['bg']}")
    else:
        # scoot converts the look's WebP wallpaper to a PNG ReGreet can
        # decode (scoot-greeter-<look>.png), and ReGreet reads that path.
        check(_got["bg"] is not None and _got["bg"].endswith(f"scoot-greeter-{_look}.png"),
              f"greeter/{_look}: background {_got['bg']} is not the {_look} wallpaper (scoot-greeter-{_look}.png)")
        check(_got["bgPath"] == _got["bg"], f"greeter/{_look}: ReGreet background.path {_got['bgPath']} != {_got['bg']}")
    check(_got["theme"] == _theme, f"greeter/{_look}: theme {_got['theme']} != {_theme}")
    check(_got["dark"] is _dark, f"greeter/{_look}: dark signal {_got['dark']} != {_dark} ({_got['polarity']} look)")
    check(_got["fit"] == "Cover", f"greeter/{_look}: background fit {_got['fit']} != Cover")
    check(_got["css"] == _got["wantCss"], f"greeter/{_look}: extraCss is not the look's own regreet.css")
    check(_got["accent"].lower() in _got["css"].lower(), f"greeter/{_look}: accent {_got['accent']} missing from extraCss")
    if not [f for f in failures if f.startswith(f"greeter/{_look}")]:
        print(f"greeter OK: {_look} (bg={_got['bg']}, theme={_theme}, accent={_got['accent']})")
    shutil.rmtree(_root, ignore_errors=True)

if failures:
    print(f"greeter-check FAILED ({len(failures)} problems)")
    sys.exit(1)
print("greeter-check OK")

# --- bar looks check: every look renders its example layout ----
# Re-exec the writer once per look and compare the evaluated bar
# settings (both halves) with the look's example bar.toml from the
# pinned scoot: the installed bar must wear every example layout
# verbatim plus the Nerd bar face, minus the live-only Welcome button,
# and pin no colors (the
# look layer brings those at runtime; a pinned palette would win over
# it per key).
for _look in sorted(SHIPPED):
    _root, _flakedir = _render_look(_look, "bar")
    _expr = (
        'let f = builtins.getFlake "path:' + _flakedir + '"; '
        's = f.inputs.scoot.outPath; '
        'got = f.nixosConfigurations.scoot.config.programs.scootbar.settings; '
        'hm = f.nixosConfigurations.scoot.config.home-manager.users.u.programs.scootbar.settings; in { '
        'inherit got hm; '
        'want = builtins.fromTOML (builtins.readFile (s + "/docs/examples/' + _look + '/bar.toml")); }'
    )
    _got, _stderr = _eval(_expr)
    _want = _got["want"]
    for _half, _settings in (("system", _got["got"]), ("home", _got["hm"])):
        _font = _settings.get("bar", {}).get("font", "")
        check(_font.endswith("DroidSansMNerdFontPropo-Regular.otf"),
              f"bar/{_look}: {_half} bar face {_font!r} is not the Nerd Propo file")
        # Every key the example sets lands verbatim (scoot's own modules
        # may add keys beside them, e.g. the notification push module).
        for _path, _val in _leaves(_want):
            _have = _settings
            for _k in _path:
                _have = _have.get(_k) if isinstance(_have, dict) else None
            check(_have == _val, f"bar/{_look}: {_half} {'.'.join(_path)} {_have!r} != the example's {_val!r}")
        check("colors" not in _settings, f"bar/{_look}: {_half} settings pin colors (they would win over the look layer)")
        check("welcome" not in _json.dumps(_settings),
              f"bar/{_look}: the live-only Welcome button leaked into the installed {_half} bar")
    if not [f for f in failures if f.startswith(f"bar/{_look}")]:
        print(f"bar OK: {_look} (left={_want['left']}, right={_want['right']}, height={_want['bar'].get('height')})")
    shutil.rmtree(_root, ignore_errors=True)

if failures:
    print(f"bar-check FAILED ({len(failures)} problems)")
    sys.exit(1)
print("bar-check OK")

# --- autologin warning: a ticked box must warn, not vanish --------
# The scoot branch writes its own greeter files (ReGreet, never
# autologin), so the stock autologin snippet never lands. Run the
# writer with autoLoginUser set and assert the warning names it.
class _AutoGS(FakeGS):
    def value(self, k):
        if k == "autoLoginUser":
            return "u"
        return super().value(k)


_autoroot = "/tmp/render-check-autologin"
shutil.rmtree(_autoroot, ignore_errors=True)
os.makedirs(_autoroot + "/etc/nixos", exist_ok=True)
open(_autoroot + "/etc/nixos/configuration.nix", "w").write("# classic boilerplate\n")
open(_autoroot + "/etc/nixos/hardware-configuration.nix", "w").write("{ }\n")
_g = {"gs": _AutoGS("scoot-afterglow", "home"), "libcalamares": FakeCal(),
      "root_mount_point": _autoroot,
      "variables": {"hostname": "t", "username": "u", "fullname": "U T", "nixosversion": "25.11"},
      "os": os, "re": re, "subprocess": FakeSubprocess}
warnings.clear()
exec(branch, _g)  # noqa: S102 (test harness for generated installer code)
check(any("automatic-login" in w for w in warnings),
      f"autologin tick drew no warning (warnings: {warnings})")
if not [f for f in failures if "autologin" in f]:
    print("autologin-warn OK")
shutil.rmtree(_autoroot, ignore_errors=True)

if failures:
    print(f"autologin-check FAILED ({len(failures)} problems)")
    sys.exit(1)
print("autologin-check OK")

# --- canonical check: the QEMU test's exact config == the mirror ------
# The patch bakes @@SYSTEM@@ at ISO build time, so the generated flake
# names its own system: read it back and compare against the mirror for
# that same system. (SYSTEM env overrides only when set explicitly, for
# manual runs against a re-targeted tree.)
CANON_VARS = {
    "hostname": "scoot",
    "username": "scoot",
    "fullname": "scoot",
    "timezone": "UTC",
    "LANG": "en_US.UTF-8",
    "nixosversion": "25.11",
}
canon_root = "/tmp/render-check-canonical"
shutil.rmtree(canon_root, ignore_errors=True)
os.makedirs(canon_root + "/etc/nixos", exist_ok=True)
open(canon_root + "/etc/nixos/configuration.nix", "w").write("# classic boilerplate\n")
open(canon_root + "/etc/nixos/hardware-configuration.nix", "w").write("{ }\n")
g = {"gs": FakeGS("scoot-afterglow", "home"), "libcalamares": FakeCal(),
     "root_mount_point": canon_root, "variables": dict(CANON_VARS),
     "os": os, "re": re, "subprocess": FakeSubprocess}
warnings.clear()
exec(branch, g)  # noqa: S102 (test harness for generated installer code)
canon_flakedir = canon_root + "/home/scoot/nixos-config"
# The test installs the static QEMU hardware, not the generator's
# output (see scripts/qemu-test.sh): same file the mirror imports.
shutil.copyfile(os.path.join(target_dir, "hardware-configuration.nix"),
                os.path.join(canon_flakedir, "hardware-configuration.nix"))
_flake = open(os.path.join(canon_flakedir, "flake.nix")).read()
check("@@SYSTEM@@" not in _flake, "canonical flake.nix has an unbaked @@SYSTEM@@")
canon_system = os.environ.get("SYSTEM") or re.search(r'system = "(x86_64-linux|aarch64-linux)"', _flake).group(1)
got = subprocess.check_output(
    ["nix", "eval", "--raw", canon_flakedir + "#nixosConfigurations.scoot.config.system.build.toplevel.drvPath"],
    stderr=subprocess.DEVNULL).decode().strip()
repo_root = os.path.abspath(os.path.join(target_dir, "..", ".."))
want = subprocess.check_output(
    ["nix", "eval", "--raw", repo_root + "#nixosConfigurations.scoot-target-" + canon_system + ".config.system.build.toplevel.drvPath"],
    stderr=subprocess.DEVNULL).decode().strip()
check(got == want, f"canonical toplevel drift: rendered {got} != mirror {want} ({canon_system})")
if failures:
    print(f"canonical-check FAILED ({len(failures)} problems)")
    sys.exit(1)
print(f"canonical-check OK ({canon_system}): {got}")
shutil.rmtree(canon_root, ignore_errors=True)
