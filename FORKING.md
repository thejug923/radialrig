# Making your own build

If you fork RadialRig to ship your own app, change the values below.
Left as they are, your build carries our name and logo and installs
updates from our releases. None of these values is secret. This guide
assumes you publish releases on GitHub, as we do.

Update the tests named beside each value too. They're in
`src/radialrig/tests/`, apart from the Rust tests in
`app/src-tauri/src/update.rs` and `app/src-tauri/src/removal.rs`. Some of them look for the name in lower
case, so search for it without matching case.

| What | Where | Tests |
| --- | --- | --- |
| The name people see | `productName`, `mainBinaryName` and the window `title` in `app/src-tauri/tauri.conf.json`, plus `app/src/index.html`, `app/src/strings.json`, `app/src-tauri/installer/deb/postrm`, `scripts/release.py`, `scripts/release-notes-template.md`, `.github/workflows/release-linux.yml`, `src/radialrig/setup_web.py`, `src/radialrig/manage_web.py` and `README.md` | `test_app_shell.py`, `test_setup_web.py`, `test_manage_web.py`, `test_manage_actions.py`, `test_manage_removal.py`, `test_release_surface.py`, `update.rs`, `removal.rs` |
| The logo and icons | `app/src-tauri/icons/`, `app/src/marks/`, `src/radialrig/data/web/marks/` and `src/radialrig/data/web/favicon/` | |
| The app identifier, `com.radial47.radialrig` | `identifier` in `app/src-tauri/tauri.conf.json`, and the data folders `app/src-tauri/installer/deb/postrm` names | |
| The publisher, Radial 47 | `publisher` and `copyright` in `app/src-tauri/tauri.conf.json`, plus `app/src-tauri/Cargo.toml`, `app/src/strings.json`, `app/README.md`, `src/radialrig/setup_web.py`, `scripts/release-notes-template.md` and `README.md` | `test_app_shell.py`, `test_manage_web.py`, `test_release_surface.py` |
| The release address | `package_source` in `app/src/bootstrap.json` and `plugins.updater.endpoints` in `app/src-tauri/tauri.conf.json` | `test_app_shell.py` |
| The engine's digest | `package_sha256` in `app/src/bootstrap.json` | |
| The update key | `plugins.updater.pubkey` in `app/src-tauri/tauri.conf.json`, and in `scripts/release.py` the key file's name, the password entry's name and the user name in its `cmdkey` line | `test_app_shell.py`, `test_no_secrets.py`, `test_release_surface.py` |
| Code signing | `app/src-tauri/installer/signing.json`, `app/src-tauri/installer/sign.ps1`, `app/src-tauri/installer/sign.sh` and `signCommand` in `app/src-tauri/tauri.conf.json` | `test_app_shell.py` |
| The signer's name | `scripts/release-notes-template.md`, `README.md` and `SIGNER_NAME` in `scripts/release.py` | `test_release_surface.py` |

Your publisher's name also goes in the phrase `a <publisher> product`.
`README.md` and the release notes template each say it exactly once,
and a test counts it.

The code loads the logo files by name, so keep their names and replace
only what's in them. Keep the `data-mark` attribute in the SVG marks
too, because a test looks for it.

The engine's messages and the files a mount writes into a project also
say RadialRig. That's just text, so change it or keep it. The records
under `docs/` name our GitHub account as their owner, and D-39 describes
our release channel. They're yours to amend or keep.

Two checks in `test_app_shell.py` and `test_manage_web.py` enforce our
naming rules. `HALF_BRAND` refuses the first word of our publisher's
name on its own, and `SHORT_NAME` refuses our short name. Once you
rename the app they still pass, but they check nothing, so point them
at your own publisher and short name, or remove them.

Your app installs its engine under the same name as ours, `radialrig`.
On a computer with both apps, they share that one engine, and either app
may replace the version the other installed.

## Values that need more than an edit

**The release address and the engine's digest.** Put your GitHub account
and repository into both addresses, and keep their form. The release
script reads the engine's address with one pattern, and a release build
of the app only accepts `https://` addresses.

Finish your other edits first, then run
`uv run --no-sync scripts/release.py bump <version>`. It writes the
version everywhere it appears, builds the wheel from your tree, and pins
that wheel's digest, keeping the account and repository you set. The
digest covers the engine's code, so if you change anything under
`src/radialrig/` afterwards, run
`uv run --no-sync scripts/release.py pin-wheel` to pin the new digest.
The tests aren't in the wheel, so you can edit them after the bump.

**The update key.** If you renamed the key file, the password entry or
its user name in `scripts/release.py`, use your names in the commands
below. Make your own key pair:

```powershell
cargo tauri signer generate -w "$env:USERPROFILE\.tauri\radialrig-updater.key"
```

On Linux:

```sh
cargo tauri signer generate -w ~/.tauri/radialrig-updater.key
chmod 600 ~/.tauri/radialrig-updater.key
```

Paste the contents of the `.pub` file it writes next to the key into
`plugins.updater.pubkey`. The release script signs updates with the
private key from that file, and reads its password from the Windows
Credential Manager entry `radialrig-updater-key`. Save the password
there with:

```powershell
cmdkey /generic:radialrig-updater-key /user:radialrig /pass
```

On Linux it reads the same key file in `~/.tauri`, and you give the
password each time you build a release, because nothing stores it. In a
terminal, the script asks for it. Anywhere else, send it on standard
input from a file only you can read, and delete that file afterward:

```sh
uv run --no-sync scripts/release.py --linux path/to/linux-bundles < path/to/password-file
```

On both systems, the script signs a small test file first, so a wrong
password stops it before anything is built.

The tests also pin the key's id. To find yours, decode the `.pub` file's
contents from base64. The id is the last word of the first line.

**Code signing.** We sign the Windows installer through Microsoft's
Artifact Signing service. If you have an account, put its endpoint,
account name and certificate profile in `signing.json`. If you don't,
remove `signCommand` from `tauri.conf.json` and replace our three values
in `signing.json` with placeholders. Then change the tests in
`test_app_shell.py` that expect either. The build comes out unsigned.
The release script refuses an unsigned installer, so it can only build a
release once signing is set up.

The release notes template says who signed the installer, and a test
reads that name. Without an account, put the name your certificate will
carry. No release goes out unsigned, so the notes never claim a
signature you don't have.
