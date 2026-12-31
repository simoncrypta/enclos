# Install the Linux archive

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
from those above, use the ones in `metadata.txt`. Then run:

```sh
sha256sum --check --strict SHA256SUMS &&
tar -xzf enclos-0.1.0-linux-x64.tar.gz &&
install -Dm755 enclos "$HOME/.local/bin/enclos" &&
"$HOME/.local/bin/enclos" --version
```

Keep `LICENSE` with the binary when redistributing it. For automated installs,
pin the exact `enclos-VERSION-linux-x64.tar.gz` and its reviewed SHA-256.
A checksum downloaded alongside the archive only checks for corruption.
