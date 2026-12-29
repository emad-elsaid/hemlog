import argparse
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile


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
    subprocess.run([sys.executable, project / "parity.py", args.site, go, project / "hemlog",
                    "--git", "--runs", str(args.runs)], check=True)
