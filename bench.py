import argparse
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile


def source_lines(root, extension):
    files = subprocess.check_output(["git", "ls-files", "-z", f"*.{extension}"], cwd=root)
    return sum(
        1 for name in files.decode().split("\0")
        if name and not name.startswith("markdown/")
        and not name.endswith(("_test.go", "_tests.blood", "package.blood"))
        for line in (root / name).read_bytes().splitlines()
        if line.strip() and not line.lstrip().startswith(b"//")
    )


cli = argparse.ArgumentParser(description="Build both generators and benchmark verified site builds")
cli.add_argument("xlog", type=Path, help="deterministic XLog checkout")
cli.add_argument("site", type=Path)
cli.add_argument("--runs", type=int, default=6)
args = cli.parse_args()
project = Path(__file__).resolve().parent
blood = shutil.which("blood") or Path.home() / ".blood/bin/blood"
with tempfile.TemporaryDirectory() as tmp:
    go = Path(tmp) / "xlog"
    subprocess.run([blood, "build", "-o", "hemlog"], cwd=project, check=True)
    subprocess.run(["go", "build", "-o", go, "./cmd/xlog"], cwd=args.xlog, check=True)
    stripped = Path(tmp) / "xlog-stripped"
    subprocess.run(["go", "build", "-ldflags=-s -w", "-o", stripped, "./cmd/xlog"], cwd=args.xlog, check=True)
    hemlog = (project / "hemlog").stat().st_size
    assets = (project / "emoji.json").stat().st_size
    assets += sum(p.stat().st_size for p in (project / "static").rglob("*") if p.is_file())
    print("Metric: XLog / Hemlog")
    for label, x, h in [("Default", go.stat().st_size, hemlog),
                        ("Stripped", stripped.stat().st_size, hemlog),
                        ("Stripped + assets", stripped.stat().st_size, hemlog + assets)]:
        print(f"{label}: {x / 2**20:.2f} / {h / 2**20:.2f} MiB ({x / h:.1f}× smaller)")
    x, h = source_lines(args.xlog, "go"), source_lines(project, "blood")
    print(f"Production lines: {x:,} / {h:,} ({x / h:.1f}× fewer)", flush=True)
    subprocess.run([sys.executable, project / "parity.py", args.site, go, project / "hemlog",
                    "--git", "--memory", "--runs", str(args.runs)], check=True)
