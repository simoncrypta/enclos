import os
import subprocess

from helpers import copy, copy_after_listing, git


def copies_only_main_ignored_files(binary, src, dst):
    name = os.fsdecode(b"-space and\nnewline\xff")
    target = os.fsdecode(b"../../outside\n\xfe")
    (src / "cache" / target).write_text("outside the checkout")
    data = os.urandom(1024 * 1024)
    (src / name).write_bytes(data)
    (src / name).chmod(0o751)
    (src / "cache").chmod(0o750)
    for i in range(8):
        (src / "cache" / str(i)).write_bytes(b"copy too")
    (src / "cache/link").symlink_to(target)
    (src / "ordinary").touch()
    (dst / ".gitignore").write_text("ordinary\n")

    warnings = copy(binary, dst).count(b"full copy")
    assert (dst / name).is_file()
    assert (dst / name).read_bytes() == data
    assert (dst / name).stat().st_mode & 0o777 == 0o751
    assert (dst / "cache").stat().st_mode & 0o777 == 0o750
    for i in range(8):
        assert (dst / "cache" / str(i)).read_bytes() == b"copy too"
    assert os.readlink(dst / "cache/link") == target
    assert not (dst / "ordinary").exists()
    fs = subprocess.check_output(["stat", "-f", "-c%T", dst]).strip()
    if fs == b"btrfs":
        assert warnings == 0
        report = subprocess.check_output(["filefrag", "-sv", "--", name], cwd=dst)
        extents = [line for line in report.splitlines() if b".." in line]
        assert extents and all(b"shared" in line for line in extents)
    elif fs in (b"tmpfs", b"ext2/ext3"):
        assert warnings == 1


def skips_excluded_folders_and_worktrees(binary, src, dst):
    for folder in ("one", "two"):
        git(src, "config", "--local", "--add", "enclos.exclude", folder)
    for folder in (".beads", ".bercail", ".entire", "one", "two"):
        (src / "cache" / folder).mkdir()
        (src / "cache" / folder / "private").touch()
    git(src, "worktree", "add", "-q", "--detach", "cache/nested")
    (src / "cache/nested/private").touch()
    git(src, "init", "-q", "-b", "main", "cache/repo")
    (src / "cache/keep").mkdir()
    (src / "cache/keep/one").touch()

    copy(binary, dst)
    assert (dst / "cache/keep/one").is_file()
    assert os.listdir(dst / "cache") == ["keep"]


def preserves_existing_paths_and_does_not_follow_links(binary, src, dst):
    outside = src.parent / "outside"
    outside.mkdir()
    git(src, "worktree", "add", "-q", "--detach", dst / "cache/nested")
    (src / "cache/nested").mkdir()
    (dst / "cache/file").write_text("keep")
    (dst / "cache/link").symlink_to(outside / "missing")
    (dst / "cache/sub").symlink_to(outside)
    (src / "cache/sub").mkdir()
    for name in ("new", "file", "link", "sub/escaped", "nested/escaped"):
        (src / "cache" / name).write_text("replace")

    copy(binary, dst)
    assert (dst / "cache/new").is_file()
    assert (dst / "cache/file").read_text() == "keep"
    assert (dst / "cache/link").readlink() == outside / "missing"
    assert (dst / "cache/sub").readlink() == outside
    assert not os.listdir(outside)
    assert not (dst / "cache/nested/escaped").exists()


def refuses_wrong_directory_or_extra_arguments(binary, src, dst):
    (src / "cache/file").touch()
    (dst / "sub").mkdir()
    for cwd in (src.parent, src, dst / "sub"):
        copy(binary, cwd, success=False)
    copy(binary, dst, "extra", success=False)
    assert not (dst / "cache").exists()


def skips_files_that_disappear_after_listing(binary, src, dst):
    (src / "cache/gone").touch()
    for folder in ("old", "replaced", "redirected"):
        (src / "cache" / folder).mkdir()
        (src / "cache" / folder / "file").touch()
    (src.parent / "file").write_text("outside")
    (src / "cache/survivor").write_text("keep")
    copy_after_listing(binary, dst, '''cd "$HOME/main checkout/cache"
        rm gone old/file replaced/file redirected/file
        rmdir old replaced redirected
        touch replaced
        ln -s "$HOME" redirected''')
    listed = (src.parent / "list").read_bytes().split(b"\0")
    assert {b"cache/gone", b"cache/old/file", b"cache/replaced/file", b"cache/redirected/file"} <= set(listed)
    assert os.listdir(dst / "cache") == ["survivor"]
    assert (dst / "cache/survivor").read_text() == "keep"


def forwards_git_warnings_on_success(binary, src, dst):
    (src / "cache/file").write_text("keep")
    warnings = copy_after_listing(binary, dst, 'echo "warning: test warning" >&2')
    assert b"warning: test warning" in warnings
    assert (dst / "cache/file").read_text() == "keep"


def reports_git_failure(binary, src, dst):
    (src / "cache/file").touch()
    error = copy_after_listing(binary, dst, 'echo "fatal: listing failed" >&2; exit 1', success=False)
    assert b"fatal: listing failed" in error
    assert not (dst / "cache").exists()


def reports_unreadable_file_without_leaving_a_partial_copy(binary, src, dst):
    for i in range(64):
        folder = src / "cache" / f"{i:02}"
        folder.mkdir()
        if i != 47:
            (folder / "data").write_text(folder.name)
    (src / "cache/47/locked.txt").write_bytes(b"private")
    (src / "cache/47/locked.txt").chmod(0)
    (src / "cache").chmod(0o750)
    error = copy(binary, dst, success=False)
    assert b"cache/47/locked.txt" in error
    assert os.listdir(dst) == [".git"]


def copies_a_read_only_directory(binary, src, dst):
    (src / "cache/file").write_text("ready")
    (src / "cache").chmod(0o555)
    copy(binary, dst)
    assert (dst / "cache").stat().st_mode & 0o777 == 0o555
    assert (dst / "cache/file").read_text() == "ready"
    assert set(os.listdir(dst)) == {".git", "cache"}
