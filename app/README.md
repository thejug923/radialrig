# The desktop app

This folder holds the RadialRig desktop app, a Radial 47 product. It's
a Tauri v2 window that never bundles the engine. Instead it checks the
engine package against a checksum it carries, installs it with uv,
starts it, and shows the pages the engine serves.

## What is here

- `src/index.html` and `src/bootstrap.js`: the first-run screen. It's
  the only screen the app draws itself, since it runs before the engine
  is installed. It lists what will be installed and waits for your
  go-ahead, then shows the install's progress and any error that stops
  it.
- `src/strings.json`: every sentence the app shows, shared by the Rust
  code, the first-run screen and the Python tests.
- `src/bootstrap.json`: the pinned values. The uv version and the
  addresses and checksums of its downloads, the engine package's
  address and checksum, the Python version, and the oldest engine this
  app works with.
- `src/styles.css`, `src/marks/`, `src/fonts/`: the styling and the
  shipped assets. The colors and fonts are copied from
  `src/radialrig/data/web/`, and tests keep them in step.
- `src-tauri/src/`, the Rust source:
  - `main.rs` builds the window and wires the pieces together.
  - `strings.rs` and `config.rs` read `strings.json` and
    `bootstrap.json`, which are compiled into the app.
  - `bootstrap.rs` runs the install steps.
  - `attach.rs` starts the engine and opens the address it prints.
  - `picker.rs` opens the folder picker and writes the chosen path into
    the engine page's folder field.
  - `holders.rs` finds and stops the programs holding the engine's
    files, so the engine can be replaced while they run.
  - `update.rs` checks for a newer release and installs it when you
    confirm.
  - `removal.rs` runs when the app is uninstalled on Windows, and
    removes the one Path entry the app added.
- `src-tauri/installer/`: the Windows installer hooks and signing
  script, and the deb package's remove scripts.
- `src-tauri/` also holds the Tauri config, the capability file, and
  the icons.

## Tests

`src/radialrig/tests/test_app_shell.py` checks this folder from the
outside. It checks the keys and wording in `strings.json`, checks
`bootstrap.json`, makes sure the window name matches across the four
files Tauri needs it in, and makes sure the window uses only colors
from `page.css`. Run it with the rest of the Python suite:

```
uv run --no-sync --with pytest pytest -q
```

Run the Rust tests with `cargo test` from `src-tauri/`.

## Toolchain

- Rust and cargo.
- tauri-cli v2 (`cargo install tauri-cli --version "^2"`).
- On Windows, Visual Studio Build Tools with the Windows SDK, for the
  MSVC linker, and the WebView2 runtime, which Windows 11 already ships.
- NSIS. The Tauri bundler downloads it on the first build, so there is
  no separate install.

## Build

Run from this folder:

```
cargo tauri build
```

The per-user Windows installer, signed through `installer/sign.ps1`,
lands at `src-tauri/target/release/bundle/nsis/RadialRig_<version>_x64-setup.exe`.
It installs under `%LOCALAPPDATA%` and asks for no admin rights. The
signing step needs the Windows SDK, Microsoft's Artifact Signing client
library and an `az login`, and the build stops with one sentence when
any of them is missing. [FORKING.md](../FORKING.md) says how to sign
with your own account or build unsigned.

`scripts/release.py` builds the same installer on Linux. It needs the
`x86_64-pc-windows-msvc` Rust target, cargo-xwin, clang, lld, llvm, and
NSIS 3.11 with its 32-bit stubs and plugins in `/usr/share/nsis`. It
signs through `installer/sign.sh`, which needs Jsign and an `az login`,
and checks the signature with osslsigncode.

The Linux deb and AppImage are built by
`.github/workflows/release-linux.yml`.
