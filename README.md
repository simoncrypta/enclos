# enclos

Create Git worktrees on Linux and copy ignored files into them.

## Create a worktree

```sh
enclos create feat/search --base origin/main
enclos create fix --base 1a2b3c4
enclos create review
```

`enclos create BRANCH [--base REV]` prints the absolute path on stdout.
Without `--base`, it checks out a local branch if it exists or creates one
at `HEAD`. With `--base`, the branch must be new. Use a local commit or
remote-tracking ref. Enclos doesn't fetch, run checkout hooks or copy
ignored files during creation.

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

## Roadmap

`list` and `remove` are planned.

An *enclos* is a fenced pasture in French. The tool is being built for [bercail](https://github.com/simoncrypta/bercail), and will work without it.

## License

[MIT](LICENSE)
