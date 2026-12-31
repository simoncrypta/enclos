# enclos

**Manage Git worktrees and copy ignored files into them.**

A worktree lets you work on another branch in a separate folder without
stashing your edits. Git leaves ignored files like `.env` behind. Enclos
can copy them from your main checkout.

## Quick start

Linux only for now. The download requires x86-64, glibc 2.36+ and Git 2.46+.

Download [enclos 0.1.0](https://github.com/simoncrypta/enclos/releases/download/v0.1.0/enclos-0.1.0-linux-x64.tar.gz) into an empty folder. From that folder, run:

```sh
tar -xzf enclos-0.1.0-linux-x64.tar.gz &&
install -Dm755 enclos "$HOME/.local/bin/enclos"
```

Make sure `~/.local/bin` is on your `PATH`.

## How it works

Start in the main checkout of a repository with at least one commit.
Create a worktree for `search`, save its path and list your worktrees:

```sh
worktree=$(enclos create search)
enclos list
```

If you want the ignored files, copy them now. **This includes secrets.**
Enclos won’t overwrite existing files.

```sh
(cd "$worktree" && enclos copy)
```

When you’re done, remove the worktree. **This deletes its ignored files**
but keeps the branch.

```sh
enclos remove "$worktree"
```

## Learn more

[Verify the download](docs/install.md) · [Command reference](docs/commands.md) ·
[Build, test and publish](docs/development.md)

## Credits and license

An *enclos* is a fenced pasture in French.
Enclos was built for [bercail](https://github.com/simoncrypta/bercail) and works on its own.

[MIT license](LICENSE).
