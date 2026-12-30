import os
from pathlib import Path
import subprocess

from helpers import executable_dir, git


def output(repo, *args):
    return subprocess.check_output(["git", "-C", repo, *args])


def create(binary, cwd, *args, success=True):
    result = subprocess.run([binary, "create", *args], cwd=cwd, capture_output=True, timeout=10)
    assert result.returncode == (0 if success else 1), result
    if not success:
        assert not result.stdout and result.stderr
    return result


def creates_from_commit_and_remote_without_extra_branches(binary, src, dst):
    base = output(src, "rev-parse", "HEAD")
    git(src, "update-ref", "refs/remotes/origin/main", "HEAD")
    git(src, "-c", "user.name=Test", "-c", "user.email=test@example.org",
        "commit", "--allow-empty", "-qm", "second")
    for branch, rev in [("feat/x", base.strip()), ("remote", "origin/main")]:
        path = src.with_name(src.name + "." + branch.replace("/", "-"))
        assert create(binary, src, branch, "--base", rev).stdout == os.fsencode(path) + b"\n"
        assert output(path, "rev-parse", "HEAD") == base
        assert output(path, "symbolic-ref", "HEAD") == f"refs/heads/{branch}\n".encode()
    assert output(src, "branch", "--format=%(refname:short)").splitlines() == [b"feat/x", b"main", b"remote"]


def checks_out_existing_branch_in_configured_parent(binary, src, dst):
    git(src, "branch", "pr")
    git(src, "config", "enclos.parent", "..")
    path = src.parent / "pr"
    create(binary, dst, "pr", "--base", "HEAD", success=False)
    assert not path.exists()
    assert create(binary, dst, "pr").stdout == os.fsencode(path) + b"\n"
    assert output(path, "symbolic-ref", "HEAD") == b"refs/heads/pr\n"


def requires_an_existing_local_branch(binary, src, dst):
    git(src, "update-ref", "refs/remotes/origin/topic", "HEAD")
    trees = output(src, "worktree", "list", "--porcelain")
    path = Path(str(src) + ".topic")
    create(binary, src, "--existing", "topic", success=False)
    assert not path.exists() and not output(src, "branch", "--list", "topic")
    assert output(src, "worktree", "list", "--porcelain") == trees
    git(src, "branch", "topic")
    git(src, "-c", "user.name=Test", "-c", "user.email=test@example.org",
        "commit", "--allow-empty", "-qm", "advance main")
    assert create(binary, src, "--existing", "topic").stdout == os.fsencode(path) + b"\n"
    assert output(path, "symbolic-ref", "HEAD") == b"refs/heads/topic\n"
    assert output(path, "rev-parse", "HEAD") == output(src, "rev-parse", "HEAD^")


def refuses_a_branch_that_changes_during_create(binary, src, dst):
    git(src, "-c", "user.name=Test", "-c", "user.email=test@example.org",
        "commit", "--allow-empty", "-qm", "second")
    git(src, "branch", "topic")
    trees = output(src, "worktree", "list", "--porcelain")
    with executable_dir(binary, src.parent) as tools:
        wrapper = Path(tools) / "git"
        wrapper.write_text('''#!/bin/sh -e
PATH=${PATH#*:}
case " $* " in *" worktree add "*) git update-ref "$CHANGE" refs/heads/topic HEAD^ ;; esac
exec git "$@"
''')
        wrapper.chmod(0o700)
        os.environ["PATH"] = tools + ":" + os.environ["PATH"]
        for change, expected in [("--no-deref", output(src, "rev-parse", "HEAD^")), ("-d", b"")]:
            os.environ["CHANGE"] = change
            create(binary, src, "--existing", "topic", success=False)
            assert not Path(str(src) + ".topic").exists()
            assert output(src, "worktree", "list", "--porcelain") == trees
            assert output(src, "branch", "--format=%(objectname)", "--list", "topic") == expected


def refuses_alias_to_occupied_branch(binary, src, dst):
    git(src, "symbolic-ref", "refs/heads/topic", "refs/heads/main")
    trees = output(src, "worktree", "list", "--porcelain")
    create(binary, src, "--existing", "topic", success=False)
    assert output(src, "worktree", "list", "--porcelain") == trees
    assert output(src, "symbolic-ref", "refs/heads/topic") == b"refs/heads/main\n"


def refuses_branch_replaced_by_alias(binary, src, dst):
    git(src, "branch", "topic")
    git(src, "branch", "other")
    git(src, "-c", "user.name=Test", "-c", "user.email=test@example.org",
        "commit", "--allow-empty", "-qm", "advance main")
    trees = output(src, "worktree", "list", "--porcelain")
    with executable_dir(binary, src.parent) as tools:
        wrapper = Path(tools) / "git"
        wrapper.write_text('''#!/bin/sh -e
PATH=${PATH#*:}
case " $* " in
    *" checkout-index "*) git symbolic-ref refs/heads/topic refs/heads/other ;;
    *" switch "*) git update-ref refs/heads/other HEAD ;;
esac
exec git "$@"
''')
        wrapper.chmod(0o700)
        os.environ["PATH"] = tools + ":" + os.environ["PATH"]
        create(binary, src, "--existing", "topic", success=False)
        assert not Path(str(src) + ".topic").exists()
        assert output(src, "worktree", "list", "--porcelain") == trees
        assert output(src, "symbolic-ref", "refs/heads/topic") == b"refs/heads/other\n"
        assert output(src, "rev-parse", "other") == output(src, "rev-parse", "HEAD^")


def respects_branch_reserved_by_bisect(binary, src, dst):
    git(dst, "switch", "-qc", "topic")
    for n in range(3):
        git(dst, "-c", "user.name=Test", "-c", "user.email=test@example.org",
            "commit", "--allow-empty", "-qm", str(n))
    git(dst, "bisect", "start", "HEAD", "HEAD~3")
    trees = output(src, "worktree", "list", "--porcelain")
    create(binary, src, "--existing", "topic", success=False)
    assert not Path(str(src) + ".topic").exists()
    assert output(src, "worktree", "list", "--porcelain") == trees


def refuses_collisions_and_bad_inputs(binary, src, dst):
    path = Path(str(src) + ".a-b")
    path.mkdir()
    create(binary, src, "a/b", success=False)
    assert path.is_dir() and not list(path.iterdir())
    path.rmdir()
    create(binary, src, "a/b")
    for args in [("a-b",), ("main",), ("--detach",), (b"bad\xff",), ("bad", "--base", "absent")]:
        create(binary, src, *args, success=False)
    assert output(path, "symbolic-ref", "HEAD") == b"refs/heads/a/b\n"
    assert output(src, "branch", "--format=%(refname:short)").splitlines() == [b"a/b", b"main"]
    assert list(src.parent.glob(src.name + ".*")) == [path]


def filtered_checkout(src, smudge):
    (src / ".gitattributes").write_text("z filter=probe\n")
    (src / "z").write_text("last\n")
    git(src, "add", ".gitignore", ".gitattributes", "z")
    git(src, "-c", "user.name=Test", "-c", "user.email=test@example.org", "commit", "-qm", "filter")
    git(src, "config", "filter.probe.required", "true")
    git(src, "config", "filter.probe.clean", "cat")
    git(src, "config", "filter.probe.smudge", smudge)


def rolls_back_partial_checkout_and_keeps_existing_branch(binary, src, dst):
    filtered_checkout(src, "false")
    git(src, "branch", "topic")
    trees = output(src, "worktree", "list", "--porcelain")
    create(binary, src, "topic", success=False)
    assert not Path(str(src) + ".topic").exists()
    assert output(src, "worktree", "list", "--porcelain") == trees
    assert output(src, "rev-parse", "topic") == output(src, "rev-parse", "HEAD")


def preserves_competing_branch_and_ignored_work(binary, src, dst):
    filtered_checkout(src, "git branch rival HEAD^ && mkdir cache && echo mine >cache/file && cat")
    path = Path(str(src) + ".rival")
    result = create(binary, src, "rival", success=False)
    assert os.fsencode(path) in result.stderr
    assert (path / "cache/file").read_text() == "mine\n"
    assert output(src, "rev-parse", "rival") == output(src, "rev-parse", "HEAD^")


def keeps_checkout_when_git_cannot_inspect_it(binary, src, dst):
    filtered_checkout(src, "mkdir private; echo mine >private/file; chmod 000 private; exit 1")
    path = Path(str(src) + ".partial")
    try:
        result = create(binary, src, "partial", success=False)
        assert os.fsencode(path) in result.stderr
        assert (path / ".git").is_file()
    finally:
        if (path / "private").exists():
            (path / "private").chmod(0o700)
    assert (path / "private/file").read_text() == "mine\n"


def preserves_tracked_edit_despite_ignore_stat(binary, src, dst):
    git(src, "config", "core.ignoreStat", "true")
    filtered_checkout(src, "git branch rival HEAD^ && echo mine >.gitignore && cat")
    path = Path(str(src) + ".rival")
    result = create(binary, src, "rival", success=False)
    assert os.fsencode(path) in result.stderr and (path / ".git").is_file()
    assert (path / ".gitignore").read_text() == "mine\n"
    assert output(src, "rev-parse", "rival") == output(src, "rev-parse", "HEAD^")


def never_recreates_a_vanished_branch_from_a_remote(binary, src, dst):
    git(src, "remote", "add", "origin", ".")
    git(src, "update-ref", "refs/remotes/origin/topic", "HEAD")
    git(src, "branch", "topic")
    with executable_dir(binary, src.parent) as tools:
        wrapper = Path(tools) / "git"
        wrapper.write_text('''#!/bin/sh -e
PATH=${PATH#*:}
case " $* " in *" worktree add "*) git branch -d topic ;; esac
exec git "$@"
''')
        wrapper.chmod(0o700)
        os.environ["PATH"] = tools + ":" + os.environ["PATH"]
        create(binary, src, "topic", success=False)
    assert not Path(str(src) + ".topic").exists()
    assert not output(src, "branch", "--list", "topic")


def rolls_back_failed_branch_creation(binary, src, dst):
    trees = output(src, "worktree", "list", "--porcelain")
    (src / ".git/refs/heads/busy.lock").touch()
    create(binary, src, "busy", success=False)
    assert not Path(str(src) + ".busy").exists()
    assert output(src, "worktree", "list", "--porcelain") == trees
    assert output(src, "branch", "--format=%(refname:short)").strip() == b"main"
