import argparse
import hashlib
import os
from pathlib import Path
import shlex
import shutil
import statistics
import subprocess
import tarfile
import tempfile
import time


def snapshot(root):
    results = {}
    for path in root.rglob("*"):
        if path.is_file() and ".git" not in path.relative_to(root).parts:
            with path.open("rb") as f:
                results[path.relative_to(root)] = hashlib.file_digest(f, "sha256").digest()
    return results


def checkout(site, dest):
    git = ["git", "-C", site]
    with subprocess.Popen([*git, "archive", "HEAD"], stdout=subprocess.PIPE) as proc:
        with tarfile.open(fileobj=proc.stdout, mode="r|") as archive:
            archive.extractall(dest, filter="data")
        if proc.wait():
            raise RuntimeError("git archive failed")
    history = subprocess.check_output([*git, "log", "--no-renames", "--name-only", "-z",
                                       "--format=%x00%ct", "HEAD"])
    restored = set()
    for commit in history.split(b"\0\0"):
        stamp, _, names = commit.strip(b"\0").partition(b"\0")
        if not stamp or not names:
            continue
        for raw in names.lstrip(b"\n").split(b"\0"):
            path = dest / os.fsdecode(raw)
            if raw and raw not in restored and path.is_file():
                os.utime(path, (int(stamp), int(stamp)), follow_symlinks=False)
                restored.add(raw)
    if len(restored) != sum(p.is_file() for p in dest.rglob("*")):
        raise RuntimeError("Incomplete Git timestamp restoration")


def workflow_flags(source):
    workflow = (source / ".github/workflows/xlog.yml").read_text()
    flags = shlex.split(workflow.split("args: >-\n", 1)[1])
    if flags[:2] != ["--build", "."] or sum(f.startswith("--build") for f in flags) != 1:
        raise ValueError("Expected --build . in workflow")
    return flags


def build(binary, src, dest, flags, memory):
    shutil.copytree(src, dest, symlinks=True, ignore=shutil.ignore_patterns(".git"))
    if any(p.is_symlink() for p in dest.rglob("*")):
        raise ValueError("Use a source tree without symlinks")
    cmd = [binary, *flags]
    if memory:
        report = dest.with_suffix(".rss").resolve()
        cmd = ["/usr/bin/time", "-f", "%M", "-o", report, *cmd]
    with dest.with_suffix(".log").open("wb") as log:
        start = time.perf_counter()
        run = subprocess.run(cmd, cwd=dest, stdout=log, stderr=subprocess.STDOUT,
                             env={**os.environ, "TZ": "UTC"})
        elapsed = time.perf_counter() - start
    if run.returncode:
        raise RuntimeError(dest.with_suffix(".log").read_bytes()[-2000:])
    peak = int(report.read_text()) / 1024 if memory else None
    detail = f", peak RSS {peak:.2f} MiB" if memory else ""
    print(binary.name, f"{elapsed:.3f}s{detail}", flush=True)
    return snapshot(dest), elapsed, peak


def compare(a, b, inputs):
    missing, extra = a.keys() - b.keys(), b.keys() - a.keys()
    changed = {p for p in a.keys() & b.keys() if a[p] != b[p]}
    generated = {p for p in a if inputs.get(p) != a[p]}
    print(f"{len(generated - missing - changed)}/{len(generated)} generated files byte-identical")
    print(f"{len(a) - len(missing) - len(changed)} identical; {len(missing)} missing; "
          f"{len(extra)} extra; {len(changed)} changed")
    for label, paths in (("missing", missing), ("extra", extra), ("changed", changed)):
        for path in sorted(paths)[:8]:
            print(label, path)
    return a == b


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("site", type=Path)
    cli.add_argument("reference", type=Path)
    cli.add_argument("candidate", type=Path)
    cli.add_argument("--keep", type=Path)
    cli.add_argument("--git", action="store_true", help="use HEAD with last-change timestamps")
    cli.add_argument("--runs", type=int, default=1)
    cli.add_argument("--memory", action="store_true", help="measure peak RSS with GNU time on Linux")
    args = cli.parse_args()
    if args.runs < 1:
        cli.error("--runs must be positive")
    with tempfile.TemporaryDirectory() as tmp:
        root = args.keep or Path(tmp)
        root.mkdir(exist_ok=True)
        if root.resolve().is_relative_to(args.site.resolve()):
            cli.error("Keep outputs outside the site")
        source = args.site
        if args.git:
            source = Path(tmp) / "checkout"
            checkout(args.site, source)
        flags = workflow_flags(source)
        inputs = snapshot(source)
        binaries = {"a": args.reference.resolve(), "b": args.candidate.resolve()}
        times = {"a": [], "b": []}
        peaks = {"a": [], "b": []}
        reference = None
        for i in range(args.runs):
            outputs = {}
            for label in "ab" if i % 2 == 0 else "ba":
                dest = root / (label if i == 0 else f"{label}{i}")
                outputs[label], elapsed, peak = build(binaries[label], source, dest, flags, args.memory)
                times[label].append(elapsed)
                if peak is not None:
                    peaks[label].append(peak)
                if i > 0:
                    shutil.rmtree(dest)
            if reference is None:
                reference = outputs["a"]
            if outputs["a"] != reference:
                raise RuntimeError("Reference output changed between runs")
            if not compare(reference, outputs["b"], inputs):
                raise SystemExit(1)
        for label, samples in times.items():
            print(binaries[label].name, f"median {statistics.median(samples):.3f}s")
            if peaks[label]:
                print(binaries[label].name, f"median peak RSS {statistics.median(peaks[label]):.2f} MiB")
