# IULinux Hermes Agent (setup tools)

This optional profile installs Ubuntu-packaged prerequisites only. It DOES NOT install Hermes Agent, run downloaded scripts, enable a gateway/service, fetch models, or configure credentials. No account or cloud subscription is required by IULinux.

Upstream installation is a *separate, explicitly user-run step*. Review the official documentation and installer source before running it:
https://hermes-agent.nousresearch.com/docs/getting-started/installation/

Upstream currently documents a per-user Linux installer at:
https://hermes-agent.nousresearch.com/install.sh

The user can then run `hermes model` to configure a custom OpenAI-compatible local endpoint (such as LM Studio). Only expose a model endpoint on trusted interfaces or the LAN with appropriate controls. Prefer localhost. Do not bind open inference APIs to the public internet.

Hermes may execute shell commands/files if the user enables its tools. Review each tool's permissions and sandboxing before use. No background gateway is configured by this profile.

`iulinux-profile remove hermes-agent` removes profile-managed prerequisite packages only where safe; it does not remove Hermes user data or a separately installed Hermes.
