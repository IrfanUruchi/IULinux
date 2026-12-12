# IULinux

IULinux is an Ubuntu 26.04 LTS-based Linux distribution built around KDE Plasma, focused on software development, engineering, scientific research, local AI, and workstation use. It combines Ubuntu's package ecosystem and system infrastructure with a customized desktop environment, dedicated system utilities, and an independently maintained, cryptographically signed package repository.

**Current release: IULinux 0.2 Beta 2 — December 12, 2026**

## System and Features

IULinux includes a customized KDE Plasma desktop, a Calamares graphical installer, the IULinux App Store, dedicated IULinux Settings, and an integrated system update infrastructure.

IULinux Settings provides interfaces for system information, appearance, displays, audio, input devices, networking, Bluetooth, storage, security, applications, power management, and system updates.

Power and performance management uses available kernel and hardware interfaces. Supported systems provide hardware-specific processor power limits, persistent power presets, automatic AC and battery profile switching, and display refresh-rate management. Advanced hardware controls are subject to hardware capability detection and explicit user authorization.

The IULinux App Store integrates AppStream and PackageKit for application discovery, installation, removal, and package transaction management.

## System Updates and Security

IULinux maintains its own RSA-4096-signed APT repository for distribution-specific packages while retaining compatibility with Ubuntu's package ecosystem and security infrastructure.

The IULinux Update Guardian provides an additional protection layer for package transactions. It is designed to prevent unintended removal or downgrading of protected system components and to support reviewed kernel and graphics driver maintenance.

The system update infrastructure includes:

- Guarded APT upgrade transactions.
- Protection of critical system packages.
- Coordinated kernel and NVIDIA driver maintenance.
- Kernel, boot artifact, and graphics driver integrity inspection.
- Optional automatic Ubuntu security updates.
- Firmware discovery and update eligibility through fwupd and LVFS.
- Cryptographically authenticated distribution updates.
- System recovery and configuration management interfaces.

Hardware-dependent functionality is exposed according to detected platform capabilities. Availability varies between systems.

## Workstation Profiles

IULinux provides optional package-based profiles for different workloads, including:

- Software development and scientific computing.
- Local AI inference and machine learning.
- Cloud infrastructure and DevOps.
- Mobile application development.
- Embedded systems engineering.
- FPGA and digital design.
- CAD and engineering design.
- Multimedia production.
- Gaming.
- Security research.

These profiles allow users to install relevant toolsets without including every development and engineering package in the base installation.

## IULinux 0.2 Beta 2

Beta 2 is a stability, security, and system infrastructure release. Development prioritizes reliable system maintenance, package transaction safety, repository authentication, hardware compatibility, and persistent system configuration.

Major improvements include:

- Expanded IULinux Update Guardian protection.
- Improved kernel and NVIDIA driver update coordination.
- System and kernel management integration within IULinux Settings.
- Boot integrity and driver consistency inspection.
- Improved processor power profile persistence and startup restoration.
- Automatic AC and battery power management.
- Display refresh-rate configuration and power-dependent switching.
- Improved application transaction safety.
- Updated repository and archive keyring packages.
- Improved system update and security infrastructure.

Beta 2 is distributed through the existing IULinux APT repository rather than through a replacement installation image.

### Release Components

| Package | Version |
|---|---|
| `iulinux-system` | `0.2~beta2-1` |
| `iulinux-release` | `0.2~beta2-1` |
| `iulinux-desktop` | `0.1~alpha1-56` |
| `iulinux-update` | `0.1~alpha1-3` |
| `iulinux-repository` | `0.1~alpha1-2` |
| `iulinux-archive-keyring` | `0.1~alpha1-4` |

## Development and Validation

Development focuses on hardware compatibility, graphics driver integration, networking, power management, system security, performance controls, and the reliability of built-in system utilities.

The Beta 2 release passed 521 automated regression tests, consisting of 503 Python tests and 18 JavaScript tests.

Release qualification also included physical hardware testing, package ownership verification, source and package consistency checks, archive signature verification, kernel and NVIDIA driver maintenance, processor power configuration persistence, and signed APT installation.

Compatibility with the original Beta 1 installation image was evaluated through archive trust verification and isolated APT dependency resolution tests. Public repository authentication and package availability were subsequently verified on physical hardware.

IULinux remains under active development. Automated regression results and hardware qualification do not imply universal hardware compatibility.

## Download and Installation

The IULinux 0.2 Beta 1 installation image remains publicly available as a bootable and installable x86-64 ISO.

Existing installations can obtain Beta 2 through the official IULinux package repository. A new installation image or system reinstallation is not required.

Systems with an intact IULinux repository configuration and archive keyring can check for updates using:

```bash
sudo apt update
```

System updates can then be reviewed and installed through the IULinux system update interface.

### Current Release Availability

| Component | Release |
|---|---|
| Installation ISO | IULinux 0.2 Beta 1 |
| Current system release | IULinux 0.2 Beta 2 |
| Supported release architecture | x86-64 (AMD64) |
| Update distribution | Signed APT repository |
| Base distribution | Ubuntu 26.04 LTS |
| Desktop environment | KDE Plasma |

## Future Development

Subsequent releases will focus on ARM64 support, expanded hardware management, OEM-specific functionality, cooling and fan controls, RGB integration, and improvements to the IULinux Settings and App Store interfaces.

The development roadmap prioritizes system security, reliability, maintainability, and hardware compatibility alongside desktop usability.

## Official Resources

- **Website, downloads, and documentation:** [irfanuruchi.in/iulinux](https://irfanuruchi.in/iulinux)
- **Official APT archive:** [github.com/IrfanUruchi/iulinux-archive](https://github.com/IrfanUruchi/iulinux-archive)
