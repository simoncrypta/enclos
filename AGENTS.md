Build with `blood build -o enclos` using the toolchain pinned in `package.blood`.
Run `blood check`, `blood lint`, `blood test` and `python3 tests/cli.py ./enclos`
as a non-root user with `TMPDIR` on btrfs. Test only in disposable repositories.
`src/main.blood` handles Git and the CLI. Keep platform calls in `src/linux.blood`,
traversal in `src/linux_walk.blood` and publication in `src/linux_stage.blood`.
`src/linux_tests.blood` checks sharing and modes. `tests/cli.py` runs the CLI cases.
