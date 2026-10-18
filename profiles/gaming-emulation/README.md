# IULinux Gaming → Classic Emulation

An independently selectable **Gaming** subprofile. Does not install Steam, the main Gaming profile, or Nintendo-related tooling.

## Exactly what the profile installs

- **ScummVM** — installed using Ubuntu APT.
- **Flatpak** — installed from Ubuntu APT as a tool for OPTIONAL user-managed emulators.
- **DOSBox Staging** and **PPSSPP** — **NOT** installed when you select the IULinux profile. Their upstream-supported Linux delivery options include Flatpak, but neither package is available in the configured Ubuntu 26.04 APT repositories tested for K3G.

The profile **does not automatically add Flathub**, enable third-party sources, download emulator binaries, or start background services. We do not silently substitute older DOSBox packages or unofficial PPSSPP builds.

## Optional installation of the two remaining engines

As a normal desktop user (not root), inspect the helper before running:

```sh
/usr/share/iulinux/profiles/gaming-emulation/install-extras --status
/usr/share/iulinux/profiles/gaming-emulation/install-extras --install all
```

`--install` asks for confirmation before enabling the **per-user** Flathub remote, and lets Flatpak ask for confirmation of the apps and their permissions. You can install only one instead: `--install dosbox-staging` or `--install ppsspp`.

App IDs:
- DOSBox Staging: `io.github.dosbox-staging` — https://flathub.org/apps/io.github.dosbox-staging
- PPSSPP: `org.ppsspp.PPSSPP` — https://flathub.org/apps/org.ppsspp.PPSSPP

Flathub applications are distributed by their maintainers and have their own sandbox permissions. Review source and permission dialogs; they are **not Ubuntu APT packages**, and the IULinux APT-based App Store does not manage their transactions.

Removing `gaming-emulation` via `iulinux-profile` does **not** uninstall user-managed Flatpak apps or their data. Manage those separately with `flatpak --user list` and `flatpak --user uninstall`, preserving saved games.

No games, ROMs, BIOS, keys, firmware, console operating systems, or copyrighted game assets are bundled. Use only software and game data you may lawfully run. Compatibility/Balanced/Quality emulator presets are deferred until tested.
