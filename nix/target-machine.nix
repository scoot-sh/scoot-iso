# Reference target machine: mirrors iso/target/configuration.nix's
# scoot options (same desktop profile, look, greeter, bar, cachix, no
# autologin) with the STATIC QEMU hardware scripts/qemu-test.sh installs
# to (iso/target/hardware-configuration.nix, imported here), so the ISO
# can ship its closure in isoImage.storeContents for the network-cut
# install. The installed files themselves come from iso/target/* by
# construction (the Calamares patch consumes those derivations); this
# module exists only to name the same option set for the closure.
# tests/patch_consistency.py asserts the mirrored lines stay identical
# in both places, and tests/render_check.py asserts the QEMU test's
# canonical render (user scoot, host scoot, UTC, en_US.UTF-8, 25.11,
# afterglow, home-folder layout) evaluates to this same toplevel
# (drvPath match), so the two cannot drift: with `substitute = false`
# the installed system's closure must already be in the ISO's store.
{ config, pkgs, scoot, ... }:

let
  # The afterglow example bar layout (docs/examples/afterglow/bar.toml
  # in the pinned scoot, read from the scoot tree) plus the Nerd bar
  # face, used by the system bar below and the home-manager half
  # alike, so whichever unit the session starts draws the same layout.
  # The same Nix code as the installer template's scootBarLayout for
  # the canonical afterglow install (the drvPath gate holds).
  afterglowBar =
    let
      font = "${pkgs.nerd-fonts.droid-sans-mono}/share/fonts/opentype/NerdFonts/DroidSansM/DroidSansMNerdFontPropo-Regular.otf";
      layout = builtins.fromTOML (
        builtins.readFile (scoot.outPath + "/docs/examples/afterglow/bar.toml")
      );
    in
    layout // { bar = (layout.bar or { }) // { inherit font; }; };

  # The afterglow manifest (looks/afterglow/look.toml in the pinned
  # scoot): the greeter's GTK theme follows its polarity.
  afterglowManifest = builtins.fromTOML (
    builtins.readFile (scoot.outPath + "/looks/afterglow/look.toml")
  );
in

{
  imports = [ ../iso/target/hardware-configuration.nix ];

  networking.hostName = "scoot";
  networking.networkmanager.enable = true;

  time.timeZone = "UTC";
  i18n.defaultLocale = "en_US.UTF-8";

  nix.settings = {
    extra-substituters = [ "https://scoot-sh.cachix.org" ];
    extra-trusted-public-keys = [
      "scoot-sh.cachix.org-1:QMj7CMw8uqZxrvqqm6SggdxTHz6Q4prt30ydDcXJXCo="
    ];
    experimental-features = [
      "nix-command"
      "flakes"
    ];
  };

  # The install account, exactly as the installer's USERS_STANZA
  # writes it for the canonical test user (uid/gid pinned so the
  # installer can chown before the user exists; see
  # nix/calamares-patch.py). The QEMU test installs as this same user.
  users.users.scoot = {
    isNormalUser = true;
    uid = 1000;
    group = "users";
    description = "scoot";
    extraGroups = [
      "networkmanager"
      "wheel"
    ];
  };

  programs.firefox.enable = true;

  environment.systemPackages = with pkgs; [
    foot
    git
  ];

  # Nerd-glyph surfaces beyond the bar file: foot's FiraCode Nerd
  # Font and the greeter session resolve through fontconfig, so both
  # Nerd faces ride fonts.packages here exactly as in the template.
  fonts.packages = with pkgs; [
    nerd-fonts.droid-sans-mono
    nerd-fonts.fira-code
  ];

  services.qemuGuest.enable = true;

  # The dconf service home-manager's dconf activation needs (the
  # look's dark-mode signal): without it the home-manager unit fails
  # with no session bus, the user config never links, and `nh os
  # switch` fails. Mirrors the template exactly (drvPath gate holds).
  programs.dconf.enable = true;

  programs.nh = {
    enable = true;
    flake = "/home/scoot/nixos-config";
  };

  programs.scoot = {
    enable = true;
    desktop.enable = true;
    look = "afterglow";
    session.enable = true;
    greeter.enable = true;
    desktop.apps.editor.default = "nvim";
    desktop.theme.targets.editor.nvim.enable = true;
  };

  # The status bar: the afterglow example layout, exactly as
  # iso/target/configuration.nix renders for the canonical afterglow
  # install (same values, so the drvPath gate holds).
  programs.scootbar = {
    enable = true;
    settings = afterglowBar;
  };

  # The greeter: scoot's own wiring themes ReGreet from the look
  # (backdrop, dark setting, CSS, sans); the GTK theme and the cover
  # fit are the template's additions, mirrored here (same values, so
  # the drvPath gate holds).
  services.displayManager.regreet =
    let
      dark = (afterglowManifest.polarity or "dark") == "dark";
    in
    {
      theme = {
        package = pkgs.gnome-themes-extra;
        name = if dark then "Adwaita-dark" else "Adwaita";
      };
      settings.background.fit = "Cover";
    };

  home-manager.users.scoot.programs.scoot = {
    enable = true;
    desktop.enable = true;
    look = "afterglow";
    desktop.apps.editor.default = "nvim";
    desktop.theme.targets.editor.nvim.enable = true;
  };
  # The installed bar draws the afterglow example layout (the same
  # afterglowBar the system half uses above), whichever unit the
  # session starts; the home unit itself stays off, so exactly one
  # daemon runs. Mirrors the installer patch's HM stanza.
  home-manager.users.scoot.programs.scootbar.enable = true;
  home-manager.users.scoot.programs.scootbar.settings = afterglowBar;
  home-manager.users.scoot.programs.scootbar.systemd.enable = false;
  home-manager.users.scoot.home.stateVersion = "25.11";

  system.stateVersion = "25.11";
}
