# RadialRig

RadialRig, a Radial 47 product, mounts onto a project you already have.
It gives your coding agents tools to find, write and check the project's
governed records. Those are the documents that say which rules are in
force.

You ask your coding agent to make the checkout button bigger. It does,
but now PayPal is gone. Watch how RadialRig helps the next agent find
the decision to keep both ways to pay.

**The missing button** · 90 seconds · Turn on sound for the dialogue.

https://github.com/user-attachments/assets/a5bde933-5a3c-4d0d-a100-78989ebacef4

<details>
<summary>Voice credits</summary>

We used [Kyutai's Pocket TTS](https://huggingface.co/kyutai/pocket-tts-without-voice-cloning)
to generate the voices, then edited the dialogue and mixed it with original music.
The [voice presets](https://huggingface.co/kyutai/tts-voices) use recordings from the
[CSTR VCTK Corpus](https://doi.org/10.7488/ds/2645) by Junichi Yamagishi, Christophe Veaux
and Kirsten MacDonald, University of Edinburgh, under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).

</details>

This repository keeps its own records the same way. The rulebook is
[docs/spec.md](docs/spec.md), and agents start from [AGENTS.md](AGENTS.md).

## Install

Download a release from https://github.com/thejug923/radialrig/releases.
Each release has a Windows installer, a Linux deb and AppImage, and the
engine wheel for installing from the command line. Read the release
notes before downloading. They explain the warnings you'll see while
downloading and on first run, and how to remove RadialRig later.

The desktop app installs the engine for you. To use the commands without
the app, install the engine with uv, using the wheel's address from the
release page:

```
uv tool install "radialrig @ <the wheel address>"
```

## Three ways to mount a project

- **The desktop app** installs the engine and shows the setup and manage
  pages in its own window.
- **`radialrig setup`** opens a local page in your browser that shows
  what the mount will do, then mounts when you press the button.
- **`radialrig mount`** does the mount straight from the command line.

All three run the same code and refuse the same things for the same
reasons. None of them can force past a refusal.

### The desktop app

On its first run, the app lists what it will install, where each piece
goes and how to remove it, then waits for your go-ahead. It checks the
engine package against a checksum it carries and installs it with uv.
After that it shows the same pages `radialrig setup` and
`radialrig manage` serve, so it can't do anything the commands can't.

Each release ships the app three ways: a per-user Windows installer,
signed by Patrick Williams through Microsoft's Artifact Signing service;
a deb for Ubuntu 22.04 or Debian 12 and newer; and an AppImage for other
current Linux distributions. Its source is in `app/`.

On Windows and as the AppImage, the app checks the public release page
each time it opens. If a newer release is out, it shows both versions
and asks before installing it. On a deb install, upgrade by installing
the newer release's deb.

### The setup page

`radialrig setup` starts a temporary server on `127.0.0.1` at a free
port, opens the page in your browser, and prints the address in your
terminal. Pass `--no-browser` to print the address without opening a
tab. Like `radialrig mount`, it takes `--scope` and `--owner`, the scope
and owner the new records carry. They default to the project folder's
name and `project-owner`.

The address includes a one-time token, and the server refuses requests
without it or from another origin. Everything on the page comes from the
installed package, so it makes no network requests. The server stops
when the run finishes, when you close the page, or on Ctrl-C.

Exit codes: `0` mounted, `3` refused because of a conflict, `4` already
mounted or nothing done, `5` something was left for you, `1` environment
error.

## Commands

| Command | What it does |
| --- | --- |
| `radialrig mount [PATH]` | Add the seed files, RadialRig's starter records and settings, to a project. It won't mount inside a mounted project, or in a folder that holds a mounted project on this computer's list, so a project with several parts keeps one mount at its root. |
| `radialrig unmount [PATH]` | Undo the mount, and report anything it left behind and why. |
| `radialrig upgrade [PATH]` | Update the seed files you haven't edited, and the skills the project already has. |
| `radialrig adopt [PATH]` | Rebuild a lost mount record from the files in place. Like a mount, it won't work inside a mounted project. |
| `radialrig setup [PATH]` | The same mount, guided, in a local browser page. |
| `radialrig skill add <name> [PATH]` | Install a skill for Claude Code (`.claude/skills/<name>/`) and for Codex and Antigravity (`.agents/skills/<name>/`). Use `--all` instead of a name to install the missing skills and update the unedited ones, and `--harness` to pick one agent. |
| `radialrig skill remove <name> [PATH]` | Uninstall a skill from both agents, or the one `--harness` names, and report anything it left behind and why. |
| `radialrig skill list [PATH]` | Show each skill's state, one row per skill per agent. If one agent has a skill the other lacks, `skill add <name> --harness <agent>` fills the gap. |
| `radialrig connect <client> [PATH]` | Register the project with an MCP client. This build knows `claude-desktop`. An unknown name lists the ones it knows. |
| `radialrig unconnect <client> [PATH]` | Remove the entry connect wrote. `--orphan <key>` removes an entry whose project folder is gone. |
| `radialrig projects` | List the projects RadialRig has mounted or connected on this computer. `--porcelain` prints one machine-readable line each. |
| `radialrig manage` | Open a local page to change or undo what RadialRig did to this computer's projects. `--no-browser` prints the address instead. |
| `radialrig log` | Show where the log is and its last 20 events. |
| `radialrig-read` | The retrieval server (MCP, stdio). |
| `radialrig-write` | The authoring server (MCP, stdio). It edits files in your working copy and never commits. |
| `radialrig-validate` | Run the seven checks, C1 to C7: one in-force record per key and scope, metadata, head line, links, lifecycle, freshness, and archive placement and voice. |
| `radialrig-index` | Rebuild the research catalogs. |

Every command that changes files takes `--dry-run`: `mount`, `unmount`,
`upgrade`, `adopt`, `connect`, `unconnect`, `skill add` and
`skill remove`. A dry run prints the same report and returns the same
exit code, without writing anything.

The seed files a mount adds and the skills `skill add` installs are
tracked separately, and `radialrig upgrade` is the one command that
updates both.

The mount puts the route map in `AGENTS.md`, which Codex and Antigravity
read. Claude Code reads `CLAUDE.md` instead, so the mount also adds a
fenced `@AGENTS.md` import there unless the project already has one.

## What to keep in git

RadialRig keeps two files in `.radialrig/`. Commit one and ignore the
other.

- Commit `.radialrig/mount.json`. `radialrig upgrade` and
  `radialrig unmount` need it. Its paths are relative, so it's the same
  on every computer.
- Ignore `.radialrig/connect.json`. It only exists once you've connected
  Claude Desktop, and it holds this computer's own paths.
  `radialrig connect` writes `.radialrig/.gitignore` to keep it out of
  git, and `radialrig unconnect` removes that file. If the project
  already has an ignore file there, connect leaves it as it is and
  reminds you. If git already tracks the record,
  `git rm --cached .radialrig/connect.json` stops that and leaves the
  file where it is.

## A project cloned onto another computer

Open the clone's folder from **Add a project** in the app. It joins that
computer's project list and shows what the computer still lacks, such as
Claude Desktop's connection.

If `.radialrig/mount.json` didn't come with the clone, the app offers
**Restore setup record**, which writes a new one and changes nothing else
in the folder. From a terminal, `radialrig adopt` does the same.

If the clone brought the other computer's `.radialrig/connect.json`, the
project reads as not connected. Connecting replaces that file, and
`radialrig unconnect` deletes it. Neither touches the settings files it
names.

If your user folder has the same path on both computers, the project
reads **Needs repair** instead, and **Repair** connects it.

## The authoring server

A mount registers two servers, `radialrig-read` and `radialrig-write`.
They go in `.mcp.json` for Claude Code and any other client that reads
it, in `.agents/mcp_config.json` for Antigravity's command line, `agy`,
and in a fenced block of `.codex/config.toml` for Codex, in a trusted
project. If a server isn't on your PATH, register it by its full path,
from the folder `uv tool dir --bin` prints.

The Antigravity desktop app isn't supported. It starts a project's
servers outside the project, so they can't find its rules.

The authoring server writes a ruling into your working copy and stops.
Your agent sums up the ruling in one plain sentence, which the server
checks and gives back. You approve that sentence, the agent reads the
diff, and only then does the commit follow. If you'd rather have your own
request for a change count as that approval, ask your agent to write that
into your project's git rules, `docs/spec-git-environment.md`.

To turn it off, delete the `radialrig-write` entry from all three files:
the key in `.mcp.json` and in `.agents/mcp_config.json`, and the table in
`.codex/config.toml`. Nothing else changes, and unmount and upgrade still
work.

```json
"radialrig-write": { "command": "radialrig-write", "args": [] }
```

```toml
[mcp_servers.radialrig-write]
command = "radialrig-write"
args = []
```

If you connected Claude Desktop, its settings file,
`claude_desktop_config.json`, gives every session both
`radialrig-<project>` and `radialrig-<project>-write`, chat and the Code
tab included. To turn the authoring server off there, quit Claude
Desktop completely, delete the `-write` entry, and open it again.

On Windows that file is in `%APPDATA%\Claude`. The Microsoft Store
version keeps its copy under `%LOCALAPPDATA%\Packages`, in the Claude
package's `LocalCache\Roaming\Claude` folder. `radialrig connect`
registers the project in every copy it finds, so delete the entry from
each one.

## Upgrading

An upgrade has two parts: the engine, and the files in each project.

**The engine** is the installed package. When you open a newer
RadialRig app, it replaces an older engine on its own. On Windows it
first stops the programs running from the engine's folders, so tools
connected to RadialRig lose it for a moment and may need to reconnect.
If replacing the engine still fails after three tries, the app names the
programs that still hold its files.

You can also upgrade the engine from the command line, with
`uv tool install "radialrig @ <the wheel address>"` and the address from
the release page. Unlike the app, this doesn't stop anything for you.
Close the RadialRig app, any manage page, and any other program that
uses RadialRig first, because they hold the files the install replaces.

The servers, the validator and the catalog generator all update with
the engine. Mounted projects need no change, because the files that
register the servers name the command, not a version.

**The project's files** update with `radialrig upgrade`. It compares
each seed file with the new engine's copy, and uses the mount record to
tell your edits from the package's changes. A file you never edited
updates. For a file you edited, it prints a diff and leaves the file
alone, because after the mount the records are yours. `docs/spec.md`
and the fenced section of `AGENTS.md` refer to each other, so they
update as a pair. If you edited either one, both wait for you to merge
them, and the report says which one held the other back.

The same run updates every skill the project already has, for each
agent, as long as all its files are there and none was edited. It never
adds a skill, never puts back one whose files were removed, and never
overwrites your edits. An edited skill shows in the report with its
diff, like an edited seed file.

`radialrig upgrade --all` does this for every mounted project on the
list whose folder still exists, with one report each. On the manage
page, press "Update" beside a project's status, or "Update all" above
the list. Either one opens a screen that says what will change, and
writes nothing until you confirm it there. Each button shows only when
there's something to update.

An upgrade fills in the seed files with the scope, owner and mount date
from the mount record, never today's date, so it never changes a
`last-verified:` field. An upgrade isn't a verification.

Exit codes: `0` nothing pending, `4` not mounted, `5` at least one file
needs your review. Exit `5` also covers a skill the run skipped that
isn't already current: an edited copy, one with removed files, one this
package no longer ships, or one blocked by a file of the project's own.
`1` means the mount record couldn't be read, or another error stopped
the run.

## When something goes wrong

Start with two commands. `radialrig --version` prints the installed
engine's version, and `radialrig log` shows where the log is and its
last 20 events. Every report, the setup and manage pages, and both
servers show that same version, so you can tell a stale mount record
from a stale engine.

Every command, page action, server start and tool call adds one event to
the log: the local time, the engine version, where it came from, what
ran, the folder, the outcome, the report you saw without its diffs and,
for a failure, the traceback. The log never holds file contents or
record text. Of a tool call's arguments it keeps only the record a write
verb acts on. The log never leaves your computer.

The log sits next to the projects list: `%APPDATA%\radialrig\radialrig.log`
on Windows, `$XDG_DATA_HOME/radialrig/radialrig.log` on Linux, or
`~/.local/share/radialrig/radialrig.log` if that variable isn't set. At
1 MiB it becomes `radialrig.log.1` and a new file starts, so the two
stay under about 2 MiB together. A failed log write never changes what
a command, page or server tells you.

## Where the code lives

RadialRig is built in a private repository. The public one,
https://github.com/thejug923/radialrig, gets the releases and a copy of
the source that builds them. Every change arrives there as a pull
request from the private repository.

The public repository is fork-only. It takes no pull requests from
anyone else, so if you open one it will be closed with a pointer to
forking. Fork it and make it yours: [FORKING.md](FORKING.md) lists what
to change so your build carries your name and takes your releases.

## License

The code is under the MIT license in `LICENSE`. That covers the code's
own names too, like the `radialrig` package, its commands and its server
names, so a fork can keep them.

The name and logo aren't offered for reuse: the displayed name, the
installer's name, the icons and the marks. A fork uses its own.
