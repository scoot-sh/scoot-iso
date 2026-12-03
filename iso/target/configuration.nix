# Written by the scoot-iso installer (Calamares, scoot choice) to the
# target's nixos-config: /home/<user>/nixos-config/ for the home-folder
# choice (owned by the user, a git repo, /etc/nixos symlinked to it) or
# /etc/nixos/ itself for the system-wide choice (root-owned git repo).
# Beside it land flake.nix, flake.lock (pinned github revs, never the
# installer's path: overrides) and hardware-configuration.nix.
# Installed with
#   nixos-install --flake <config-dir>#scoot --root <root> --no-root-passwd
#   --no-write-lock-file --no-channel-copy
# over the network: the normal substituters (cache.nixos.org plus the
# scoot Cachix below), with paths the ISO already ships copied from the
# live system's store instead of downloaded.
# `hostname`, `timezone`, `LANG` and `nixosversion` here are Calamares'
# stock variables (same names and defaults as
# calamares-nixos-extensions' classic path: hostname falls back to
# "nixos"; unset timezone/locale stanzas are dropped).
# The SCOOT_USERS (the account created during install) and SCOOT_HM_USER
# (its home-manager desktop profile) markers are the installer patch's
# own, filled from Calamares' username/fullname when a user was created,
# dropped with a warning when none was. The installed system never
# autologins: the greeter below is always ReGreet.
{ config, pkgs, inputs, ... }:

let
  # The status bar: the installed look's own example layout
  # (docs/examples/<look>/bar.toml in the pinned scoot), read straight
  # from the scoot tree, so the installer can never offer a look whose
  # layout it hand-copied wrong. Shared by the system bar
  # (programs.scootbar below) and the home-manager half (the installer
  # patch's HM stanza), so whichever bar unit the session starts draws
  # the same layout: the home unit is disabled in favor of the system
  # one, whose config names /etc/scootbar/bar.toml explicitly. The
  # live-only Welcome button stays on the live session (nix/live.nix).
  # Colors and the rest of the look's style reach the bar at runtime as
  # the look layer under this file (scoot look sync), so nothing here
  # pins a palette. The one key added is the bar's face: DroidSansM
  # Nerd Font Propo, as a file, because the examples' module icons are
  # Nerd Font glyphs and DejaVu Sans (the bar module's fallback face)
  # has none, which left every icon a tofu box.
  scootBarLayout =
    look:
    let
      font = "${pkgs.nerd-fonts.droid-sans-mono}/share/fonts/opentype/NerdFonts/DroidSansM/DroidSansMNerdFontPropo-Regular.otf";
      example = inputs.scoot.outPath + "/docs/examples/${look}/bar.toml";
      layout = builtins.fromTOML (
        builtins.readFile (
          if builtins.pathExists example then
            example
          else
            inputs.scoot.outPath + "/docs/examples/afterglow/bar.toml"
        )
      );
    in
    layout // { bar = (layout.bar or { }) // { inherit font; }; };

  # The installed look's manifest (looks/<look>/look.toml in the pinned
  # scoot): the greeter's GTK theme follows its polarity below.
  lookManifest =
    look:
    let
      file = inputs.scoot.outPath + "/looks/${look}/look.toml";
    in
    if builtins.pathExists file then builtins.fromTOML (builtins.readFile file) else { };
in

{
  imports = [
    ./hardware-configuration.nix
    inputs.scoot.nixosModules.scoot
    inputs.scoot.nixosModules.scootbar
    inputs.home-manager.nixosModules.home-manager
  ];

  # Use the systemd-boot EFI boot loader.
  boot.loader.systemd-boot.enable = true;
  boot.loader.efi.canTouchEfiVariables = true;

  networking.hostName = "@@hostname@@";
  networking.networkmanager.enable = true;

  # @@TIMEZONE@@
  # @@LOCALE@@

  # Pull binaries instead of compiling: scoot's public cache, appended to
  # the default cache.nixos.org entries (scoot docs/nix.md
  # "Prebuilt binaries: the Cachix cache").
  nix.settings = {
    extra-substituters = [ "https://scoot-sh.cachix.org" ];
    extra-trusted-public-keys = [
      "scoot-sh.cachix.org-1:QMj7CMw8uqZxrvqqm6SggdxTHz6Q4prt30ydDcXJXCo="
    ];
    # The installed system is a flake (~/nixos-config): `nix flake`
    # and `nh` must work out of the box.
    experimental-features = [
      "nix-command"
      "flakes"
    ];
  };

  # @@SCOOT_USERS@@

  # Install firefox.
  programs.firefox.enable = true;

  # A terminal for daily use and the git the nixos-config repo needs.
  environment.systemPackages = with pkgs; [
    foot
    git
  ];

  # Every other Nerd-glyph surface resolves its face through
  # fontconfig, not a file: foot's `--font=FiraCode Nerd Font`
  # (the bar's launcher buttons and every look's foot.ini name it)
  # and the greeter session alike. Both Nerd faces therefore ride
  # fonts.packages (the bar's own face is the file above; this makes
  # the same family resolvable everywhere else too, and puts the
  # faces in the closure the ISO ships). fc-list is on PATH by default
  # (nixpkgs' fontconfig module installs it), which the QEMU test's
  # font proof relies on.
  fonts.packages = with pkgs; [
    nerd-fonts.droid-sans-mono
    nerd-fonts.fira-code
  ];

  # VM integration (QEMU guest agent: clipboard/host integration, and
  # the guest-exec channel the QEMU test drives `scoot msg` through).
  services.qemuGuest.enable = true;

  # dconf, for the desktop profile's dark-mode signal: the look writes
  # `org.gnome.desktop.interface color-scheme` through home-manager's
  # dconf module, and home-manager requires `programs.dconf.enable`
  # on NixOS (its dconf activation runs `dconf load`, which needs the
  # `ca.desrt.dconf` service this provides). Without it the
  # home-manager unit fails at boot AND at `nh os switch` (no session
  # bus in either place), the activation aborts mid-way, the user's
  # scoot config (wallpaper included) never links, and the switch
  # fails. Proven in QEMU: failed before, active after.
  programs.dconf.enable = true;

  # The scoot desktop profile with the chosen look, the session entry and
  # the ReGreet greeter (programs.scoot.greeter: greetd running ReGreet
  # under cage; never autologin on an installed system). The look line
  # below names the Desktop-page default; the installer patch substitutes
  # the picked look there at install time and asserts the line is intact.
  programs.scoot = {
    enable = true;
    desktop.enable = true;
    look = "@@SCOOT_LOOK@@";
    session.enable = true;
    greeter.enable = true;
    desktop.apps.editor.default = "nvim";
    desktop.theme.targets.editor.nvim.enable = true;
  };

  # The status bar, wearing the installed look's example layout
  # (scootBarLayout above, selected by the installed look).
  programs.scootbar = {
    enable = true;
    settings = scootBarLayout config.programs.scoot.look;
  };


  # The login screen wears the chosen look too. scoot's own greeter
  # wiring themes ReGreet from the installed look (programs.scoot.greeter
  # follows programs.scoot.look): the look's wallpaper as the backdrop,
  # its dark/light setting, its ReGreet CSS (accent Login button) and
  # its sans. This adds only what that wiring leaves to the system: a
  # GTK theme matching the look's polarity (Adwaita-dark for a dark
  # look, Adwaita for a light one) and a backdrop that covers the
  # screen. No extra daemons: a theme package and two config keys.
  services.displayManager.regreet =
    let
      dark = ((lookManifest config.programs.scoot.look).polarity or "dark") == "dark";
    in
    {
      theme = {
        package = pkgs.gnome-themes-extra;
        name = if dark then "Adwaita-dark" else "Adwaita";
      };
      settings.background.fit = "Cover";
    };

  # nh, the rebuild helper: NH_FLAKE points at this very flake, so
  # `nh os switch` rebuilds it. @@SCOOT_NH_FLAKE@@ is the flake's home:
  # /home/<user>/nixos-config for the home-folder choice (with
  # /etc/nixos symlinked to it), /etc/nixos for the system-wide choice.
  programs.nh = {
    enable = true;
    flake = "@@SCOOT_NH_FLAKE@@";
  };

  # @@SCOOT_HM_USER@@

  system.stateVersion = "@@nixosversion@@";
}
