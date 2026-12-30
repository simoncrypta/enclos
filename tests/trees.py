import json
import os
from pathlib import Path
import re
import subprocess

from create import output
from helpers import executable_dir, git


def run(binary, cwd, *args, code=0):
    result = subprocess.run([binary, *args], cwd=cwd, capture_output=True, timeout=10)
    assert result.returncode == code, result
    if code:
        assert not result.stdout and result.stderr, result
    return result


def registrations(cwd):
    return output(cwd, "worktree", "list", "--porcelain", "-z")


def index_state(dst):
    index = Path(os.fsdecode(output(dst, "rev-parse", "--git-path", "index")[:-1]))
    stat = index.stat()
    return index.read_bytes(), stat.st_ino, stat.st_mtime_ns, stat.st_ctime_ns


def refuses_removal(binary, cwd, target):
    before = registrations(cwd)
    run(binary, cwd, "remove", "--check", target, code=1)
    assert registrations(cwd) == before
    result = run(binary, cwd, "remove", target, code=1)
    assert registrations(cwd) == before
    return result


def commit(dst, file):
    git(dst, "add", file)
    git(dst, "-c", "user.name=Test", "-c", "user.email=test@example.org", "commit", "-qm", "work")


def reports_version_without_git(binary, src, dst):
    os.environ["PATH"] = ""
    result = run(binary, src.parent, "--version")
    source = Path(__file__).resolve().parents[1] / "src/main.blood"
    version, = re.findall(r'^priv const VERSION: str = "([^"]+)"$', source.read_text(), re.M)
    assert result.stdout == f"enclos {version}\n".encode() and not result.stderr, result
    run(binary, src.parent, "--version", "extra", code=2)


def lists_registered_trees(binary, src, dst):
    other = src.parent / 'other "path"\nnext'
    git(src, "worktree", "add", "-q", "-b", "topic/nested", other)
    git(src, "worktree", "lock", "--reason", "gone\ndetached", other)
    other.rename(src.parent / "moved")
    expected = [
        dict(branch="main", path=str(src), main=True, detached=False, missing=False),
        dict(branch=None, path=str(dst), main=False, detached=True, missing=False),
        dict(branch="topic/nested", path=str(other), main=False, detached=False, missing=True),
    ]
    assert json.loads(run(binary, dst, "list", "--json").stdout) == expected
    paths = [json.dumps(row["path"], ensure_ascii=False) for row in expected]
    assert run(binary, src, "list").stdout.decode().splitlines() == [
        f"main\tmain\t{paths[0]}", f"linked\t(detached)\t{paths[1]}",
        f"linked\ttopic/nested\t{paths[2]} (missing)",
    ]
    run(binary, src, "list", "--extra", code=2)


def removes_only_the_checkout(binary, src, dst):
    git(dst, "switch", "-qc", "keep")
    (dst / ".gitignore").write_text("cache/\n")
    commit(dst, ".gitignore")
    (dst / "cache").mkdir()
    (dst / "cache/ignored").write_text("keep")
    (dst / "empty").mkdir()
    os.utime(dst / ".gitignore", (100, 100))  # A status refresh would rewrite the index.
    index = index_state(dst)
    trees = registrations(src)
    result = run(binary, src, "remove", "--check", "../linked")
    assert not result.stdout and not result.stderr
    assert index_state(dst) == index and registrations(src) == trees
    assert (dst / "cache/ignored").read_text() == "keep" and (dst / "empty").is_dir()
    result = run(binary, src, "remove", "../linked")
    assert b"ignored" in result.stderr and not result.stdout
    assert not dst.exists() and src.is_dir()
    git(src, "show-ref", "--verify", "--quiet", "refs/heads/keep")
    assert len(json.loads(run(binary, src, "list", "--json").stdout)) == 1


def refuses_non_roots_and_locked_trees(binary, src, dst):
    alias = src.parent / "alias"
    alias.symlink_to(dst)
    (dst / "sub").mkdir()
    refuses_removal(binary, dst, src)
    for target in (dst.name, src.parent, dst / "sub", alias, ""):
        refuses_removal(binary, src, target)
    refuses_removal(binary, dst, ".")
    run(binary, src, "remove", "--force", code=2)
    run(binary, src, "remove", "--force", dst, code=2)
    run(binary, src, "remove", "--check", code=2)
    run(binary, src, "remove", "--check", dst, "extra", code=2)
    git(src, "worktree", "lock", dst)
    refuses_removal(binary, src, dst)
    git(src, "worktree", "unlock", dst)
    git(src, "worktree", "lock", "--reason", "in use", dst)
    refuses_removal(binary, src, dst)
    assert (dst / ".git").is_file() and (src / ".git").is_dir()
    dst.rename(src.parent / "moved")
    refuses_removal(binary, src, dst)
    assert json.loads(run(binary, src, "list", "--json").stdout)[1]["missing"]


def refuses_untracked_and_uncommitted_work(binary, src, dst):
    git(src, "config", "status.showUntrackedFiles", "no")
    folder = dst / "folder"
    folder.mkdir()
    file = folder / "work"
    file.write_text("keep")
    refuses_removal(binary, src, dst)
    git(dst, "add", "folder")
    refuses_removal(binary, src, dst)
    commit(dst, "folder")
    file.write_text("changed")
    refuses_removal(binary, src, dst)
    assert file.read_text() == "changed"


def refuses_same_size_edit_with_restored_mtime(binary, src, dst):
    file = dst / "tracked"
    file.write_text("old")
    os.utime(file, (100, 100))
    commit(dst, "tracked")
    file.write_text("new")
    os.utime(file, (100, 100))
    original = index_state(dst)
    scratch = src / "scratch"
    scratch.mkdir()
    os.environ["TMPDIR"] = scratch.name
    result = refuses_removal(binary, src, dst)
    assert b"uncommitted" in result.stderr and b"ignored" not in result.stderr
    assert file.read_text() == "new" and index_state(dst) == original
    assert not list(scratch.iterdir())
    file.write_text("old")
    run(binary, src, "remove", dst)
    assert not dst.exists() and not list(scratch.iterdir())


def refuses_replaced_and_nested_trees(binary, src, dst):
    (src / ".git/info/exclude").write_text("cache/\n")
    nested = dst / "cache/child"
    git(src, "worktree", "add", "-q", "--detach", nested)
    refuses_removal(binary, src, dst)
    assert (nested / ".git").is_file()
    nested.rename(src.parent / "saved")
    nested.mkdir()
    git(nested, "init", "-q", "-b", "main")
    refuses_removal(binary, src, nested)
    assert (nested / ".git").is_dir()


def refuses_filters_without_running_them(binary, src, dst):
    (dst / ".gitattributes").write_text("tracked filter=cache\n")
    (dst / "tracked").write_text("contents")
    commit(dst, ".")
    git(src, "config", "filter.cache.clean", 'tee "$HOME/filter-cache"')
    refuses_removal(binary, src, dst)
    assert not (src.parent / "filter-cache").exists()


def refuses_submodule_storage(binary, src, dst):
    modules = Path(os.fsdecode(output(dst, "rev-parse", "--git-path", "modules")[:-1]))
    modules.mkdir()
    refuses_removal(binary, src, dst)
    assert modules.is_dir()


def refuses_redirected_checkout(binary, src, dst):
    other = src.parent / "other"
    git(src, "worktree", "add", "-q", "--detach", other)
    redirected = (other / ".git").read_bytes()
    (dst / ".git").write_bytes(redirected)
    refuses_removal(binary, src, dst)
    assert (dst / ".git").is_file() and (other / ".git").is_file()
    assert (dst / ".git").read_bytes() == (other / ".git").read_bytes() == redirected


def rechecks_dirty_state_at_removal(binary, src, dst):
    git(src, "config", "status.showUntrackedFiles", "no")
    with executable_dir(binary, dst.parent) as tools:
        wrapper = Path(tools) / "git"
        wrapper.write_text('''#!/bin/sh -e
PATH=${PATH#*:}
for arg do
    if [ "$arg" = remove ]; then touch "$HOME/linked/new"; fi
done
exec git "$@"
''')
        wrapper.chmod(0o700)
        os.environ["PATH"] = tools + ":" + os.environ["PATH"]
        run(binary, src, "remove", dst, code=1)
    assert (dst / "new").is_file()


def reports_unreadable_tracked_file(binary, src, dst):
    tracked = dst / "tracked\nfile"
    tracked.write_text("unchanged")
    commit(dst, tracked.name)
    before = index_state(dst)
    tracked.chmod(0)
    try:
        assert not os.access(tracked, os.R_OK)
        result = run(binary, src, "remove", "--check", dst, code=2)
        assert b"Permission denied" in result.stderr
        run(binary, src, "remove", dst, code=1)
        assert index_state(dst) == before
    finally:
        tracked.chmod(0o644)
    run(binary, src, "remove", "--check", dst)
    assert tracked.read_text() == "unchanged"


def refuses_uncertain_status(binary, src, dst):
    folder = dst / "private"
    folder.mkdir()
    (folder / "work").touch()
    folder.chmod(0)
    try:
        trees = registrations(src)
        result = run(binary, src, "remove", "--check", dst, code=2)
        assert b"Permission denied" in result.stderr and registrations(src) == trees
        result = run(binary, src, "remove", dst, code=1)
        assert b"Permission denied" in result.stderr
        assert (dst / ".git").is_file()
    finally:
        if folder.exists():
            folder.chmod(0o700)
    assert (folder / "work").is_file()


def refuses_hidden_changes(binary, src, dst):
    file = dst / "tracked"
    file.write_text("original")
    commit(dst, "tracked")
    for flag in ("assume-unchanged", "skip-worktree"):
        git(dst, "update-index", "--" + flag, "tracked")
        file.write_text("hidden")
        refuses_removal(binary, src, dst)
        assert file.read_text() == "hidden"
        git(dst, "update-index", "--no-" + flag, "tracked")
    git(dst, "add", "tracked")
    file.write_text("original")
    os.environ["GIT_INDEX_FILE"] = str(src.parent / "other-index")
    git(dst, "read-tree", "HEAD")
    refuses_removal(binary, src, dst)
    assert (dst / ".git").is_file()


def refuses_case_collisions(binary, src, dst):
    (dst / "tracked").touch()
    commit(dst, "tracked")
    git(src, "config", "core.ignoreCase", "true")
    (dst / "TRACKED").write_text("mine")
    refuses_removal(binary, src, dst)
    assert (dst / "TRACKED").read_text() == "mine"


def refuses_hidden_mode_changes(binary, src, dst):
    file = dst / "tracked"
    file.touch()
    commit(dst, "tracked")
    git(src, "config", "core.fileMode", "false")
    file.chmod(0o755)
    refuses_removal(binary, src, dst)
    assert file.stat().st_mode & 0o100


def refuses_changes_hidden_by_fsmonitor(binary, src, dst):
    with executable_dir(binary, dst.parent) as tools:
        monitor = Path(tools) / "stale"
        monitor.write_text("#!/bin/sh\nprintf 'token\\0'\n")
        monitor.chmod(0o700)
        git(src, "config", "core.fsmonitor", monitor)
        file = dst / "tracked"
        file.write_text("original")
        commit(dst, "tracked")
        git(dst, "status", "--porcelain")
        file.write_text("mine")
        refuses_removal(binary, src, dst)
        assert file.read_text() == "mine"


def refuses_lossy_path_matches(binary, src, dst):
    target = src.parent / "\ufffd"
    git(src, "worktree", "move", dst, target)
    invalid = os.fsencode(src.parent) + b"/\xff"
    run(binary, src, "remove", "--check", invalid, code=2)
    run(binary, src, "remove", "--check", b"-\xff", code=2)
    run(binary, src, "remove", "--check", target, b"\xff", code=2)
    run(binary, src, "remove", invalid, code=1)
    assert (target / ".git").is_file()
