from contextlib import contextmanager
import os
from pathlib import Path
import signal
import socket
import subprocess

from helpers import copy, executable_dir


# Stop at a marked file's chmod or immediately before publishing the directory.
# A socket lets the test inspect the worktree before the syscall, without polling.
barrier = b"""
#define _GNU_SOURCE
#include <errno.h>
#include <stdio.h>
#include <string.h>
#include <sys/stat.h>
#include <sys/syscall.h>
#include <unistd.h>

static char stop_at(char event) {
    char reply;
    if (write(GATE, &event, 1) != 1 || read(GATE, &reply, 1) != 1) _exit(2);
    return reply;
}

int fchmod(int fd, mode_t mode) {
    if (mode == 0613) stop_at('F');
    return syscall(SYS_fchmod, fd, mode);
}

int renameat2(int from, const char *old, int to, const char *name, unsigned flags) {
    if (!strcmp(name, "cache") && flags == RENAME_NOREPLACE && stop_at('R') == 'E') {
        errno = EIO;
        return -1;
    }
    return syscall(SYS_renameat2, from, old, to, name, flags);
}
"""


@contextmanager
def paused_copy(binary, dst, *, interrupt=False, fail_rename=False, at_file=None):
    control, gate = socket.socketpair()
    with control, gate, executable_dir(binary, dst.parent) as tools:
        library = Path(tools) / "barrier.so"
        subprocess.run(["cc", "-shared", "-fPIC", f"-DGATE={gate.fileno()}", "-x", "c", "-", "-o", library],
                       input=barrier, check=True)
        env = dict(os.environ, LD_PRELOAD=str(library))
        with subprocess.Popen([binary, "copy"], cwd=dst, env=env, pass_fds=(gate.fileno(),),
                              stderr=subprocess.PIPE, umask=0o277) as proc:
            gate.close()
            control.settimeout(10)

            def wait_for(expected):
                event = control.recv(1)
                if not event:
                    raise AssertionError(("copy exited before the barrier", proc.communicate(timeout=10)[1]))
                assert event == expected, event

            try:
                if at_file:
                    wait_for(b"F")
                    at_file()
                    control.sendall(b"G")
                wait_for(b"F" if interrupt else b"R")
                yield
                if interrupt:
                    proc.kill()
                else:
                    control.sendall(b"E" if fail_rename else b"G")
                error = proc.communicate(timeout=10)[1]
                if fail_rename:
                    assert proc.returncode > 0 and b"cache" in error, error
                else:
                    assert proc.returncode == (-signal.SIGKILL if interrupt else 0), error
            finally:
                if proc.poll() is None:
                    proc.kill()


def interrupted_copy_leaves_a_private_orphan_and_reruns_safely(binary, src, dst):
    (src / "cache/file").write_text("original")
    (src / "cache/file").chmod(0o613)
    with paused_copy(binary, dst, interrupt=True):
        assert not (dst / "cache").exists()
    orphan, = dst.glob(".enclos-copy-*")
    assert orphan.name.removeprefix(".enclos-copy-").isdecimal()
    assert orphan.stat().st_mode & 0o777 == 0o700
    status = subprocess.check_output(["git", "status", "--porcelain"], cwd=dst)
    assert status == b"?? " + os.fsencode(orphan.name) + b"/\n", status

    stale = orphan / "tree/file"
    stale.write_text("untrusted")
    warnings = copy(binary, dst)
    assert os.fsencode(orphan.name) in warnings, warnings
    assert stale.read_text() == "untrusted"
    assert (dst / "cache/file").read_text() == "original"
    assert set(os.listdir(dst)) == {".git", "cache", orphan.name}


def competing_copies_publish_only_a_complete_tree(binary, src, dst):
    (src / "cache/file").write_text("ready")
    (src / "cache").chmod(0o755)
    with paused_copy(binary, dst):
        wrapper, = dst.glob(".enclos-copy-*")
        assert wrapper.stat().st_mode & 0o777 == 0o700
        assert (wrapper / "tree").stat().st_mode & 0o777 == 0o755
        assert (wrapper / "tree/file").read_text() == "ready"
        assert not (dst / "cache").exists()
        copy(binary, dst)
        assert (wrapper / "tree/file").read_text() == "ready"
        winner = (dst / "cache").stat()
        assert (dst / "cache/file").read_text() == "ready"
    assert (dst / "cache").stat().st_ino == winner.st_ino
    assert (dst / "cache").stat().st_mode & 0o777 == 0o755
    assert set(os.listdir(dst)) == {".git", "cache"}


def merges_when_a_destination_appears_during_copy(binary, src, dst):
    outside = src.parent / "outside"
    outside.mkdir()
    (src / "cache/sub").mkdir()
    for name in ("file", "new", "sub/escaped"):
        (src / "cache" / name).write_text("source")
    with paused_copy(binary, dst):
        (dst / "cache").mkdir()
        (dst / "cache/file").write_text("winner")
        (dst / "cache/sub").symlink_to(outside)
    assert (dst / "cache/file").read_text() == "winner"
    assert (dst / "cache/sub").readlink() == outside
    assert not os.listdir(outside)
    assert (dst / "cache/new").read_text() == "source"
    assert set(os.listdir(dst / "cache")) == {"file", "new", "sub"}
    assert set(os.listdir(dst)) == {".git", "cache"}


def failed_publish_cleans_read_only_subtrees(binary, src, dst):
    (src / ".gitignore").write_text("cache/readonly/\n")
    (src / "cache/ordinary").touch()
    (src / "cache/readonly").mkdir()
    (src / "cache/readonly/data").write_text("keep")
    (src / "cache/readonly").chmod(0o555)
    with paused_copy(binary, dst, fail_rename=True):
        wrapper, = dst.glob(".enclos-copy-*")
        assert os.listdir(wrapper / "tree") == ["readonly"]
        assert (wrapper / "tree/readonly").stat().st_mode & 0o777 == 0o555
        assert (wrapper / "tree/readonly/data").read_text() == "keep"
    assert os.listdir(dst) == [".git"]


def merges_after_staging_an_execute_only_subdirectory(binary, src, dst):
    (src / "cache").chmod(0o755)
    nested = src / "cache/nested"
    nested.mkdir()
    (nested / "file").write_text("ready")
    (nested / "file").chmod(0o613)
    with paused_copy(binary, dst, at_file=lambda: nested.chmod(0o100)):
        wrapper, = dst.glob(".enclos-copy-*")
        assert (wrapper / "tree").stat().st_mode & 0o777 == 0o755
        assert (wrapper / "tree/nested").stat().st_mode & 0o777 == 0o100
        nested.chmod(0o755)
        # The merge copies the file again. Don't stop at a second chmod.
        (nested / "file").chmod(0o644)
        (dst / "cache").mkdir()
        (dst / "cache/sentinel").write_text("winner")
    assert (dst / "cache/sentinel").read_text() == "winner"
    assert (dst / "cache/nested/file").read_text() == "ready"
    assert set(os.listdir(dst)) == {".git", "cache"}
