from contextlib import contextmanager
import os
from pathlib import Path
import subprocess
import tempfile


def git(repo, *args):
    subprocess.run(["git", "-C", repo, *args], check=True)


def copy(binary, cwd, *args, success=True, env=None):
    result = subprocess.run([binary, "copy", *args], cwd=cwd, env=env, stderr=subprocess.PIPE,
                            timeout=10, umask=0o277)
    assert (result.returncode == 0 if success else result.returncode > 0), result
    return result.stderr


@contextmanager
def checkout():
    scratch = Path(os.environ["TMPDIR"]).resolve()
    with tempfile.TemporaryDirectory(dir=scratch) as home:
        original = os.environ.copy()
        try:
            os.environ.clear()
            os.environ.update(HOME=home, TMPDIR=home, XDG_RUNTIME_DIR=home, LC_ALL="C",
                              XDG_DATA_HOME=home, XDG_CONFIG_HOME=home, XDG_STATE_HOME=home, XDG_CACHE_HOME=home,
                              PATH=os.defpath + ":/usr/sbin", GIT_CONFIG_NOSYSTEM="1",
                              GIT_CEILING_DIRECTORIES=str(scratch))
            src, dst = Path(home) / "main checkout", Path(home) / "linked"
            src.mkdir()
            git(src, "init", "-q", "-b", "main")
            git(src, "-c", "user.name=Test", "-c", "user.email=test@example.org",
                "commit", "-qm", "initial", "--allow-empty")
            git(src, "worktree", "add", "-q", "--detach", dst)
            (src / ".gitignore").write_text("cache/\n-*\n")
            (src / "cache").mkdir()
            yield src, dst
        finally:
            os.environ.clear()
            os.environ.update(original)


def executable_dir(binary, home):
    # CI's tmpfs may be mounted noexec. Keep only test tools on an executable mount.
    base = binary.parent if os.statvfs(home).f_flag & os.ST_NOEXEC else home
    return tempfile.TemporaryDirectory(dir=base)


def copy_after_listing(binary, dst, action, *, success=True):
    with executable_dir(binary, dst.parent) as tools:
        wrapper = Path(tools) / "git"
        wrapper.write_text(f"""#!/bin/sh -e
PATH=${{PATH#*:}}
for arg do
    if [ "$arg" = ls-files ]; then
        git "$@" > "$HOME/list"
        {action}
        exec cat "$HOME/list"
    fi
done
exec git "$@"
""")
        wrapper.chmod(0o700)
        env = dict(os.environ, PATH=tools + ":" + os.environ["PATH"])
        return copy(binary, dst, success=success, env=env)
