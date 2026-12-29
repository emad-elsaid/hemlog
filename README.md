# Hemlog

Native Blood port of [XLog](https://github.com/emad-elsaid/xlog) at `f0e4d8d`. The executable uses Blood 0.0.26, with no Go backend. Python is for verification and benchmarking.

## Benchmarks

Both generators built [emad-elsaid.github.io at `35cf827`](https://github.com/emad-elsaid/emad-elsaid.github.io/tree/35cf827d2af4ea7a24f3bb88df9ebdf6d2acba3e). All **967 generated files** matched byte for byte in every run. The complete output trees matched too: 1,924 files, with no missing or extra paths.

| Metric | XLog (Go 1.27.5) | [Hemlog](https://github.com/emad-elsaid/hemlog/tree/cf565f1) (Blood 0.0.26) |
|---|---:|---:|
| Median build | 4.476 s | **0.221 s** (20.3× faster) |
| Fastest build | 4.358 s | 0.213 s (20.5× faster) |
| Slowest build | 4.532 s | 0.223 s (20.3× faster) |
| Default binary | 31.16 MiB | **2.61 MiB** (11.9× smaller) |
| Stripped binary | 23.77 MiB | 2.61 MiB (9.1× smaller) |
| Stripped binary + required assets | 23.77 MiB | **8.97 MiB** (2.7× smaller) |
| Production source lines | 7,732 | **4,579** (1.7× fewer) |

Six builds per generator, alternating execution order on an AMD Ryzen 7 2700X running Linux x86-64. Both used the same website workflow flags and tracked thumbnail and link-preview caches. Timings include process startup and file writes but exclude compilation, source copying and output hashing. [Reproduce the benchmark](#reproduce-the-benchmark).

- **Size:** XLog embeds its assets. Hemlog ships `static/` and `emoji.json` separately. Blood strips its binary by default; the stripped Go build uses `-ldflags="-s -w"`.
- **Lines:** Counts nonblank lines that do not start with `//` after trimming whitespace in tracked `.go` and `.blood` files. Excludes tests, the vendored Markdown parser and `package.blood`. Inline templates count; separate template files do not.

## Getting started

```sh
export PATH="$HOME/.blood/bin:$PATH"
cd ~/code/hemlog
blood build -o hemlog
./hemlog -source ~/notes -readonly
```

Open http://127.0.0.1:3000/. Omit `-readonly` to edit. Use one writer per source tree. Edits and checkbox changes check the page version before saving.

```sh
./hemlog -h
./hemlog -source ~/notes -list
./hemlog -source ~/notes -stats
./hemlog -source ~/notes -build ~/site -rss.domain example.org -sitemap.domain example.org
```

Use an empty output directory outside `public/`. `--build .` inside a disposable source copy matches the website workflow and leaves inputs in place. Provide an `index.md` or set `-index`. Custom HTML paths are relative to the source directory. Keep `static/` and `emoji.json` beside the executable or set `HEMLOG_HOME` to their parent.

## Compatibility

Hemlog renders Markdown, XLog templates, widgets, shortcodes, code highlighting, photo galleries, feeds, ActivityPub files, tag and date indexes, and metadata. The preview server supports search, edits, tasks, file operations and uploads. Optional integrations use external tools including Pandoc, GPG and ImageMagick.

Hemlog reads cached link metadata; it does not fetch missing generic previews. Uncached thumbnails, other Markdown inputs, third-party extensions and interactive integrations may differ. Static descriptions preserve XLog's 200-byte cutoff, including incomplete UTF-8 characters on 12 pages.

Like XLog, Hemlog keys cached thumbnails by path. When replacing a photo at the same path, remove its `.cache/photo-<sha256-of-path>` file to regenerate the thumbnail.

## Reproduce the benchmark

The upstream release inserts random CSRF tokens and has unstable output ordering. `xlog-deterministic.patch` provides the Go reference used here. Apply it in a separate clean checkout:

```sh
cd ~/code/hemlog
git -C ~/code/xlog worktree add --detach ~/code/xlog-reference f0e4d8d
git -C ~/code/xlog-reference apply "$PWD/xlog-deterministic.patch"
git -C ~/code/emad-elsaid.github.io fetch origin master
git -C ~/code/emad-elsaid.github.io worktree add --detach ~/code/hemlog-benchmark-site 35cf827
python3 bench.py ~/code/xlog-reference ~/code/hemlog-benchmark-site --runs 6
```

`bench.py` compiles both programs. `parity.py --git` exports the website's HEAD, restores last-change Git timestamps, and runs each binary in a fresh copy using the workflow arguments and UTC. It checks every relative file path and SHA-256 digest, without normalizing content. The generated count excludes unchanged inputs. Each run must match the first Go build.

To check the local working tree, including untracked files, use an existing deterministic Go binary:

```sh
python3 parity.py ~/code/emad-elsaid.github.io /path/to/xlog ./hemlog
```

## Local checks

```sh
blood check
blood lint
blood test
blood build -o hemlog
python3 smoke.py
```

## GitHub Pages comparison

The **Website preview** workflow checks out the latest `emad-elsaid/emad-elsaid.github.io` on pushes to Hemlog's `master`, when Hemlog becomes public, or on manual dispatch. The `original-website` artifact contains the in-place build. The separate Pages copy uses `/hemlog/` for root-relative navigation and assets, requests no indexing, and excludes the production CNAME, hidden files and Markdown sources.

After making the repository public, select **Settings → Pages → Source → GitHub Actions**. Then run **Actions → Website preview → Run workflow** on `master`. Repeat the manual run to preview website-only changes. The deployment job reports the live URL.
