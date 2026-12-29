# Hemlog

Native Blood port of [XLog](https://github.com/emad-elsaid/xlog) at `f0e4d8d`. The executable uses Blood 0.0.26, with no Go backend. Python is for verification and benchmarking.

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

The verified target is `emad-elsaid.github.io` at `db5a2bf`, including its tracked thumbnail and link-preview caches. Hemlog reads cached link metadata; it does not fetch missing generic previews. Uncached thumbnails, other Markdown inputs, third-party extensions and interactive integrations may differ. Static descriptions preserve XLog's 200-byte cutoff, including incomplete UTF-8 characters on 12 pages.

Like XLog, Hemlog keys cached thumbnails by path. When replacing a photo at the same path, remove its `.cache/photo-<sha256-of-path>` file to regenerate the thumbnail.

## Reproduce the comparison

Six alternating builds of `db5a2bf` on Linux x86-64: median **4.510 s** for deterministic XLog and **0.220 s** for Hemlog. All 965 generated files and all 1,920 files in the complete checkout matched on every run.

The upstream release inserts random CSRF tokens and has unstable output ordering. `xlog-deterministic.patch` provides the Go reference used here. Apply it in a separate clean checkout:

```sh
cd ~/code/hemlog
git -C ~/code/xlog worktree add --detach ~/code/xlog-reference f0e4d8d
git -C ~/code/xlog-reference apply "$PWD/xlog-deterministic.patch"
python3 bench.py ~/code/xlog-reference ~/code/emad-elsaid.github.io --runs 6
```

`bench.py` compiles both programs. `parity.py --git` exports the website's HEAD, restores last-change Git timestamps, and runs each binary in a fresh copy using the workflow arguments and UTC. It checks every relative file path and SHA-256 digest, without normalizing content. The generated count excludes unchanged inputs. Each run must match the first Go build. Timing includes process startup and file writes, excluding compilation, copying and hashing. Execution order alternates.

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
