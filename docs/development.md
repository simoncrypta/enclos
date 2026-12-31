# Development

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
