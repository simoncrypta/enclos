# enclos

Git worktrees for coding agents, on Linux. Written in [Blood](https://github.com/anomalyco/blood).

**Nothing to install yet.** The first version will have four commands:

- `create`: make a branch and its worktree
- `copy`: bring over ignored files such as `node_modules`, sharing disk blocks where the filesystem can
- `list`: show worktrees as text or JSON
- `remove`: delete a worktree, but never one with uncommitted work

An *enclos* is a fenced pasture in French. The tool is being built for [bercail](https://github.com/simoncrypta/bercail), and will work without it.

## License

[MIT](LICENSE)
