#!/usr/bin/env bash
# Build-stage compatibility entry point. Never bind the builder's devices,
# firmware sysfs or service bus into an offline target.
set -Eeuo pipefail

PROJECT_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
exec "${PROJECT_ROOT}/scripts/chroot-run-efi-isolated.sh" "$@"
