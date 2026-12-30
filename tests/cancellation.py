import os
from pathlib import Path
import signal
import socket
import subprocess

from create import filtered_checkout, output
from helpers import executable_dir


# Hold the direct Git process or a real checkout filter until enclos exits.
# Leave the socket open across exec: EOF means even a late update-ref finished.
barrier = '''#!/usr/bin/python3 -B
import os, sys
from pathlib import Path

os.environ["PATH"] = os.defpath
target = os.environ["DELAY"]
if target == "smudge" or target in sys.argv:
    fd = int(os.environ["GATE"])
    os.write(fd, b"R")
    if os.read(fd, 1) != b"G":
        sys.exit(1)
    (Path.home() / "late").touch()
    if target == "smudge":
        sys.exit(0)
os.execvp("git", sys.argv)
'''


def cancel(binary, src, target, sig, group):
    branch = f"{target}-{sig.name}-{'group' if group else 'pid'}"
    control, gate = socket.socketpair()
    with control, gate, executable_dir(binary, src.parent) as tools:
        wrapper = Path(tools) / ("smudge" if target == "smudge" else "git")
        wrapper.write_text(barrier)
        wrapper.chmod(0o700)
        env = dict(os.environ, PATH=tools + ":" + os.defpath, DELAY=target, GATE=str(gate.fileno()))
        with subprocess.Popen([binary, "create", branch], cwd=src, env=env, start_new_session=True,
                              pass_fds=(gate.fileno(),)) as proc:
            gate.close()
            control.settimeout(10)
            try:
                assert control.recv(1) == b"R", branch
                (os.killpg if group else os.kill)(proc.pid, sig)
                assert proc.wait(timeout=10) == -sig, branch
                try:
                    control.sendall(b"G")
                    assert control.recv(1) == b"", branch
                except (BrokenPipeError, ConnectionResetError):
                    pass
            finally:
                if proc.poll() is None:
                    os.killpg(proc.pid, signal.SIGKILL)
    refs = output(src, "branch", "--list", branch)
    assert not refs, ("branch created after cancellation", refs)
    assert not (src.parent / "late").exists(), branch


def stops_update_ref_on_cancellation(binary, src, dst):
    for sig in (signal.SIGTERM, signal.SIGKILL):
        for group in (False, True):
            cancel(binary, src, "update-ref", sig, group)


def stops_captured_git_on_kill(binary, src, dst):
    for group in (False, True):
        cancel(binary, src, "checkout-index", signal.SIGKILL, group)


def group_cancellation_stops_git_filter(binary, src, dst):
    filtered_checkout(src, "smudge")
    for sig in (signal.SIGTERM, signal.SIGKILL):
        cancel(binary, src, "smudge", sig, group=True)
