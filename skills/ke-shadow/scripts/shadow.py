"""Check explicit file copies only. No fallback outside the sandbox."""

import argparse
import json
import platform
import stat
import subprocess
import sys
from pathlib import Path


def snapshot(name, suffixes=(".js", ".mjs", ".cjs")):
    path = Path(name)
    if path.is_absolute() or ".." in path.parts or path.suffix not in suffixes:
        raise ValueError("unsupported path")
    if path.resolve(strict=True) != Path.cwd() / path or not stat.S_ISREG(
        path.stat().st_mode
    ):
        raise ValueError("expected regular file")
    with path.open("rb") as stream:
        data = stream.read(524289)
    if len(data) > 524288:
        raise ValueError("too large")
    return path.suffix, data


def main():
    parser = argparse.ArgumentParser(allow_abbrev=False)
    parser.add_argument("--enable", action="store_true")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--probe", action="store_true")
    mode.add_argument("--compare", nargs=2, metavar=("PLAN", "OBSERVATIONS"))
    parser.add_argument("files", nargs="*")
    args = parser.parse_args()
    if not args.enable:
        return "off"
    if platform.system() != "Darwin":
        return "skipped: requires macOS sandbox-exec"
    if not (
        (args.probe or args.compare)
        and not args.files
        or not (args.probe or args.compare)
        and 1 <= len(args.files) <= 8
    ):
        raise ValueError("expected probe, compare or 1-8 files")
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import sandbox

    node = sandbox.check_host()
    sandbox.probe(node)
    if args.probe:
        return "isolation verified"
    if args.compare:
        import observer

        plan, actual = [snapshot(name, (".json",))[1] for name in args.compare]
        return observer.audit(plan, actual)
    inputs = [snapshot(name) for name in args.files]
    results = []
    for suffix, data in inputs:
        with sandbox.temporary() as root:
            work = sandbox.job(root)
            target = work / ("input" + suffix)
            sandbox.write(target, data)
            receipt, _ = sandbox.run(work, node, ["--check", target.name], timeout=5)
            status = "skipped"
            if receipt["status"] == "done":
                status = "parsed" if receipt["exit"] == 0 else "needs review"
            results.append({"sha256": sandbox.digest(data), "status": status})
    return results


if __name__ == "__main__":
    try:
        print(json.dumps(main()))
    except (
        OSError,
        ValueError,
        KeyError,
        TypeError,
        RuntimeError,
        subprocess.SubprocessError,
    ) as error:
        print(json.dumps({"skipped": type(error).__name__}))
        sys.exit(2)
