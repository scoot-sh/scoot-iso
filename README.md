# scoot-iso

A NixOS live + installer ISO with the scoot desktop: boot the USB stick
and you are in a full scoot session; run the installer and the target
gets the scoot desktop profile with the scootgreet login screen.

> Screenshots (QEMU screendumps taken by `scripts/qemu-test.sh` in CI,
> never hand captures):
>
> ![The live session: the welcome window, with the scoot cat over the headline](docs/screenshots/live-session.png)
> ![The installed desktop after a real login, captured before scoot v0.8.0: the moonrise wallpaper and bar layout, with icons](docs/screenshots/installed-desktop.png)
>
> These were captured before scoot v0.8.0 retired moonrise and
> ginger-night; the ISO now boots and installs the afterglow look. The
> live session opens the welcome window; the installed bar wears each
> look's own example layout.

## Two ISOs

| | Online (`iso`, the default) | Offline (`iso-offline`) |
|---|---|---|
| What it is | The live session and the installer | The same, plus the reference target system's store paths and flake inputs |
| Install | Needs the network | The canonical system installs with the network cut; any other install needs the network, like the online ISO |
| Size, x86_64 | 2,729,345,024 bytes (2.54 GiB) | 3,134,275,584 bytes (2.92 GiB) |
| Size, aarch64 | 2,729,836,544 bytes (2.54 GiB) | 3,130,519,552 bytes (2.92 GiB) |

Both carry the same hardware support and features as the stock NixOS
graphical installer: the full `linux-firmware` package, speech synthesis
(`services.speechd`, on the live image and on every installed system),
all locales and the stock squashfs compression. Nothing is trimmed from
either. The offline ISO differs only by the extra store paths described
under [The offline ISO](#the-offline-iso).

## Build the online ISO

No ISO is distributed yet: you build it. With Nix:

```sh
nix build github:scoot-sh/scoot-iso#iso
```

That builds for your Nix system (`x86_64-linux` or `aarch64-linux`;
pick `.iso.x86_64-linux` / `.iso.aarch64-linux` explicitly). The same
system is also available as a flake output for `nixos-rebuild`:

```sh
nixos-rebuild build-image --image-variant iso-installer \
  --flake github:scoot-sh/scoot-iso#scoot-live-x86_64-linux
```

Without Nix, the same build runs in Docker (pinned official
`nixos/nix` image, scoot Cachix plus cache.nixos.org so most of it
downloads); the `.iso` lands in `./scoot-iso-out/` owned by you:

```sh
scripts/build-iso-docker.sh
```

Natively each arch builds its own ISO. For the x86_64 ISO on an
Apple Silicon Mac, set `ISO_PLATFORM=linux/amd64`: Docker runs the
image under emulation (Rosetta), and the script turns off Nix's build
syscall filter (`filter-syscalls`), which emulation cannot load. Expect
it to be much slower than a native build. The script prints elapsed
time and the output listing; `scripts/build-iso-docker.sh --check` runs
`nix flake check` in the image instead (fast plumbing validation).
About 20 GB free and some 30 minutes natively on a warm cache. CI's x86_64 `build-iso` job (build plus artifact upload) took 36 minutes in run 40793122078.

Apple Silicon Macs need the Asahi installer, not this ISO: bare-metal
Apple Silicon boots only through Apple's bootloader chain, which a
generic ISO cannot provide.

## The offline ISO

Build it with the same script and `--offline`:

```sh
scripts/build-iso-docker.sh --offline
```

or with Nix:

```sh
nix build github:scoot-sh/scoot-iso#iso-offline
```

It is the online ISO plus the store paths of one fixed reference system
and the sources of its flake inputs, so that system installs with the
network cut. Its file name starts `nixos-scoot-offline-`, so it never
overwrites an online ISO in the same output directory.
A build needs about 2 GB more disk than the online ISO (about 1.1 GiB of extra store
paths, and an ISO about 0.4 GB larger) and takes about as long. CI's x86_64 `build-iso-offline` job
took 29 minutes in run 40793122078, and the runner's used disk went from 40 GB to 54 GB (of 145 GB).

What the extra store paths buy:

- The reference system (user and host `scoot`, UTC, `en_US.UTF-8`,
  afterglow, the home-folder layout, the QEMU test's virtio hardware)
  installs with no network at all. That is what `scripts/qemu-test.sh
  --mode offline` drives.
- Every other install, which is every install on real hardware (see
  below), still needs the network. The extra paths only save the
  download of what they cover.

It is a way to run the QEMU test and to carry the reference system
around, not a way to install a machine offline.

## Flashing to USB

```sh
# Replace /dev/sdX with the stick (check with lsblk first; this erases it).
sudo dd if=$(echo result-iso/iso/*.iso) of=/dev/sdX bs=4M status=progress oflag=sync
```

Or with a GUI writer (GNOME Disks, balenaEtcher): pick the `.iso` file.
Boot the stick in UEFI mode.

## What you get on the live session

- A scoot session straight after boot (no login prompt): full desktop
  profile (`programs.scoot.desktop.enable = true`) with the
  **afterglow** look (scoot's default: ESO's artist's impression of
  Proxima b as the wallpaper, dark cards, a gold accent), the scootbar status bar (the
  look's example layout, themed by the look, plus live-only Welcome,
  terminal, browser and power buttons), and Firefox.
- A welcome window on first login: what scoot is, the essential keys,
  Install/Try pointers and doc links, in scoot.sh's own style (the
  scoot cat on black, ginger links). On the live session it reopens
  anytime from the **Welcome to scoot** launcher or the bar's
  **Welcome** button. (It is a styled local page,
  `file:///etc/scoot-welcome/index.html`, opened in Firefox: no new
  binaries, its art and font shipped beside it, and links that just
  work.) The installed system does not ship the page or the
  button — after installing, the same guides live at
  <https://www.scoot.sh/>.
- Calamares, with two **scoot** entries in the Desktop list, one per
  look the pinned scoot ships (afterglow and linen),
  **scoot (afterglow)** selected by default.
- Autologin here is live-media-only (standard for installer ISOs). The
  installed system never autologins. The live session also never locks
  or blanks the screen (the profile's idle policy is switched back off
  for live media only: an install outlasts every idle timeout, and a
  locked live session would stall Calamares mid-write); the installed
  system keeps the profile default — dim at 2 minutes, lock at 4,
  screens off at 5.

## Installing needs the network

Connect to the network (a cable, or Wi-Fi with `nmtui` in a terminal)
before you start the installer. Calamares checks for it on its first
page and will not go past that page without it. This holds for the
**Install** icon and for `sudo -E calamares` alike.

The install uses the normal substituters (cache.nixos.org plus the
scoot Cachix the installed config trusts), so real hardware, whose kernel modules,
filesystems and config differ from anything the ISO could ship,
installs like any other NixOS. The ISO's store still helps:
`nixos-install` also substitutes from the live system's store, so every
path the live system shares with your installed system is copied locally
instead of downloaded, and the rest comes over the network. Both ISOs
carry the installed system's login and lock screens, so the installer
does not have to fetch or compile them. (The offline
ISO also holds the reference system's paths, which helps only an install
that matches it.)

An offline install is not something the graphical installer can do,
on either ISO.
Every graphical install writes its own `hardware-configuration.nix`
(your disks by UUID, your modules) plus your user name, host name,
timezone and locale, so its system never matches the one closure the
offline ISO ships, and the missing paths have to come from the network.

If the network drops after the first page, the install stops short of
installing the system. The installer checks the network again just
before `nixos-install` and, still offline, refuses with **"scoot install
needs the network"**, naming the store paths it would need. By then it
has already:

- partitioned and formatted the target as you chose on the Partitions
  page, and mounted it;
- written the generated config (`nixos-generate-config`) and the scoot
  flake, with its first git commit, to `~/nixos-config` or `/etc/nixos`.

Nothing is in the target's Nix store and no bootloader is installed,
so the disk does not boot. Reconnect and run the installer again from
the start.

## What the installer writes

Picking scoot writes a flake to the target (source of truth: `iso/target/`
in this repo), then builds the first system from it with
`nixos-install --flake <config-dir>#scoot` (no input overrides,
`--no-write-lock-file`, `--no-channel-copy`):

- `flake.nix`: inputs nixpkgs, scoot and home-manager pinned to the
  exact revs the ISO was built from, exposing
  `nixosConfigurations.scoot`.
- `flake.lock`: the same pins resolved to real upstream (`github:`)
  inputs — never the installer's `path:` overrides — so the installed
  system is a normal maintainable flake afterwards.
- `configuration.nix`: imports scoot's NixOS modules
  (`nixosModules.scoot`, `nixosModules.scootbar`) and home-manager
  (`nixosModules.home-manager`), enables the desktop profile with the
  chosen look, the session entry, the scootgreet login screen
  (`programs.scoot.greeter`: greetd running scootgreet under cage,
  wearing the chosen look too: its wallpaper behind the login card,
  its colors and its font), the
  scootbar (the look's own example bar layout from the pinned scoot,
  with a Nerd Font face for its icons), `programs.nh` pointed at the
  flake itself, and the scoot
  Cachix substituter (so the install pulls binaries instead of
  compiling), plus the per-user desktop profile for the account created
  during install.
- `hardware-configuration.nix`: generated on the target as usual.

Where the flake lives is a choice on the installer's Config-location
page (a second packagechooser page carried by the same patch):

- **In my home folder (recommended, default):**
  `~/nixos-config`, owned by you, a git repo with a first commit;
  `/etc/nixos` is a symlink to it, so `sudo nixos-rebuild switch` and
  every `/etc/nixos`-assuming guide still work. Edit as yourself and
  rebuild with `nh os switch` (or
  `nixos-rebuild switch --flake ~/nixos-config#scoot`).
- **System-wide in /etc/nixos:** the classic root-owned layout (also a
  git repo with a first commit, no symlink,
  `programs.nh.flake = "/etc/nixos"`). Edit with sudo and rebuild with
  `sudo nixos-rebuild switch` (or `nh os switch`).

```nix
# ~/nixos-config/configuration.nix, after installing:
programs.scoot.look = "linen";
# ... and the home-manager user half in the same file, then:
# nh os switch
```

After install, with network,
`nixos-rebuild switch --flake /etc/nixos#scoot` manages the system
normally (the symlink resolves it to your home copy).

The Calamares changes are a patch carried in this repo
(`nix/calamares-patch.py`, applied to
`calamares-nixos-extensions` by overlay at ISO build time) — never
upstream. Anchors are asserted exactly-once, so a nixpkgs re-pin that
changes upstream files fails the build loudly instead of silently
dropping scoot.

## How to pick another look

The live session and the installer default both wear `afterglow`,
scoot's default look. The installer offers every look the pinned scoot
ships: `afterglow` and `linen` (the light look), each with its own
wallpaper. In the Calamares Desktop list each look is its own
**scoot** entry, so the choice happens at install time; afterglow is
pre-selected.

On an installed system, set the look in both halves and rebuild:

```nix
# /etc/nixos/configuration.nix (system half):
programs.scoot.look = "linen";
# ... and the home-manager user half in the same file:
home-manager.users."<you>".programs.scoot.look = "linen";
# then:
nixos-rebuild switch --flake /etc/nixos#scoot
```

The bar layout and the login screen follow the look on the next
rebuild. In a config written by this installer, a look name scoot
v0.8.0 or v0.9.0 retired (moonrise, ginger-night, music-desk,
radial-burst, vinyl-sunset, hearth, nocturne, sumi, frostline,
graphite, matte-ink) evaluates to its replacement (linen for
music-desk, else afterglow) with a warning naming it.
A config written by an older installer needs more than that: see
[Upgrading a system installed before v0.8.0](#upgrading-a-system-installed-before-v080).

To build an ISO whose live session wears another look, change
`programs.scoot.look` in `nix/live.nix` (the system half and the live
user's home-manager half) and the example path `liveBar` reads. The
welcome page names the look in two places (the "wears" line and the
footer).

## The login screen

The installed system logs in through scootgreet. It opens on the
password field when the machine has one user. For a screen reader on
the login screen, add this to `configuration.nix` and rebuild:

```nix
services.orca.enable = true;
```

Then Super+Alt+S starts and stops Orca there. No screen reader is
installed unless you turn one on. The settings are listed in
[scoot's login screen guide](https://www.scoot.sh/scootgreet/screen/).

A system installed by an earlier scoot-iso has a
`services.displayManager.regreet = ...;` block and a `lookManifest`
binding in its `configuration.nix`. From scoot v0.9.0 they do nothing:
delete both.

From scoot v0.10.0 the desktop's programs are the ones rewritten in
Blood. An installed system gets them by pointing the scoot input of its
`flake.nix` at v0.10.0: its `configuration.nix` needs no change, and scoot's cache holds them, so
nothing of scoot's is compiled.

## Upgrading a system installed before v0.8.0

**Who this affects:** systems installed by a scoot-iso built on scoot
v0.7.x or earlier, once you change the `scoot.url` tag in your
`flake.nix` to v0.8.0 or later. Nothing breaks before that: the
installed flake pins the scoot tag, so `nix flake update` keeps the old
release. If you do bump the tag without the steps below, the rebuild
fails at build time (the bar's load/cpu scripts it copies are gone from
scoot), before anything switches, so your running system is untouched.

The old `configuration.nix` also sets the greeter backdrop to null,
which would leave the login screen without the look's wallpaper. In `configuration.nix` (`~/nixos-config/` or `/etc/nixos/`):

1. Delete the whole `scootBarLayouts = ...;` binding from the `let`
   block at the top. It contains the `scootbar-exec-scripts`
   derivation that copies `load.sh` and `cpu.sh`.
2. Delete the `programs.scoot.greeter.background = ...;` block (the
   `greeterWallpapers` map) and the whole
   `services.displayManager.regreet = ...;` block (the `accents` map,
   `extraCss` and `application_prefer_dark_theme`).
3. From the current
   [`iso/target/configuration.nix`](iso/target/configuration.nix),
   paste the `scootBarLayout` binding into the `let` block.
4. Change both bar settings lines (`programs.scootbar.settings` and
   `home-manager.users."<you>".programs.scootbar.settings`) to
   `scootBarLayout config.programs.scoot.look;`.
5. Set `programs.scoot.look` and
   `home-manager.users."<you>".programs.scoot.look` to a current look
   (see [How to pick another look](#how-to-pick-another-look)), then
   rebuild with `nh os switch`.

## Wallpaper credit

The looks' wallpapers (`looks/*/wallpaper*.webp` in the pinned scoot)
are third-party images, cropped and mirrored by scoot: afterglow's is
ESO/M. Kornmesser, "Artist's impression of the planet orbiting Proxima
Centauri" ([source](https://www.eso.org/public/images/eso1629a/)),
[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/);
linen's is "Purple sky" by Rodion Kutsaiev, CC0. See scoot's `NOTICE`
and each look's `credits.json`.

## ISO size

The sizes are in the table under [Two ISOs](#two-isos), measured on scoot
v0.6.10 (x86_64 from CI, aarch64 built on an aarch64 machine). CI reports
the online ISO's size in the job summary and does not gate on it. Distribution
is not available yet.

## Troubleshooting by symptom

- **The live session boots to a login prompt instead of scoot.**
  The ISO's greetd initial session failed. Switch to a VT
  (Ctrl+Alt+F2), log in as `nixos`, and read
  `journalctl -u greetd -b` plus `journalctl -u scoot-live-seed -b`.
- **The Welcome window never opened.**
  The autostart entry runs once per live boot
  (`~/.cache/scoot-iso/welcomed` marks it). Delete that flag and
  re-login, or open `file:///etc/scoot-welcome/index.html` in Firefox
  directly. If the file is missing, `scoot-live-seed` failed —
  `journalctl -u scoot-live-seed -b`.
- **The bar is missing but windows work.**
  `systemctl --user status scootbar` as `nixos` (the profile starts it
  through `graphical-session.target`). If the unit is absent, the
  `programs.scootbar` module did not enable — check the ISO revision
  matches this repo's flake inputs.
- **Calamares shows no scoot choice.**
  The overlay did not apply (the ISO was built without the patch, or
  nixpkgs was re-pinned past the asserted anchors and the build
  should have failed — report it). Verify with:
  `nix flake check github:scoot-sh/scoot-iso` (runs
  `patch-consistency`).
- **The installer will not go past its first page.**
  Its requirements list says it needs an internet connection. Connect
  (a cable, or Wi-Fi with `nmtui` in a terminal), wait a few seconds
  for the check to refresh, and continue.
- **Install refuses with "scoot install needs the network".**
  The network dropped after the first page. The target is already
  partitioned and formatted and its config written, but nothing is
  installed and it does not boot (see
  [Installing needs the network](#installing-needs-the-network)).
  Reconnect and run the installer again from the start.
- **Installed system boots to a black screen.**
  You logged in but the scoot session failed: switch to a VT,
  log in, `journalctl --user-unit scoot-session.target -b` and
  `scoot msg version` after starting a headless session. If the
  greeter itself is missing, `systemctl status greetd`.
- **`sudo nixos-rebuild switch` fails with "not owned by current user".**
  With the home-folder layout the flake belongs to you, and root
  cannot evaluate it (libgit2 ownership). Rebuild as yourself with
  `nh os switch` (recommended: `programs.nh.flake` already points at
  your copy) or `nixos-rebuild switch --use-remote-sudo --flake
  ~/nixos-config#scoot` — never plain `sudo nixos-rebuild`.
- **The installed system autologins.**
  That is a bug — the installer ignores Calamares' autologin choice
  for the scoot desktop by design (and warns that it did). Report it
  with the contents of `/etc/nixos/configuration.nix`.

## Developing

```sh
nix flake check          # patch-consistency + module eval (cheap, runs everywhere)
nix flake lock --update-input scoot   # re-pin scoot (then re-verify the look list + anchors)
```

### The QEMU test

`scripts/qemu-test.sh` boots an ISO in QEMU, installs, boots the
installed disk, logs in through scootgreet and checks the session. CI runs
it on every PR (x86_64, KVM). It is a maintainer tool, not a way to
install a machine. `--mode` picks what it proves:

| Mode | ISO | What runs |
|---|---|---|
| `offline` (default, CI job `qemu-test`) | `iso-offline` | Live session checks, the offline pre-flight refusal for non-canonical hardware, the canonical install with the network cut, the login and session checks, offline rebuilds on the installed system, then the same hardware tweak installed with the network up |
| `online` (CI job `qemu-test-online`) | `iso` | Live session checks, a check that the reference system is not on the ISO, the canonical install with the network up (everything downloaded), then the login and session checks |
| `live` | either | Boot to the live session and its checks only; no disk is touched |

The offline install works only because it installs one fixed
**canonical** system: user and host `scoot`,
UTC, `en_US.UTF-8`, afterglow, the home-folder layout, and the static
QEMU hardware in `iso/target/hardware-configuration.nix` (a virtio
disk at `/dev/vda`, no UUIDs). The reference target
`nix/target-machine.nix` describes that same system, its toplevel
rides the offline ISO (`isoImage.storeContents`, along with every flake input
source), and `tests/render_check.py` gates that the installer's
template, rendered with the canonical identity, evaluates to exactly
that toplevel. The installer's offline branch then pre-copies the
closure into the empty target store (`nix flake archive --to`,
`nix copy --to`) and installs with `substitute = false`, so any drift
fails loudly instead of downloading. Change anything (a user name, one
kernel module) and the closure no longer matches: the test's
hardware-tweak case proves the offline pre-flight refuses that, and
that the same tweak installs with the network up.

To run it locally (the target files come from the flake, so they are
byte-for-byte what the installer embeds). Use `iso-offline` for
`--mode offline` and `iso` for `--mode online` or `--mode live`:

```sh
nix build .#packages.x86_64-linux.iso-offline -o result-iso
nix build .#packages.x86_64-linux.target-flake -o result-target-flake
nix build .#packages.x86_64-linux.target-configuration -o result-target-config
nix build .#packages.x86_64-linux.target-hardware -o result-target-hardware
scripts/qemu-test.sh --mode offline --iso result-iso/iso/*.iso \
  --target-flake "$(readlink -f result-target-flake)" \
  --target-config "$(readlink -f result-target-config)" \
  --target-hardware "$(readlink -f result-target-hardware)" \
  --workdir /tmp/scoot-iso-qemu
```

It needs QEMU, OVMF and `qemu-img`; screenshots land in the workdir.
For aarch64 (Asahi, or Apple Silicon with HVF), see the environment
variables in the script's header.

Re-pinning nixpkgs requires re-verifying the Calamares anchors (the
patch fails loudly if they moved) and the parity between
`iso/target/configuration.nix` and `nix/target-machine.nix`
(`patch-consistency` enforces the load-bearing lines).
