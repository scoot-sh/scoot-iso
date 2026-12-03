#!/usr/bin/env python3
"""Consistency check for the scoot-iso installer patch (runs in CI via
`nix flake check`): the target files, the mirror module and the patch
script must agree, so drift fails fast instead of shipping a broken
installer."""

import re
import sys

flake_path, config_path, lock_path, hw_path, mirror_path, live_path, patch_path, item_path, location_path, netprobe_path, qemu_path, docker_path, ci_path, repo_path = sys.argv[1:]

failures = []


def check(condition: bool, message: str) -> None:
    if not condition:
        failures.append(message)


flake = open(flake_path).read()
config = open(config_path).read()
lock = open(lock_path).read()
hw = open(hw_path).read()
mirror = open(mirror_path).read()
live = open(live_path).read()
patch = open(patch_path).read()
item = open(item_path).read()
location = open(location_path).read()
netprobe = open(netprobe_path).read()
qemu = open(qemu_path).read()
docker = open(docker_path).read()
ci = open(ci_path).read()

NIXPKGS_REV = "78cc855faf4382e44b781c23bf9f456b924ef0e2"
# The scoot input rides the release tag (flake.nix names the tag); the
# lock pins the tag's commit. nixpkgs needs no re-sync: v0.8.0's own
# flake.lock names this same nixpkgs rev.
SCOOT_REF = "v0.8.0"
SCOOT_REV = "66d0e36d92f73b7013a0da373891307c69f5f95c"
HM_REV = "f53f3267f5d009dd8f99443505e609389d7ff267"
CACHIX_URL = "https://scoot-sh.cachix.org"
CACHIX_KEY = "scoot-sh.cachix.org-1:QMj7CMw8uqZxrvqqm6SggdxTHz6Q4prt30ydDcXJXCo="
LOOK = 'look = "afterglow"'
LOOK_MARKER = "@@SCOOT_LOOK@@"
# scoot v0.8.0's shipped looks (its looks/ directory), afterglow (its
# default) first. tests/render_check.py compares the generated writer's
# table against the pinned scoot tree itself.
SCOOT_IDS = [
    "scoot-afterglow",
    "scoot-hearth",
    "scoot-linen",
    "scoot-nocturne",
    "scoot-sumi",
    "scoot-frostline",
    "scoot-graphite",
    "scoot-matte-ink",
]
# Retired in scoot v0.8.0 (scoot's migrateName maps each to its
# replacement with an evaluation warning): nothing here may name one.
RETIRED_LOOKS = ("moonrise", "ginger-night", "music-desk", "radial-burst", "vinyl-sunset")

# Target flake.nix: same revs, system baked at ISO build, scoot attr.
check(f"nixpkgs/{NIXPKGS_REV}" in flake, "target flake.nix lost the pinned nixpkgs rev")
check(f"scoot-sh/scoot/{SCOOT_REF}" in flake, "target flake.nix lost the pinned scoot release tag")
check(f"home-manager/{HM_REV}" in flake, "target flake.nix lost the pinned home-manager rev")
check("@@SYSTEM@@" in flake, "target flake.nix lost its @@SYSTEM@@ placeholder")
check("nixosConfigurations.scoot" in flake, "target flake.nix lost nixosConfigurations.scoot")

# Target flake.lock: the same revs as flake.nix, github-only, no
# placeholders or path: overrides (it is written verbatim; the install
# runs --no-write-lock-file so it stays pristine).
import json as _json

lock_data = _json.loads(lock)
for _node in ("nixpkgs", "scoot", "home-manager"):
    _locked = lock_data["nodes"][_node]["locked"]
    check(_locked.get("type") == "github", f"target flake.lock node {_node} is not github-pinned")
for _node in ("nixpkgs", "home-manager"):
    _locked = lock_data["nodes"][_node]["locked"]
    check(_locked["rev"] in flake, f"target flake.lock rev {_locked['rev']} not in target flake.nix")
# The scoot input rides the release tag, so its lock rev is the tag's
# commit rather than a literal line in flake.nix.
check(lock_data["nodes"]["scoot"]["locked"]["rev"] == SCOOT_REV,
      f"target flake.lock scoot rev is not the {SCOOT_REF} commit")
check('"type": "path"' not in lock, "target flake.lock must not contain path: overrides")
check("@@" not in lock, "target flake.lock must not contain placeholders")

# Target configuration.nix: flake-style module with the desktop profile.
check("{ config, pkgs, inputs, ... }:" in config, "target configuration.nix lost its flake-module header")
check("{ config, pkgs, inputs, ... }:" in config, "target configuration.nix lost its flake-module header")
check("inputs.scoot.nixosModules.scoot" in config, "target configuration.nix lost the scoot NixOS module import")
check("inputs.scoot.nixosModules.scootbar" in config, "target configuration.nix lost the scootbar NixOS module import")
check("inputs.home-manager.nixosModules.home-manager" in config, "target configuration.nix lost the home-manager import")
check("desktop.enable = true" in config, "target configuration.nix lost desktop.enable")
check("session.enable = true" in config, "target configuration.nix lost session.enable")
check("greeter.enable = true" in config, "target configuration.nix lost greeter.enable")
check("programs.scootbar" in config and "enable = true" in config, "target configuration.nix lost scootbar.enable")
check("programs.nh" in config and "enable = true" in config, "target configuration.nix lost nh.enable")
check('@@SCOOT_NH_FLAKE@@' in config, "target configuration.nix lost its @@SCOOT_NH_FLAKE@@ marker")
check('"git"' in config or " git\n" in config, "target configuration.nix lost git for the nixos-config repo")
check("services.qemuGuest.enable = true" in config, "target configuration.nix lost qemuGuest")
check("services.qemuGuest.enable = true" in mirror, "mirror lost qemuGuest")
check("environment.systemPackages" in config and "foot" in config, "target configuration.nix lost foot")
check("environment.systemPackages" in mirror and "foot" in mirror, "mirror lost foot")
check("inputs.scoot.homeModules.scoot" in patch, "patch HM stanza lost the scoot home module")
check("inputs.scoot.homeModules.scootbar" in patch, "patch HM stanza lost the scootbar home module")
check(CACHIX_URL in config and CACHIX_KEY in config, "target configuration.nix lost the Cachix substituter")
check("experimental-features" in config and "flakes" in config, "target configuration.nix lost experimental-features (nh needs it)")
check("experimental-features" in mirror and "flakes" in mirror, "mirror lost experimental-features")
check("autoLogin" not in config and "autologinUser" not in config, "target configuration.nix must never autologin")
for marker in ("@@TIMEZONE@@", "@@LOCALE@@", "@@SCOOT_USERS@@", "@@SCOOT_HM_USER@@", LOOK_MARKER):
    check(marker in config, f"target configuration.nix lost marker {marker}")

# Mirror module agrees on the load-bearing lines. The template carries
# the look only via the @@SCOOT_LOOK@@ marker (once, in the NixOS half;
# the home-manager half lives in the patch stanza, also as the marker);
# the mirror resolves both halves inline to afterglow.
check(config.count(LOOK_MARKER) == 1, "target configuration.nix should hold @@SCOOT_LOOK@@ exactly once")
check(config.count(f'look = "{LOOK_MARKER}"') == 1, "target configuration.nix should hold one look line (the marker)")
check(LOOK in mirror, "mirror lost the look")
check("inputs.scoot.homeModules.scoot" in patch and LOOK_MARKER in patch, "patch HM stanza lost the look marker")
check(mirror.count(LOOK) == 2, "mirror should hold the look twice (system + user)")
# nvim as the default editor everywhere (live + installed): the
# template carries one system half, the patch stanza the user half,
# the mirror and live each resolve both halves inline.
check('desktop.apps.editor.default = "nvim"' in config, "target configuration.nix lost editor.default nvim")
check('desktop.theme.targets.editor.nvim.enable = true' in config, "target configuration.nix lost theme.targets.editor.nvim.enable")
check('desktop.apps.editor.default = "nvim"' in patch, "patch HM stanza lost editor.default nvim")
check('desktop.theme.targets.editor.nvim.enable = true' in patch, "patch HM stanza lost theme.targets.editor.nvim.enable")
check(mirror.count('desktop.apps.editor.default = "nvim"') == 2, "mirror should hold editor.default nvim twice (system + user)")
check(mirror.count('desktop.theme.targets.editor.nvim.enable = true') == 2, "mirror should hold nvim.enable twice (system + user)")
check(live.count('desktop.apps.editor.default = "nvim"') == 2, "live session should hold editor.default nvim twice (system + user)")
check(live.count('desktop.theme.targets.editor.nvim.enable = true') == 2, "live session should hold nvim.enable twice (system + user)")
check(CACHIX_URL in mirror and CACHIX_KEY in mirror, "mirror lost the Cachix substituter")
check("greeter.enable = true" in mirror, "mirror lost greeter.enable")
check("session.enable = true" in mirror, "mirror lost session.enable")
check("desktop.enable = true" in mirror, "mirror lost desktop.enable")
check("autoLogin" not in mirror, "mirror must never autologin")
check("home-manager.users.scoot.programs.scoot" in mirror, "mirror lost the home-manager user profile")

# Static QEMU hardware: deterministic (device paths, no UUIDs), shared
# by the reference target and the test. It travels into the guest as a
# qemu-ga argv arg, so it must not contain single quotes (it rides
# inside a single-quoted argv word through two shells).
check("qemu-guest.nix" in hw, "hardware file lost the qemu-guest profile import")
check('device = "/dev/vda2"' in hw and 'fsType = "ext4"' in hw, "hardware file lost the vda2 ext4 root")
check('device = "/dev/vda1"' in hw and 'fsType = "vfat"' in hw, "hardware file lost the vda1 vfat /boot")
check("by-uuid" not in hw and "UUID=" not in hw, "hardware file must not contain UUIDs (non-deterministic)")
check("hostName" not in hw, "hardware file must not set the hostname (configuration.nix owns it)")
check("'" not in hw, "hardware file must not contain single quotes (it travels as a single-quoted argv arg)")
check("systemd-boot" in hw, "hardware file lost systemd-boot")
check("../iso/target/hardware-configuration.nix" in mirror, "mirror lost the static-hardware import")
check("uid = 1000" in mirror and 'group = "users"' in mirror, "mirror lost the pinned install uid/gid")

# Patch script carries every placeholder and the install mechanism.
for token in ("@@SCOOT_HM_USER@@", "@@SCOOT_USERS@@", "@@SCOOT_LOOK@@", "@@SCOOT_NH_FLAKE@@", "HM_USER_STANZA", "USERS_STANZA"):
    check(token in patch, f"patch script lost {token}")
check("--flake" in patch, "patch script lost the flake install command")
check('"--override-input"' not in patch, "patch script must not carry --override-input (inputs ship in the ISO instead)")
check('"--no-write-lock-file"' in patch, "patch script lost --no-write-lock-file (the installed lock must stay github-pinned)")
check('"--no-channel-copy"' in patch, "patch script lost --no-channel-copy (the channel cannot copy offline; a flake system needs none)")
# Network modes: online installs use the normal substituters (no
# substitute=false); only offline installs pin the shipped store.
check("scoot_netmode" in patch, "patch script lost the network-mode decision")
check("/tmp/scoot-netmode" in patch, "patch script lost the pre-partition probe handoff read")
check("urlopen" in patch and "nix-cache-info" in patch, "patch script lost the live substituter probe fallback")
check("scoot install network mode" in patch, "patch script lost the mode log line")
check('"--option", "substitute", "false"' in patch, "patch script lost substitute=false for the offline install")
check("nixosInstallCmd.extend" in patch, "patch script lost the install-command extension")
# Offline pre-flight: eval the target toplevel, check its closure
# against the live store, and fail with the missing-path list before
# nixos-install writes anything.
check('"nix", "path-info", "-r", "--offline"' in patch, "patch script lost the pre-flight closure check")
check('"nix", "derivation", "show"' in patch, "patch script lost the missing-path enrichment (dry-run outputs)")
check("could not be evaluated from the ISO" in patch, "patch script lost the eval-failure refusal")
check('startswith("/nix/store/")' in patch, "patch script lost the store-path-only closure parse (warnings must not pollute it)")
check("scoot install needs the network" in patch, "patch script lost the offline-refusal title")
check("Connect to the network" in patch, "patch script lost the connect-to-the-network message")
# Closure presence is symlink-aware (lexists, not exists): since scoot
# v0.6.0 the target closure carries home-manager out-of-store symlinks
# (the wob look leaf's wob.ini), which dangle until the first look
# sync renders their target. exists() follows the link and misreports
# the shipped file as missing, refusing an install the ISO could do.
check("out-of-store" in patch, "patch script lost the out-of-store rationale for the symlink-aware presence check")
check("os.path.lexists(p)" in patch, "patch script lost lexists in the pre-flight closure check (dangling out-of-store links misreport as missing)")
check("os.path.lexists(_scoot_out)" in patch, "patch script lost lexists in the missing-path enrichment (dangling out-of-store links misreport as missing)")
check("out-of-store" in qemu, "qemu-test lost the out-of-store rationale for the symlink-aware presence checks")
check("os.path.lexists(p)" in qemu, "qemu-test lost lexists in the phase-2a pre-flight (dangling out-of-store links misreport as missing)")
check("os.path.lexists(out)" in qemu, "qemu-test lost lexists in the phase-2a enrichment (dangling out-of-store links misreport as missing)")
check(qemu.count('[ -L \\"\\$p\\" ]') == 2, "qemu-test presence loops lost the -L symlink arm (phase 2b pre-flight and tweak-have)")
# The graphical install needs the network (welcome.conf requires
# internet, asserted by the patch), and a GUI install never matches the
# shipped canonical closure. The refusal therefore says what already
# ran and sends the user back to the start; "install on hardware
# matching the ISO" was never achievable from the GUI.
check("run the installer again" in patch, "patch refusal lost the run-the-installer-again remedy")
check("partitions are already formatted" in patch, "patch refusal must say what already ran (partitions formatted, config written)")
check("welcome_required" in patch and "no longer requires internet" in patch, "patch lost the welcome.conf internet-requirement assertion")
for _name, _text in (("patch", patch), ("qemu-test", qemu)):
    check("hardware matching the ISO" not in _text, f"{_name} still offers the unreachable 'hardware matching the ISO' remedy")
# The scoot branch writes its own greeter files (ReGreet, never
# autologin): a ticked autologin box must warn, not vanish silently.
check('gs.value("autoLoginUser")' in patch, "patch script lost the autologin read")
check("ignores the automatic-login choice" in patch, "patch script lost the autologin-ignored warning")
check('"nix", "flake", "archive", "--to"' in patch, "patch script lost the flake archive (the build fetches inputs into the empty target store)")
check('"nix", "copy", "--to"' in patch, "patch script lost the closure pre-copy (building into the target store does not consult the live store)")
check('"--no-check-sigs"' in patch, "patch script lost --no-check-sigs (ISO paths carry no signatures into the fresh target store)")
check("nixos-rebuild build --flake /etc/nixos#scoot" in qemu, "qemu-test lost the user-run offline rebuild")
check("nh os switch" in qemu, "qemu-test lost the nh switch")
check("config.system.build.toplevel" in patch, "patch script lost the pre-copy toplevel eval")
check('\"substitute\"' in patch and '\"false\"' in patch, "patch script lost substitute=false (gaps must fail loud offline)")
check('"/home/" + scoot_cmd_user + "/nixos-config#scoot"' in patch, "patch script lost the home-folder install ref")
check('"/etc/nixos#scoot"' in patch, "patch script lost the system-wide install ref")
check("setprogress(INSTALL_PROGRESS_END)" in patch, "patch script lost the post-install anchor (ownership handoff)")
check('"1000:100"' in patch, "patch script lost the pinned ownership handoff")
check('"scoot_lock_text"' in patch or "scoot_lock_text = " in patch, "patch script lost the embedded flake.lock")
check("rides the release tag" in patch, "patch script lost the tag-pin drift gate (rev-literal check rejects the tag)")
check("scoot-location.conf" in patch, "patch script lost the location page config")
check("packagechooser@scoot-location" in patch, "patch script lost the location page sequence entry")
check("packagechooser_scoot-location" in patch, "patch script lost the location GS key read")
check("SCOOT_DEFAULT" in patch, "patch script lost the default-desktop constant")
check('SCOOT_DEFAULT = "scoot-afterglow"' in patch, "patch script lost the afterglow default")
for item_id in SCOOT_IDS:
    check(f'"{item_id}"' in patch, f"patch script lost chooser id {item_id}")
    check(f"- id: {item_id}" in item, f"packagechooser item lost id: {item_id}")
for anchor in ("host_env_process_output", "build-dir", "packagechooser_packagechooser"):
    check(anchor in patch, f"patch script lost anchor {anchor}")

# Desktop list items: exactly the eight scoot looks, afterglow first.
check("name: scoot" in item, "packagechooser item lost name: scoot")
check(item.count("- id: scoot-") == len(SCOOT_IDS), f"packagechooser item should hold exactly the {len(SCOOT_IDS)} scoot looks")
check(item.lstrip().startswith("- id: scoot-afterglow"), "packagechooser items should list afterglow (the default) first")
for _name, _text in (("target configuration.nix", config), ("mirror", mirror), ("live.nix", live),
                     ("patch script", patch), ("packagechooser item", item), ("qemu-test", qemu),
                     ("docker script", docker)):
    for _retired in RETIRED_LOOKS:
        check(_retired not in _text, f"{_name} still names the retired look {_retired}")

# Location page: the two choices, home default, one sentence each.
check("default: home" in location, "location page lost its home default")
for _loc in ("home", "system"):
    check(f"- id: {_loc}" in location, f"location page lost id: {_loc}")
check("mode: required" in location, "location page lost mode: required")
check("method: legacy" in location, "location page lost method: legacy")
check("nh os switch" in location, "location page lost the rebuild instruction")

# Pre-partition network probe: a shellprocess instance that records
# online/offline in /tmp/scoot-netmode before partition runs, and can
# never fail the job (the verdict is data).
check("dontChroot: true" in netprobe, "netprobe conf must run on the host (dontChroot)")
check("exit 0" in netprobe, "netprobe conf must always exit 0 (verdict is data, never a job failure)")
check("/tmp/scoot-netmode" in netprobe, "netprobe conf lost the /tmp/scoot-netmode handoff")
# A stale "online" from an earlier run in the same boot must never be
# trusted, and a hanging resolver must not push the step past
# Calamares' 30 s shellprocess limit (a timeout is a job error).
check("rm -f /tmp/scoot-netmode" in netprobe, "netprobe conf must drop a stale verdict before probing")
check("timeout 20 python3" in netprobe and "timeout: 30" in netprobe, "netprobe conf must cap the probe at 20 s inside the 30 s step limit")
check("https://cache.nixos.org/nix-cache-info" in netprobe, "netprobe conf lost the cache.nixos.org probe")
check("https://scoot-sh.cachix.org/nix-cache-info" in netprobe, "netprobe conf lost the scoot Cachix probe")
check("netprobe_file" in patch and "out_netprobe" in patch, "patch script lost the netprobe in/out args")
check("scoot-netprobe.conf" in patch, "patch script lost the netprobe config file")
check("shellprocess@scoot-netprobe" in patch, "patch script lost the pre-partition probe sequence entry")
check("module:   shellprocess" in patch, "patch script lost the shellprocess instance entry")

# Installed bar: each look's own example layout, read from the pinned
# scoot tree (docs/examples/<look>/bar.toml) rather than copied, in the
# template for every look and for the canonical one in the mirror. No
# palette is pinned: the look layer brings the colors at runtime, and a
# value in settings would win over it per key. The live-only Welcome
# button (and the live terminal/browser buttons) stay on the live
# session.
check('"/docs/examples/${look}/bar.toml"' in config and "builtins.fromTOML" in config,
      "template lost the per-look example bar layout read from the scoot tree")
check('"/docs/examples/afterglow/bar.toml"' in mirror, "mirror lost the afterglow example bar layout")
check('"/docs/examples/afterglow/bar.toml"' in live, "live session lost the afterglow example bar layout")
for _side, _text in (("target configuration.nix", config), ("mirror", mirror), ("live.nix", live)):
    check("colors = {" not in _text and "colors." not in _text,
          f"{_side} pins bar colors (they would win over the look layer per key)")
    check("load.sh" not in _text and "cpu.sh" not in _text,
          f"{_side} still names the retired examples' load/cpu scripts (gone in scoot v0.8.0)")
check("button.welcome" not in config, "template must not carry the live-only Welcome button")
check("button.welcome" in live, "live session lost the Welcome button")
check("button.welcome" not in mirror, "mirror must not carry the live-only Welcome button")
# One layout, whichever unit wins: the home unit's empty config used
# to shadow the system unit (same unit name, home wins), leaving the
# installed desktop on the bar binary's clock-only default. Both
# halves now draw the same layout, and the home unit stays off so
# exactly one daemon runs.
# Nerd-glyph surfaces: the bar wears the desktop profile's Propo face
# as a file (DejaVu Sans has no Nerd glyphs, so a DejaVu bar face left
# every module icon a tofu box), while foot's FiraCode Nerd Font and
# the greeter session resolve through fontconfig: both Nerd faces ride
# fonts.packages in the template and the mirror, and the guest proves
# the family listings plus the bar's font file.
for _side, _text in (("target configuration.nix", config), ("mirror", mirror)):
    check("DroidSansMNerdFontPropo-Regular.otf" in _text, f"{_side} lost the Propo bar face (DejaVu tofus the icons)")
    check("nerd-fonts.droid-sans-mono" in _text, f"{_side} lost the bar-face font package")
    check("nerd-fonts.fira-code" in _text, f"{_side} lost the foot font package")
    check("fonts.packages" in _text, f"{_side} lost fonts.packages (foot/greeter resolve through fontconfig)")
    check("DejaVuSans.ttf" not in _text, f"{_side} still names a DejaVu bar face (tofu)")
check("DejaVuSans.ttf" not in live, "live session still hand-sets a DejaVu bar face (the profile themes the Propo)")
# The live session is a complete desktop through the nixos user's
# home-manager half (binds including the launcher, the themed launcher
# script, the look's wallpaper): without it the launcher binary sat on
# PATH with no bind, and the bar was a hand-rolled minimal one. The
# flake wires the home modules for the live user; live.nix wears the
# look's full bar layout (window title, launcher buttons, power popup)
# plus the live-only Welcome button, with both Nerd faces and dconf
# for the activation.
check("home-manager.users.nixos.programs.scoot" in live, "live session lost the nixos home-manager profile (launcher binds come from it)")
check('left = example.left ++ [ "welcome" ]' in live, "live session lost the look bar layout plus Welcome (unstyled bar)")
check("button.terminal" in live and "button.browser" in live, "live session lost the bar launcher buttons (no terminal/browser from the bar)")
check('"popup"' in live, "live session lost the bar power popup (no way out of a stuck state)")
check("fonts.packages" in live, "live session lost fonts.packages (foot's Nerd face falls back)")
check("programs.dconf.enable = true" in live, "live session lost programs.dconf.enable (home-manager activation fails)")
check("settings.autostart.commands" in live, "live session lost the home-manager welcome autostart")
# The look's dark-mode signal rides home-manager's dconf module, which
# needs the system's dconf service: without it the home-manager unit
# fails with no session bus (boot and `nh os switch` alike), the user
# config never links (no wallpaper), and the switch fails.
for _side, _text in (("target configuration.nix", config), ("mirror", mirror)):
    check("programs.dconf.enable = true" in _text, f"{_side} lost programs.dconf.enable (home-manager dconf activation fails)")
check("  scootBarLayout =\n" in config, "template lost the shared bar-layout binding")
check("scootBarLayout config.programs.scoot.look" in patch, "patch HM stanza lost the shared bar-layout read")
check("scootBarLayout config.programs.scoot.look" in config, "template system bar lost the shared bar-layout read")
check("systemd.enable = false" in patch, "patch HM stanza lost the home-unit off switch")
check(mirror.count("settings = afterglowBar;") == 2, "mirror lost the shared afterglow bar binding (system + user)")
check("systemd.enable = false" in mirror, "mirror lost the home-unit off switch")

# Mirror identity must equal the test's canonical render identity.
check('networking.hostName = "scoot"' in mirror, "mirror lost hostname scoot (test renders scoot)")
check('time.timeZone = "UTC"' in mirror, "mirror lost timeZone UTC (test renders UTC)")
check('users.users.scoot' in mirror, "mirror lost user scoot (test installs scoot)")
check('description = "scoot"' in mirror, "mirror lost description scoot (test renders fullname scoot)")

# Themed installed greeter: scoot's own greeter wiring themes ReGreet
# from the look (the wallpaper as backdrop, the dark setting, the look's
# regreet.css, its sans); the template and the mirror add only a GTK
# theme on the look's polarity and the cover fit. Setting the backdrop,
# the dark signal or the CSS here would shadow that wiring with values
# that drift from the look (the v0.8.0 bump failed on exactly that).
for _side, _text in (("target configuration.nix", config), ("mirror", mirror)):
    check("services.displayManager.regreet" in _text, f"{_side} lost the ReGreet theme block")
    check("Adwaita-dark" in _text, f"{_side} lost the dark GTK theme")
    check("gnome-themes-extra" in _text, f"{_side} lost the theme package (must be a theme, no daemons)")
    check(".polarity" in _text, f"{_side} lost the GTK theme's polarity read from the look manifest")
    check('settings.background.fit = "Cover"' in _text, f"{_side} lost the cover fit")
    for _shadow in ("programs.scoot.greeter.background", "extraCss", "application_prefer_dark_theme"):
        check(_shadow not in _text, f"{_side} sets {_shadow}, shadowing scoot's look-driven greeter")
check('"/looks/${look}/look.toml"' in config, "template GTK theme must read the look manifest from the scoot tree")
check('"/looks/afterglow/look.toml"' in mirror, "mirror GTK theme must read the afterglow manifest from the scoot tree")
import os as _os
# The repo root arrives as an explicit argv (a store path in the
# sandbox, a checkout path locally): the other argv are all store
# files there, so no dirname walk can reach it.
_repo_root = repo_path
_root_flake = open(_os.path.join(_repo_root, "flake.nix")).read()
check(f"scoot-sh/scoot/{SCOOT_REF}" in _root_flake, "flake.nix lost the pinned scoot release tag")
check("specialArgs" in _root_flake and "inherit scoot" in _root_flake, "flake.nix lost the mirror's scoot specialArg (greeter wallpaper)")
check("home-manager.users.nixos" in _root_flake, "flake.nix lost the live user's home-manager imports (no launcher binds on live)")
# The installer must open from the live session: bare `sudo calamares`
# and `pkexec calamares` abort (Qt falls back to xcb without the
# Wayland session env; no X server on live media), so the overlay
# passes the session display through pkexec explicitly (the welcome
# page teaches `sudo -E`; gated below). Proved live on HVF/aarch64.
check("WAYLAND_DISPLAY=$WAYLAND_DISPLAY" in _root_flake and "XDG_RUNTIME_DIR=$XDG_RUNTIME_DIR" in _root_flake, "flake.nix lost the installer icon's Wayland env passthrough")
check("--replace-fail" in _root_flake and 'pkexec calamares' in _root_flake, "flake.nix lost the exactly-once desktop Exec rewrite")

# Every local <img src> in the welcome page must resolve inside the
# shipped directory: either a file beside the page in iso/welcome/ or
# a name the live.nix directory derivation produces (e.g. the
# converted hero). Otherwise Firefox shows alt text in a box.
import re as _re
_welcome_page = open(_os.path.join(_repo_root, "iso/welcome/index.html")).read()
_welcome_srcs = [s for s in _re.findall(r'<img[^>]+src="([^"]+)"', _welcome_page) if "://" not in s]
check(_welcome_srcs, "welcome page has no local <img src> to pin (the hero must be in the shipped dir)")
for _src in _welcome_srcs:
    _beside = _os.path.isfile(_os.path.join(_repo_root, "iso/welcome", _src))
    check(_beside or _src in live, f"welcome <img src={_src}> resolves neither beside the page nor in the live derivation")
_welcome_fonts = [u for u in _re.findall(r'url\(["\']?([^"\')]+)["\']?\)', _welcome_page) if "://" not in u and not u.startswith("data:")]
check(_welcome_fonts, "welcome page has no local font url() to pin (the display face must be self-hosted)")
for _src in _welcome_fonts:
    _beside = _os.path.isfile(_os.path.join(_repo_root, "iso/welcome", _src))
    check(_beside or _src in live, f"welcome url({_src}) resolves neither beside the page nor in the live derivation")
# scoot.sh brand tokens: true black ground, white type, the ginger
# accent, League Spartan display type, no card shadows or gradients.
for _token in ("#000000", "#FFFFFF", "#CB6F34", "League Spartan"):
    check(_token in _welcome_page, f"welcome page lost the brand token {_token}")
check("hero-cat-960.jpg" in _welcome_page, "welcome page lost the cat hero art")
check("box-shadow" not in _welcome_page and "linear-gradient" not in _welcome_page,
      "welcome page uses shadows or gradients (the brand is flat)")
# The welcome window is the live session's key help: it must name the
# launcher key beside the terminal key, or a user with no terminal
# cannot discover it.
check("<kbd>d</kbd>" in _welcome_page, "welcome page lost the launcher key (Super+d)")
# The terminal install path must preserve the session environment
# (bare `sudo calamares` aborts: Qt falls back to xcb without the
# Wayland display, and live media has no X server).
check("sudo -E calamares" in _welcome_page, "welcome page lost the env-preserving installer command")
check("sudo calamares" not in _welcome_page.replace("sudo -E calamares", ""), "welcome page teaches bare sudo calamares (aborts on live media)")

# Live session seeds the welcome browser's profile (Firefox's
# default-profile auto-creation fails on live media: "Profile Missing").
check(".mozilla/firefox/welcome.default" in live, "live session lost the seeded firefox profile dir")
check("profiles.ini" in live and "installs.ini" in live, "live session lost the seeded profile registry")
check("browser.aboutwelcome.enabled" in live, "live session lost the first-run suppression")
check("scoot-firefox.log" in live, "live session lost the firefox stderr capture")
check("chown -R nixos:users /home/nixos" in live, "live session lost the recursive home chown")

# The welcome page ships as a DIRECTORY (Firefox opens
# file:///etc/scoot-welcome/index.html, so relative <img src> resolves
# beside it). A lone-file etc entry strands the image in the store with
# nothing beside the page: the hero rendered as alt text.
check('environment.etc."scoot-welcome".source' in live, "live session lost the welcome directory derivation")
check('"scoot-welcome/index.html".source' not in live, "live session still ships the lone-file welcome page (image 404s)")
# scoot.sh brand, offline: the cat hero art and the self-hosted
# wordmark face ride beside the page (no CDN, no Google Fonts), and
# the build-time check covers the font url() as well as <img src>.
check("hero-cat-960.jpg" in live, "live session lost the scoot.sh cat hero art")
check("league-spartan-latin-900.woff2" in live, "live session lost the self-hosted display font")
check("moonrise.jpg" not in live, "live session still converts the wallpaper hero (the cat replaced it)")
check("imagemagick" not in live, "live session still carries imagemagick (nothing converts images anymore)")
check("not shipped beside index.html" in live, "live session lost the build-time asset resolution check")
check("url(" in live, "live session lost the font url() resolution check")

# No debug scaffolding ships: no guest password, no openssh on the
# live image, no sshpass anywhere near the test.
check("debug123" not in live and "debug123" not in qemu, "debug password leaked in")
check("sshpass" not in qemu, "sshpass leaked into the test")
check("services.openssh" not in live, "live session must not enable openssh (was debug scaffolding)")

# QEMU test installs the canonical config only (else the shipped
# closure would not match): user/host/timezone pinned to the mirror.
check("python3 - '$TEST_USER' 'scoot' 'scoot' 'UTC' 'en_US.UTF-8' '25.11'" in qemu, "qemu-test lost the canonical render identity (must match the mirror)")
check('--target-hardware) TARGET_HARDWARE="$2"' in qemu, "qemu-test lost the --target-hardware arg")
check("[ -n \"$TARGET_HARDWARE\" ]" in qemu, "qemu-test lost the --target-hardware required-arg gate")
check("nixos-generate-config --root" not in qemu, "qemu-test must not run nixos-generate-config (non-deterministic hardware breaks the closure match)")
check("hardware-configuration.nix', 'w').write(hardware)" in qemu, "qemu-test lost the static-hardware write")
check("HW_CONTENT=$(cat \"$TARGET_HARDWARE\")" in qemu, "qemu-test lost the host-side hardware read")
check("mkdir -p /mnt/boot" in qemu, "qemu-test lost the /mnt/boot mkdir (the ESP mount needs it)")
check("nix copy --to /mnt" in qemu, "qemu-test lost the closure pre-copy")
check("nix flake archive --to /mnt" in qemu, "qemu-test lost the flake archive (inputs must reach the empty target store)")
check("--no-check-sigs" in qemu, "qemu-test lost --no-check-sigs (ISO paths carry no signatures)")
check("--no-channel-copy" in qemu, "qemu-test lost --no-channel-copy")
check('QEMU_BIN="${QEMU_BIN:-qemu-system-x86_64}"' in qemu, "qemu-test lost the QEMU_BIN override (aarch64 runs)")
check('QEMU_MACHINE="${QEMU_MACHINE:-q35,accel=kvm:tcg}"' in qemu, "qemu-test lost the QEMU_MACHINE override")
check('QEMU_MEM="${QEMU_MEM:-4G}"' in qemu, "qemu-test lost the QEMU_MEM override")

# Real ReGreet login over the absolute pointer (hard, not best effort):
# the tablet device, the Login click that reveals the password field,
# the session proof, and the logged-in session's bar/wallpaper checks.
check("usb-tablet" in qemu, "qemu-test lost the usb-tablet (ReGreet needs a pointer)")
check("usb-kbd" in qemu, "qemu-test lost the usb-kbd (virt has no PS/2: password typing lands nowhere)")
check("input-send-event" in qemu, "qemu-test lost the QMP absolute-click login drive")
check("LOGIN-OK" in qemu, "qemu-test lost the hard login proof")
check("LOGIN-FAIL" in qemu, "qemu-test lost the login-failure exit (login must be hard, not best effort)")
check("--headless" not in qemu, "qemu-test still runs a headless stand-in instead of the real logged-in session")
check("BAR-SPACE-OK" in qemu, "qemu-test lost the bar-reserves-space proof (usable vs rect)")
check("BAR-PROC-OK" in qemu and "BG-PROC-OK" in qemu, "qemu-test lost the resident bar/wallpaper proof")
check("SCREENSHOT-OK" in qemu, "qemu-test lost the guest-side screenshot proof")

# Live-desktop proofs (phase 1b2): the welcome window alone could never
# catch an unstyled bar, an unbound launcher or an unopenable
# terminal. The bar layout, the keymap binds and a real terminal spawn
# are hard gates, plus a screendump past the welcome window.
check("LIVE-BAR-CONTENT-OK" in qemu, "qemu-test lost the live-bar content proof")
check("LIVE-BIND-LAUNCHER-OK" in qemu and "LIVE-BIND-TERMINAL-OK" in qemu, "qemu-test lost the live keymap proof")
check("LIVE-TERMINAL-SPAWN-OK" in qemu, "qemu-test lost the live terminal-spawn proof")
check("live-desktop.ppm" in qemu, "qemu-test lost the live-desktop screendump (beyond the welcome window)")

# Complete PNG fetch: small chunks until the first missing piece, then
# an exact byte-count match against the guest. The old loop broke on a
# ~100K base64-size guess and shipped 102,400-byte truncations (worse,
# its reassembly decoded the raw concatenation, which stops at the
# first chunk's base64 padding: one chunk, always).
check("split -b 32768" in qemu, "qemu-test lost the small screenshot chunks (large payloads truncate)")
check("piece per line" in qemu, "qemu-test lost the per-line piece decode (concatenated padding truncates)")
check("truncated fetch" in qemu, "qemu-test lost the exact byte-count fetch gate")
check("PNG-FETCH-WARN" not in qemu, "qemu-test still tolerates a truncated screenshot fetch")

# Network modes, installer-equivalent: the probe runs before
# partitioning, offline installs pre-flight the closure, and the tweak
# proves both halves (refusal offline, success online).
check("SCOOT-NETMODE" in qemu, "qemu-test lost the network-mode probe marker")
check("nix-cache-info" in qemu, "qemu-test lost the substituter probe")
check("TWEAK-DIFFERS-OK" in qemu, "qemu-test lost the tweak-changes-closure guard")
check("ISO-shipped reference" in qemu, "tweak comment must avoid single quotes (it rides a single-quoted argv word)")
check("CLOSURE-PREFLIGHT-OK" in qemu, "qemu-test lost the canonical pre-flight pass")
check("OFFLINE-CLOSURE-INCOMPLETE" in qemu, "qemu-test lost the offline-refusal message")
check("connect to the network" in qemu.lower() or "Connect to the network" in qemu, "qemu-test lost the connect-to-the-network remedy")
check("TWEAK-OFFLINE-REFUSAL-OK" in qemu, "qemu-test lost the before-partitioning refusal proof")
check("DISK-UNTOUCHED-OK" in qemu, "qemu-test lost the disk-untouched proof")
check("TWEAK-ONLINE-LOGIN-OK" in qemu, "qemu-test lost the network-up tweak success proof")
check("TWEAK-FROM-NETWORK-OK" in qemu, "qemu-test lost the tweak-delta-came-over-the-network proof")
check("QEMU_TEST_ONLINE_TWEAK" in qemu, "qemu-test lost the online-tweak skip knob")
# Quoting discipline: guest code inside host double-quoted
# guest_exec "..." must escape every double quote (a bare one ends
# the host string and the guest receives mangled text). All three
# netmode probes therefore spell their python with escaped quotes.
check(qemu.count('mode = \\"offline\\"') == 4, "netmode probes lost their escaped quotes (bare quotes break the guest script)")
# Every install partitions its disk (offline canonical, online canonical
# and the tweak): three sgdisk wipes. A dropped partition step silently
# installs into the live tmpfs until it fills.
check(qemu.count("sgdisk -Z /dev/vda") == 3, "qemu-test partition count wrong (offline, online and tweak partitions)")
check("range(2700)" in qemu, "qemu-test lost the 90-minute guest-exec ceiling (HVF installs outlast 30 minutes)")
check("echo PARTITION-OK" in qemu, "qemu-test lost the canonical PARTITION-OK")
check("echo TWEAK-PARTITION-OK" in qemu, "qemu-test lost the tweak TWEAK-PARTITION-OK")
check("TOOLS-UP" in qemu, "qemu-test lost the fresh-boot tool-readiness wait (partition raced activation)")
# Phase 4 must boot the ISO, not the now-bootable installed disk: the
# disk is unbooted first (its proofs are saved), and the ISO boot is
# asserted before anything is touched.
check("DISK-UNBOOTED-OK" in qemu, "qemu-test lost the verified disk zap (firmware may prefer the disk over the ISO)")
check("UNBOOT-VERIFY-FAIL" in qemu, "qemu-test lost the zap verification (a silent no-op must fail loudly)")
check("OVMF_VARS_4.fd" in qemu, "qemu-test lost the fresh vars file for the phase-4 ISO boot")
check("ISO-BOOT-OK" in qemu, "qemu-test lost the ISO-boot assertion")
# KVM can lag cage (procs up, framebuffer blank): phase 4b polls the
# frame itself for content before clicking, and dumps diagnostics on
# a login failure instead of exiting silent.
check("TWEAK-DISPLAY-READY" in qemu, "qemu-test lost the greeter-display readiness poll")
check("tweak-login-failure.ppm" in qemu, "qemu-test lost the tweak failure diagnostics")
# Installed bar content: the example layout, not the clock-only
# default, minus the live-only Welcome button.
check("BAR-CONTENT-OK" in qemu, "qemu-test lost the installed-bar content proof")
check("/etc/scootbar/bar.toml" in qemu, "qemu-test lost the installed bar.toml read")
check("BAR-NO-WELCOME-OK" in qemu, "qemu-test lost the no-live-Welcome-button proof")
# Nerd-glyph proof: fontconfig lists both Nerd families on the
# installed system, and the bar's font file exists.
check("BAR-FONT-FAMILY-OK" in qemu, "qemu-test lost the bar font-family proof (fc-list)")
check("BAR-FONT-FILE-OK" in qemu, "qemu-test lost the bar font-file proof")
check("FOOT-FONT-FAMILY-OK" in qemu, "qemu-test lost the foot font-family proof (fc-list)")
# Phase 3b/3c checks are hard gates: each has a FAIL branch that sets
# fail=1, and the blocks exit $fail. (`set -e` with `cmd && echo OK`
# could never fail: set -e exempts AND-lists.)
for _marker in ("SOCKET", "MSG-VERSION", "MSG-OUTPUTS", "MSG-WINDOWS", "HM-UNIT", "BAR-CONTENT", "BAR-NO-WELCOME",
                "BAR-FONT-FAMILY", "BAR-FONT-FILE", "FOOT-FONT-FAMILY", "BAR-PROC", "BAR-UNIT", "BG-PROC", "SCREENSHOT",
                "SYMLINK", "LOCK", "TWEAK-FROM-NETWORK",
                "LIVE-BAR-CONTENT", "LIVE-BAR-FONT", "LIVE-BAR-PROC", "LIVE-LAUNCHER-BIN", "LIVE-TERMINAL-BIN",
                "LIVE-BINDS", "LIVE-BIND-LAUNCHER", "LIVE-BIND-TERMINAL", "LIVE-TERMINAL-SPAWN"):
    check(f"{_marker}-FAIL" in qemu, f"qemu-test {_marker} check has no FAIL branch (print-only gates can never fail)")
check(qemu.count("exit $fail") >= 3, "qemu-test 3b/3c blocks must exit $fail")
check("pgrep -c -u 1000 -x scootbar" in qemu, "qemu-test must COUNT bar daemons (exactly one), not just find one")
check("is-active home-manager-" in qemu, "qemu-test lost the home-manager activation gate")
check("|| rc=\\$?" in qemu, "qemu-test install blocks must capture rc (set -e would drop the log tail)")
# One GPU: q35 adds a std VGA beside virtio-gpu otherwise, and the
# greeter (cage -m last) lights the output screendump does not read.
check("-vga none -device virtio-gpu-pci" in qemu, "qemu-test lost -vga none (the screendump reads a dark std-VGA console)")

# Docker one-command build: image pinned by digest (never :latest),
# check mode for fast plumbing validation, caller-owned output. The
# digest follows the EFFECTIVE platform (ISO_PLATFORM when set, else
# native): an arm64 digest under --platform linux/amd64 fails with a
# platform mismatch instead of emulating.
check('DIGEST_AMD64="sha256:' in docker and 'DIGEST_ARM64="sha256:' in docker, "docker script lost the per-arch digest pins")
check("nixos/nix@$DIGEST" in docker, "docker script lost the digest-pinned image ref")
check(":latest" not in docker, "docker script must not use :latest")
check("--check" in docker, "docker script lost check mode")
check("CALLER_UID" in docker, "docker script lost the caller-ownership handoff")
check("linux/amd64" in docker and "linux/arm64" in docker, "docker script lost the effective-platform digest map")
check("NATIVE_DIGEST" in docker, "docker script lost the native-arch digest fallback")
# Emulated (foreign-platform) builds cannot load Nix's seccomp filter
# (Rosetta: "unable to load seccomp BPF program"); native keeps it.
check("--option filter-syscalls false" in docker and "FOREIGN" in docker, "docker script lost filter-syscalls off for emulated builds")

# No size trims anywhere: both ISO variants match the stock NixOS
# graphical installer's hardware and feature support (speech synthesis
# on the installed template, its mirror and the live image alike; the
# full firmware package; the profile's squashfs compression). CI reports the
# online ISO's size and gates nothing.
for _side, _text in (("target configuration.nix", config), ("mirror", mirror), ("live.nix", live)):
    check("services.speechd" not in _text, f"{_side} touches services.speechd (no trims: stock parity in every variant)")
check("squashfsCompression" not in live, "live.nix overrides the squashfs compression (no trims)")
check("linux-firmware" not in live, "live.nix overrides linux-firmware (no trims)")

# The two variants differ only by the reference target's closure and
# flake input sources, and only the offline one ships them.
check("shipTargetClosure" in live and "lib.optionals shipTargetClosure" in live, "live.nix must gate the target closure on shipTargetClosure")
check("liveSystem system false" in _root_flake and "liveSystem system true" in _root_flake, "flake.nix must define both live variants")
check(re.search(r"^\s+iso = live\.config\.system\.build\.isoImage;", _root_flake, re.M) is not None, "packages.iso must be the online (default) ISO")
check("iso-offline" in _root_flake and "scoot-live-offline-" in _root_flake, "flake.nix lost the iso-offline output")
check("default = live.config.system.build.isoImage;" in _root_flake, "packages.default must be the online ISO")
check("image.baseName" in live, "live.nix lost the offline file-name override (the two ISOs must not share a name)")

# Docker script: --offline selects the offline attribute, an explicit
# ISO_ATTR wins, and unknown arguments are refused.
check("--offline) OFFLINE=1" in docker and "DEFAULT_ATTR=iso-offline" in docker, "docker script lost --offline")
check('ATTR="${ISO_ATTR:-$DEFAULT_ATTR}"' in docker, "docker script: an explicit ISO_ATTR must win over --offline")
check("unknown argument" in docker, "docker script must refuse unknown arguments")

# The online mode proves the split: the toplevel is absent from the live
# store before the install, the probe says online, the install lands.
for _marker in ("ONLINE-NETMODE-OK", "TOPLEVEL-NOT-ON-ISO-OK", "SLIM-FAIL", "INSTALLED-TOPLEVEL-MISSING"):
    check(_marker in qemu, f"qemu-test online mode lost {_marker}")
check('"$MODE" = online' in qemu and '"$MODE" = live' in qemu and '"$MODE" = offline' in qemu, "qemu-test lost one of its three modes")

# CI topology. Nothing is published: there is no release job and no
# size gate. build-iso builds the online ISO, build-iso-offline the
# offline one (each command exactly once), and each boot-tests its own
# bytes: qemu-test installs the offline ISO with the network cut,
# qemu-test-online installs the online ISO with the network up.
def _job(name):
    m = re.search(r"^  " + re.escape(name) + r":\n(.*?)(?=^  [a-z][a-z0-9-]*:\n|\Z)", ci, re.M | re.S)
    return m.group(1) if m else ""

check(len(re.findall(r"nix build \.#packages\.x86_64-linux\.iso(?![-\w])", ci)) == 1, "exactly one job (build-iso) may build the online ISO")
check(len(re.findall(r"nix build \.#packages\.x86_64-linux\.iso-offline(?![-\w])", ci)) == 1, "exactly one job (build-iso-offline) may build the offline ISO")
check("nix build .#packages.x86_64-linux.iso-offline" in _job("build-iso-offline"), "build-iso-offline must build the offline ISO")
check("needs: [build-iso-offline, kvm-probe]" in _job("qemu-test"), "qemu-test (the offline install) must need [build-iso-offline, kvm-probe]")
check("--mode online" in _job("qemu-test-online") and "needs: [build-iso, kvm-probe]" in _job("qemu-test-online"), "qemu-test-online must run the online mode on build-iso's artifact")
check(not re.search(r"^  release:", ci, re.M), "ci.yml must not have a release job (no ISO is distributed)")
check("gh release" not in ci and "2147483648" not in ci and "2800000000" not in ci, "ci.yml must not publish or size-gate an ISO")
check("retention-days: 1\n" in _job("build-iso-offline") and "retention-days: 1\n" in _job("build-iso"), "ISO artifacts (test input only) must have 1-day retention")

if failures:
    print("patch-consistency FAILED:")
    for failure in failures:
        print(f"  - {failure}")
    sys.exit(1)
print("patch-consistency OK")
