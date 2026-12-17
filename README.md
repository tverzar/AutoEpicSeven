# AutoEpicSeven — English (`global_en`) fork

Epic Seven automation script, based on the second-generation Alas framework and
adapted from [StarRailCopilot](https://github.com/LmeSzinc/StarRailCopilot).

This is the [tverzar/AutoEpicSeven](https://github.com/tverzar/AutoEpicSeven)
fork. It supports the **Epic Seven global English client (`global_en`) only**.
Other client languages and server locales from upstream are not supported here.
For the original multilingual project, see
[Rea1-ms/AutoEpicSeven](https://github.com/Rea1-ms/AutoEpicSeven).

![WebUI overview (English)](README.assets/gui_en.png)

![Guild settings (English)](README.assets/setting_en.png)

## Quick start — download a portable release

**No Python, Git, Node.js, or other installation is needed.**

1. Open the [English fork releases](https://github.com/tverzar/AutoEpicSeven/releases).
2. Download `AutoEpicSeven-Windows-x64.zip`.
   The optional `.sha256` file is provided for verification.
3. Extract the archive to a new writable folder, for example `D:\Games\AutoEpicSeven`.
4. Run `AutoEpicSeven.cmd` from the extracted folder.

The current release is
[English fork portable Windows x64 — v0.0.1](https://github.com/tverzar/AutoEpicSeven/releases/tag/AES-en-v0.0.1).

The archive includes Python 3.10.19, `uv`, PortableGit 2.56.1.2, ADB, the
Electron desktop shell, and all Python dependencies. On first launch the WebUI
is in English (`en-US`) and listens on `http://127.0.0.1:22669`. Automatic
updates point to this fork's `global-en-5` branch, not to upstream.

Windows x64 is required.

## English client scope

- **Guild**: World Boss with supporter management, Member Shop purchases,
  Weekly Mission `Go` buttons, Guild Support, and Guild War attack reminders.
- **Events**: first English integration for Artena's Idle Forge; CN/`global_cn`-only
  activity modes stay disabled for `global_en` until their English UI is verified.
- Other upstream modules are available where English assets are implemented;
  see the [audit](MODULE_AUDIT_RU.md) and [testing records](testing_records) for
  current status and known limitations.

Known gaps at the time of v0.0.1: Guild War attack automation and Ancient
Inheritance are not implemented; Artena's Daily Delivery claim and Challenge
flow remain unfinished until they can be verified with the live account.

## Run from source — advanced

Requirements: 64-bit Windows, [Git](https://git-scm.com/), and
[`uv`](https://docs.astral.sh/uv/). Then:

```shell
git clone --branch global-en-5 https://github.com/tverzar/AutoEpicSeven.git
cd AutoEpicSeven
uv sync --locked --no-dev
uv run --no-sync gui.py --host 127.0.0.1
```

Keep the terminal open and visit [the local WebUI](http://127.0.0.1:22669).
If the port is already in use, pass a different one, for example:
`uv run --no-sync gui.py --host 127.0.0.1 --port 22367`.

This is the development/source path: it needs Python and installed project
dependencies, unlike the portable release above.

### Build the portable Windows archive from the fork source

The desktop shell and portable archive follow the upstream build guide in
[webapp/README.md](webapp/README.md). In short, install Node.js 24.x and pnpm
10.x for the Electron frontend, then from the repository root:

```powershell
cd webapp
pnpm install --frozen-lockfile
pnpm run test:runtime
pnpm run test:main
pnpm run test:preload
pnpm run compile
cd ..
./deploy/package_windows.ps1 -OutputDirectory ./build/windows-local
```

The packaging script uses `uv` to install Python 3.10.19 and assemble the
portable archive. It configures auto-updates for this fork (`global-en-5`) and
an English (`en-US`) first-run WebUI.

## About Alas

AES is built on the Honkai: Star Rail automation script
[StarRailCopilot](https://github.com/LmeSzinc/StarRailCopilot).
