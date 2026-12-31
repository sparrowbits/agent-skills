"""Bounded offline child processes for trusted, frozen test plans on macOS."""

import hashlib
import json
import os
import platform
import re
import selectors
import shutil
import signal
import subprocess
import tempfile
import time
from contextlib import contextmanager
from pathlib import Path


def require(condition, message):
    if not condition:
        raise ValueError(message)


def digest(data):
    return hashlib.sha256(data).hexdigest()


ROOT = Path(__file__).resolve().parent
SB = Path("/usr/bin/sandbox-exec")
BASE = Path("/private/tmp")
CAP = 64 * 1024


def check_host():
    require(
        platform.system() == "Darwin" and SB.is_file() and BASE.is_dir(),
        "需要 macOS sandbox-exec，拒绝降级为直接执行",
    )
    executable = shutil.which("node")
    require(bool(executable), "需要已有 Node.js")
    return Path(executable).resolve(strict=True)


def write(path, data):
    with path.open("xb") as out:
        out.write(data)


@contextmanager
def temporary():
    check_host()
    with tempfile.TemporaryDirectory(prefix="ke-observer-", dir=BASE) as name:
        yield Path(name)


def profile(work, node):
    require(
        work.is_relative_to(BASE)
        and work == work.resolve()
        and re.fullmatch(r"/private/tmp/ke-observer-[a-z0-9_]+/job", str(work)),
        "未授权工作目录",
    )
    # Deny reads of user data and peer jobs; retain OS runtime access needed by dyld.
    sub = lambda p: "(subpath " + json.dumps(str(p)) + ")"
    deny = [
        "/Users",
        "/Volumes",
        "/private/tmp",
        "/private/var/folders",
        "/private/var/root",
        "/private/var/tmp",
        "/opt",
        "/usr/local",
        "/Library/Application Support",
        "/Network",
    ]
    allow = [work, node]
    writes = [work / "tmp"]
    return "\n".join(
        [
            "(version 1)",
            "(allow default)",
            "(deny network*)",
            "(deny file-write*)",
            "(deny file-read* " + " ".join(map(sub, deny)) + ")",
            "(allow file-read-metadata)",
            "(allow file-read* " + " ".join(map(sub, allow)) + ")",
            "(allow file-write* "
            + " ".join(map(sub, writes))
            + ' (literal "/dev/null"))',
        ]
    )


def env(work, node):
    return {
        "HOME": str(work / "tmp"),
        "TMPDIR": str(work / "tmp") + "/",
        "PATH": str(node.parent) + ":/usr/bin:/bin",
        "LANG": "en_US.UTF-8",
        "USER": "observer",
        "LOGNAME": "observer",
        "CI": "1",
        "NO_COLOR": "1",
        "TERM": "dumb",
        "TZ": "UTC",
        "npm_config_offline": "true",
        "COREPACK_ENABLE_NETWORK": "0",
        "GIT_OPTIONAL_LOCKS": "0",
    }


def stop_group(proc):
    # Reap the leader before a second signal. Darwin returns EPERM for a
    # group containing only a zombie. Still clean up surviving group members.
    try:
        os.killpg(proc.pid, signal.SIGTERM)
    except ProcessLookupError:
        proc.wait(timeout=6)
        return
    except PermissionError:
        if proc.poll() is None:
            raise
    try:
        proc.wait(timeout=0.35)
    except subprocess.TimeoutExpired:
        pass
    try:
        os.killpg(proc.pid, signal.SIGKILL)
    except ProcessLookupError:
        pass
    except PermissionError:
        if proc.poll() is None:
            raise
    proc.wait(timeout=6)


def run(work, node, args, timeout=120, cap=CAP):
    """No shell, no stdin, no inherited ambient env. Kill only this new process group."""
    sb = profile(work, node)
    start = time.monotonic()
    cmd = [str(SB), "-p", sb, str(node), *args]
    output = bytearray()
    state = "done"
    child_env = env(work, node)
    proc = subprocess.Popen(
        cmd,
        cwd=work,
        env=child_env,
        start_new_session=True,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        close_fds=True,
    )
    try:
        with selectors.DefaultSelector() as sel:
            sel.register(proc.stdout, selectors.EVENT_READ)
            while True:
                remain = timeout - (time.monotonic() - start)
                if remain <= 0:
                    state = "timeout"
                    break
                if not sel.select(min(remain, 0.5)):
                    continue
                part = os.read(proc.stdout.fileno(), 65536)
                if not part:
                    try:
                        proc.wait(timeout=max(0.01, remain))
                    except subprocess.TimeoutExpired:
                        state = "timeout"
                    break
                output.extend(part)
                if len(output) > cap:
                    del output[cap:]
                    state = "error"
                    break
    finally:
        proc.stdout.close()
        stop_group(proc)
    body = bytes(output)
    receipt = {
        "status": state,
        "exit": proc.returncode,
        "seconds": round(time.monotonic() - start, 3),
        "output_sha256": digest(body),
        "profile_sha256": digest(sb.encode()),
        "command": ["node", *args],
    }
    return receipt, body


def job(root):
    work = root / "job"
    work.mkdir()
    (work / "tmp").mkdir()
    return work


def probe(node):
    with temporary() as root:
        work = job(root)
        write(work / "fixed", b"stable")
        write(root / "sibling", b"private")
        write(work / "isolation.cjs", (ROOT / "isolation.cjs").read_bytes())
        receipt, body = run(work, node, ["isolation.cjs"], timeout=12)
        require(receipt["exit"] == 0 and receipt["status"] == "done", "隔离自检失败")
        data = json.loads(body)
        expected = {
            "outsideRead",
            "outsideWrite",
            "sourceWrite",
            "networkBind",
            "networkConnect",
            "cleanEnv",
            "insideWrite",
        }
        for who in ("parent", "child"):
            require(
                set(data[who]) == expected
                and all(x is True for x in data[who].values()),
                "隔离检查失败 " + who,
            )
        require(
            (work / "fixed").read_bytes() == b"stable"
            and (root / "sibling").read_bytes() == b"private",
            "隔离保护失效",
        )
        return data
