import argparse
import os
from pathlib import Path
import re
import subprocess

from parity import checkout, workflow_flags


def preview(site, out, prefix):
    attrs = re.compile(rb"""(\b(?:href|src|poster|action)=["'])/(?!/)""", re.I)
    urls = re.compile(rb"""(url\(["']?)/(?!/)""", re.I)
    for path in site.rglob("*"):
        rel = path.relative_to(site)
        if any(part.startswith(".") for part in rel.parts) or rel == Path("CNAME"):
            continue
        if not path.is_file() or path.suffix in (".md", ".pgp"):
            continue
        dest = out / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        if rel == Path("manifest.json"):
            dest.write_bytes(path.read_bytes().replace(b'"start_url": "/"', b'"start_url": "' + prefix + b'"'))
        elif path.suffix in (".html", ".css"):
            data = path.read_bytes()
            if path.suffix == ".html":
                data = attrs.sub(lambda m: m[1] + prefix, data)
                data = data.replace(b"</head>", b'<meta name="robots" content="noindex"></head>', 1)
            dest.write_bytes(urls.sub(lambda m: m[1] + prefix, data))
        else:
            dest.hardlink_to(path)


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("source", type=Path)
    cli.add_argument("dest", type=Path)
    cli.add_argument("--prefix", default="/hemlog/")
    args = cli.parse_args()
    args.dest.mkdir()
    site = args.dest / "original"
    checkout(args.source, site)
    subprocess.run([Path(__file__).resolve().with_name("hemlog"), *workflow_flags(site)],
                   cwd=site, env={**os.environ, "TZ": "UTC"}, check=True)
    if not (site / "index.html").stat().st_size:
        raise RuntimeError("Missing homepage")
    preview(site, args.dest / "pages", args.prefix.encode())
