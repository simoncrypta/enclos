# enclos

Copy ignored files from the main Git checkout into a linked worktree on Linux.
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

`create`, `list` and `remove` are planned. Only `copy` is available today.

An *enclos* is a fenced pasture in French. The tool is being built for [bercail](https://github.com/simoncrypta/bercail), and will work without it.

## License

[MIT](LICENSE)
