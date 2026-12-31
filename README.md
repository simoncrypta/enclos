# enclos

Create, list and remove Git worktrees on Linux. Copy ignored files into a new checkout.
Run `enclos --version` to print the version without opening a repository.

## Install the Linux archive

The `linux-x64` build needs a baseline x86-64 CPU, glibc 2.36 or newer and
Git 2.46 or newer. You don't need Blood. The binary uses packed relative
relocations (`GLIBC_ABI_DT_RELR`), which require glibc 2.36.

In an empty directory, download the files for `v0.1.0`:

```sh
base=https://github.com/simoncrypta/enclos/releases/download/v0.1.0
curl -fsSLO "$base/enclos-0.1.0-linux-x64.tar.gz" &&
curl -fsSLO "$base/SHA256SUMS" &&
curl -fsSLO "$base/metadata.txt"
```

Check the source commit in `metadata.txt`. If the minimum requirements differ
from this README, use those in `metadata.txt`. Then run:

```sh
sha256sum --check --strict SHA256SUMS &&
tar -xzf enclos-0.1.0-linux-x64.tar.gz &&
install -Dm755 enclos "$HOME/.local/bin/enclos" &&
"$HOME/.local/bin/enclos" --version
```

Keep `LICENSE` with the binary when redistributing it. For automated installs,
pin the exact `enclos-VERSION-linux-x64.tar.gz` and its reviewed SHA-256.
A checksum downloaded alongside the archive only checks for corruption.

## Create a worktree

```sh
enclos create feat/search --base origin/main
enclos create fix --base 1a2b3c4
enclos create review
enclos create --existing topic
```

`enclos create BRANCH [--base REV]` prints the absolute path on stdout.
Without `--base`, it checks out a local branch if it exists or creates one
at `HEAD`. With `--base`, the branch must be new. Use a local commit or
remote-tracking ref. Enclos doesn't fetch, run checkout hooks or copy
ignored files during creation.

`enclos create --existing BRANCH` requires a local branch, not a symbolic
alias. Before switching, it locks the branch and checks the original tip.
It won't recreate a missing branch from `HEAD` or a remote. Git checks for
other worktrees using the branch, including a bisect. Don't switch another
worktree to that branch concurrently: the ref lock doesn't prevent that.

For a main checkout at `/work/app`, `feat/search` goes in `/work/app.feat-search`.
To use `/work/feat-search` instead, run `git config --local enclos.parent ..`.
The parent must exist. Relative paths start at the main checkout. Enclos
refuses occupied paths, even empty folders. Branches and paths must be UTF-8.

Creation requires Git 2.46 or newer. Enclos checks out the files before
creating and attaching a new branch in one Git transaction. If creation
fails, it removes its own clean checkout. If it finds other work (including
ignored files) or can't safely clean up, it leaves the folder and reports
the path on stderr. Wait for the command to finish before writing there:
Git can't exclude a writer during the final removal.

## Interrupt a command

Enclos uses `/proc/self/exe` to tie Git to its lifetime. Killing only enclos
stops Git, but helpers Git already started can finish. To stop them too,
signal the command's process group. Use group `SIGKILL` if they ignore
`SIGTERM`. A group signal can't reach helpers that left the group.

`SIGKILL` prevents cleanup. Earlier writes stay. Check `enclos list`, the
checkout and any locks before retrying. `create` won't reuse an occupied path.

## List worktrees

In a repository with a main checkout, run `enclos list` to see it first,
then the linked worktrees. Use `enclos list --json` in scripts. It prints
one array:

```json
[
  {"branch":"main","path":"/work/app","main":true,"detached":false,"missing":false},
  {"branch":null,"path":"/work/review","main":false,"detached":true,"missing":true}
]
```

`path` is absolute. `branch` is the local branch name or `null` for a
detached HEAD. `missing` means Git still lists the checkout but its `.git`
entry is absent, even if the worktree is locked. Both `list` and `remove`
require Git's worktree listing to be valid UTF-8.

## Remove a worktree

From another checkout of the same repository, run `enclos remove PATH`
with the linked worktree's root, not a branch name:

```sh
enclos remove --check /work/app.feat-search
enclos remove /work/app.feat-search
```

`remove --check PATH` runs the removal checks without removing files or
changing the worktree's index or registration. It exits `0` if the checks
pass, `1` on refusal (for example, a lock or local edits), and `2` if it
can't complete the checks or the usage is invalid. The check doesn't reserve
the checkout. `remove` repeats the checks and Git can still refuse.

**Ignored files go with the folder.** Save any you need first. Enclos warns
on stderr before asking Git to remove the checkout. It keeps the branch
and never forces removal. It refuses the main checkout, locked or missing
worktrees, staged or unstaged changes and untracked files. It also refuses
paths containing another worktree registered in this repository and index
flags that can hide edits, such as `assume-unchanged` and `skip-worktree`.
Both commands refuse tracked files with a `filter` attribute because even
checking their contents can run a program that writes to disk.

Enclos checks the real index for staged work. It also checks tracked files
against `HEAD` using a fresh temporary index, so restoring a timestamp
can't hide a same-size edit. Don't write to the checkout during removal.
A write can race Git's final check.

## Copy ignored files

Run `enclos copy` at the root of the linked worktree. It takes no arguments.

```sh
cd ../my-linked-worktree
enclos copy
```

Git supplies the ignored paths from the main checkout, **including secrets**
such as `.env` unless you exclude their folder. Existing files stay untouched.
Enclos preserves permissions, except that it drops setuid or setgid if the
corresponding owner or group changes. It copies symlinks as links, even when
their targets are outside the checkout. It skips nested worktrees, `.beads`,
`.bercail` and `.entire`. To skip another folder by name at any depth, run
`git config --local --add enclos.exclude build` once per name.

On btrfs and reflink-enabled XFS, files can share disk blocks until you edit
them. If cloning isn't available, enclos prints one warning and copies the
bytes. Enclos forwards Git warnings and skips sources that disappear after
Git lists them. On a copy error it names the path and exits nonzero.

Enclos builds each missing folder inside a private temporary directory,
then moves the completed folder into place without replacing anything.
If another writer creates the folder first, enclos discards its temporary
copy and adds only missing files. In existing folders it publishes files
one at a time. An error leaves previously published files in place.

A killed copy can leave a `.enclos-copy-<number>` directory visible to Git.
Enclos reserves these directory names. On rerun it reports any it encounters
but never reuses or removes them. Before removing one yourself, check its
contents and make sure no copy is still running.

Linux needs write access to move a folder between parents. For a read-only
folder, enclos moves the complete copy while it is still owner-only, then
sets the requested mode. If killed between those calls, the folder remains
owner-only. Check its permissions before sharing it; a rerun does not change
the mode of an existing folder.

## Build and test

Install [Blood](https://github.com/anomalyco/blood) and Clang 16 or newer.
`package.blood` pins the compiler version. Run the tests as a non-root user
with Git, Python 3, `cc` and `filefrag` (e2fsprogs). Set `TMPDIR` to a writable
directory on btrfs. The sharing test fails on other filesystems.

```sh
blood check
blood lint
blood build -o enclos
blood test
python3 tests/cli.py ./enclos
```

## Publish a release

The **Linux release build** workflow publishes only on a tag push that matches
`v` plus the binary's version. Manual runs build and test only.

If publishing stops, check GitHub Releases first. A rerun refuses an existing
release or draft. If the release is public, verify its files and never replace
them. If a draft remains, have the owner confirm it belongs to the failed run
and discard only that draft. Keep the tag and rerun just the failed `publish` job.

## About

An *enclos* is a fenced pasture in French. The tool is being built for [bercail](https://github.com/simoncrypta/bercail), and will work without it.

## License

[MIT](LICENSE)
