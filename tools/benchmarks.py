#!/usr/bin/env python3
"""Fill benchmarks.html from the raw results. No number is typed by hand.

    tools/benchmarks.py KERNEL_LOG FUSE_LOG

The logs are the console output of the benchmark: lines `KB-OPTS <fs> <mount
options>` and `KB-RESULT <json>`. The first series compares filesystems in the
kernel, the second one filesystems that use FUSE. Writes
assets/data/benchmarks.json and .csv and replaces what is between the BENCH
markers in benchmarks.html.
"""
import csv, html, json, pathlib, re, statistics, sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
FS = {  # key: (name, how it runs, data checksums, compression)
    "nxfs": ("NXFS kernel", "kernel module (preview)", "CRC32C", "off"),
    "nxfs-fuse": ("NXFS FUSE", "FUSE", "CRC32C", "off"),
    "ntfs-3g": ("NTFS (ntfs-3g)", "FUSE", "none", "off"),
    "btrfs": ("Btrfs", "Linux kernel", "CRC32C", "off"),
    "zfs": ("ZFS 128K", "kernel module, recordsize 128K", "fletcher4", "off"),
    "zfs-4k": ("ZFS 4K", "kernel module, recordsize 4K", "fletcher4", "off"),
    "bcachefs": ("bcachefs", "kernel module (DKMS)", "CRC32C", "off"),
    "xfs": ("XFS", "Linux kernel", "none (metadata: yes)", "not available"),
    "ext4": ("ext4", "Linux kernel", "none (metadata: yes)", "not available"),
    "f2fs": ("F2FS", "Linux kernel", "none (metadata: partial)", "off"),
}
TESTS = [  # key, title, unit, more is better, what it does
    ("create_per_s", "Create empty files", "files/s", 1, "Create {n} empty files in one directory."),
    ("rename_per_s", "Rename files", "files/s", 1, "Rename each of them."),
    ("unlink_per_s", "Delete files", "files/s", 1, "Delete each of them."),
    ("stat_per_s", "Read attributes (stat)", "files/s", 1, "Read the attributes of each of them."),
    ("readdir_entries_per_s", "List a directory", "entries/s", 1, "List the directory 20 times."),
    ("small_files_per_s", "Write files of 4 KiB", "files/s", 1, "Write {half} files in 20 directories, then <code>sync</code> and <code>fsync</code> of the directory."),
    ("cold_ls_ms", "List a directory tree, cold cache", "ms", 0, "<code>ls -lR</code> of these files after a remount. Lower is better."),
    ("seq_write_MiBs", "Write a large file", "MiB/s", 1, "512 MiB in calls of 1 MiB, then <code>fsync</code>."),
    ("read_MiBs", "Read a large file", "MiB/s", 1, "512 MiB, after a remount."),
    ("rand4k_fsync_iops", "Write 4 KiB and fsync", "writes/s", 1, "At random positions of a 64 MiB file, for 8 seconds."),
    ("rewrite4k_round1_per_s", "Random 4 KiB overwrites, first pass", "writes/s", 1, "4,096 writes into a 256 MiB file, then one <code>fsync</code>."),
    ("rewrite4k_round6_per_s", "Random 4 KiB overwrites, sixth pass", "writes/s", 1, "The same file after five earlier passes, to show the effect of fragmentation."),
    ("sqlite_updates_per_s", "SQLite", "rows/s", 1, "40 transactions of 500 random updates each, in WAL mode."),
]


def read(paths):
    runs, opts, fails = [], {}, []
    for p in paths:
        text = pathlib.Path(p).read_text(errors="replace").replace("\r", "")
        for m in re.finditer(r"KB-(OPTS|RESULT|FAIL) (.*)", text):
            if m[1] == "OPTS":
                fs, line = m[2].split(" ", 1)
                opts[fs] = line.strip()
            elif m[1] == "FAIL":
                fails.append(m[2].strip())
            else:
                r = json.loads(m[2])
                b = r.pop("b")
                if b is None:
                    fails.append("no result in round %s" % r["round"])
                    continue
                runs.append({**b, **{k: v for k, v in r.items() if k != "round"}})
    for fs in {r["fs"] for r in runs}:
        for i, r in enumerate([r for r in runs if r["fs"] == fs], 1):
            r["run"] = i
    return runs, opts, fails


def table(key, runs, fss, n):
    out = ['<div class="tscroll"><table class="bench"><thead><tr><th scope="col">Filesystem</th>']
    out += [f'<th scope="col">Run {i}</th>' for i in range(1, n + 1)]
    out.append('<th scope="col">Median</th></tr></thead><tbody>')
    for fs in fss:
        v = [r[key] for r in sorted((r for r in runs if r["fs"] == fs), key=lambda r: r["run"])]
        cells = "".join(f"<td>{x:,}</td>" for x in v) + "<td>–</td>" * (n - len(v))
        cls = ' class="us"' if fs.startswith("nxfs") else ""
        out.append(f'<tr{cls}><th scope="row">{FS[fs][0]}</th>{cells}<td class="med">{statistics.median(v):,.0f}</td></tr>')
    out.append("</tbody></table></div>")
    return "".join(out)


def options(fss, opts):
    out = ['<h3 class="reveal">Configuration</h3><div class="tscroll reveal"><table class="bench opts"><thead><tr><th>Filesystem</th><th>Interface</th><th>Data checksums</th><th>Compression</th><th>Mount options, as reported by the kernel</th></tr></thead><tbody>']
    for f in fss:
        a = FS[f]
        cls = ' class="us"' if f.startswith("nxfs") else ""
        out.append(f'<tr{cls}><th scope="row">{a[0]}</th><td>{a[1]}</td><td>{a[2]}</td><td>{a[3]}</td><td class="mono">{html.escape(opts.get(f, "not recorded").strip(","))}</td></tr>')
    out.append("</tbody></table></div>")
    return out


def series(name, path, skip, files):
    """One series of runs: (html, runs, options). Filesystems in `skip` are only in the data files."""
    runs, opts, fails = read([path])
    if fails:
        sys.exit("failed runs: " + "; ".join(fails))
    fss = [f for f in FS if f not in skip and any(r["fs"] == f for r in runs)]
    n = max(r["run"] for r in runs)
    out = options(fss, opts)
    for key, title, unit, more, what in TESTS:
        med = {f: statistics.median([r[key] for r in runs if r["fs"] == f]) for f in fss}
        top = max(med.values())
        order = sorted(fss, key=lambda f: -med[f] if more else med[f])
        out.append(f'<section class="btest reveal" id="{name}-{key}"><h3>{title}</h3><p class="mute">{what.format(n=f"{files:,}", half=f"{files // 2:,}")}</p><div class="perf wide"><div><div class="m"><span>Median of {n} runs</span><b>{unit}</b></div>')
        for f in order:
            cls = "b" if f.startswith("nxfs") else "b prev"
            out.append(f'<div class="{cls}"><span>{FS[f][0]}</span><span class="t"><i style="width:{100 * med[f] / top:.1f}%"></i></span><span class="v">{med[f]:,.0f}</span></div>')
        out.append("</div></div>" + table(key, runs, fss, n) + "</section>")
    print(name, len(runs), "runs of", len({r["fs"] for r in runs}), "filesystems, shown:", *fss)
    return "\n".join(out), [{"series": name, **r} for r in runs], opts


def main():
    files = int(json.loads((ROOT / "tools/benchmarks.conf.json").read_text())["files"])
    page = ROOT / "benchmarks.html"
    s, allruns, allopts = page.read_text(), [], {}
    for name, path, skip in (("kernel", sys.argv[1], {"nxfs-fuse"}), ("fuse", sys.argv[2], set())):
        out, runs, opts = series(name, path, skip, files)
        a, b = f"<!-- BENCH {name} -->", f"<!-- /BENCH {name} -->"
        i, j = s.index(a) + len(a), s.index(b)
        s = s[:i] + "\n" + out + "\n" + s[j:]
        allruns += runs
        allopts[name] = opts
    page.write_text(s)
    data = ROOT / "assets/data"
    data.mkdir(exist_ok=True)
    (data / "benchmarks.json").write_text(json.dumps({"options": allopts, "runs": allruns}, indent=1) + "\n")
    keys = ["series", "fs", "run"] + [t[0] for t in TESTS]
    with open(data / "benchmarks.csv", "w", newline="") as f:
        w = csv.DictWriter(f, keys, extrasaction="ignore")
        w.writeheader()
        w.writerows(sorted(allruns, key=lambda r: (r["series"] != "kernel", list(FS).index(r["fs"]), r["run"])))


main()
