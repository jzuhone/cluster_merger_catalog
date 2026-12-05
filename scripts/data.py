#!/usr/bin/env python3
"""Inspect the catalog's data store, and build the index published alongside it.

``manifest`` and ``check`` take a ``--source`` that is either a local directory
or an rclone remote (anything containing a colon, e.g. ``gcmc:``)::

    # Write the size manifest the website reads.
    python scripts/data.py manifest --source /data/gcmc -o manifest.json
    python scripts/data.py manifest --source gcmc: -o manifest.json

    # Verify the store against the simulation definitions.
    python scripts/data.py check --source gcmc:

``check`` reports files the definitions expect but the store does not have
(broken links on the website) and files the store has that nothing references
(usually stale, and safe to delete once confirmed).

``index`` needs no data at all -- it derives the Parquet index from the
simulation definitions, laid out under the output directory exactly as it
should be uploaded::

    python scripts/data.py index -o ./upload
    aws s3 sync ./upload/metadata s3://BUCKET/metadata
"""

import argparse
import collections
import json
import os
import subprocess
import sys
from typing import Dict, Iterable, Tuple

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from gcmc import storage                                          # noqa: E402
from gcmc.sets import load_sets                                   # noqa: E402


def walk_local(root: str) -> Iterable[Tuple[str, int]]:
    """Yield ``(key, size)`` for every file under a local directory."""
    for dirpath, _dirnames, filenames in os.walk(root):
        for name in filenames:
            full = os.path.join(dirpath, name)
            yield os.path.relpath(full, root).replace(os.sep, "/"), os.path.getsize(full)


def walk_rclone(remote: str) -> Iterable[Tuple[str, int]]:
    """Yield ``(key, size)`` for every object under an rclone remote."""
    result = subprocess.run(
        ["rclone", "lsjson", "-R", "--files-only", "--no-modtime", remote],
        check=True, stdout=subprocess.PIPE, text=True)
    for entry in json.loads(result.stdout):
        yield entry["Path"], entry["Size"]


def walk(source: str) -> Iterable[Tuple[str, int]]:
    if os.path.isdir(source):
        return walk_local(source)
    if ":" in source:
        return walk_rclone(source)
    raise SystemExit("--source %r is neither an existing directory nor an rclone remote"
                     % source)


def expected_keys() -> Dict[str, Tuple[str, str, str]]:
    """Every object key the website links to, mapped to ``(set, sim slug, epoch)``."""
    keys = {}
    for sim_set in load_sets().values():
        for sim in sim_set.sims.values():
            for fileno in sim.filenos:
                for key in storage.epoch_keys(sim, fileno, sim_set.filespec):
                    keys[key] = (sim_set.name, sim.slug, fileno)
    return keys


def cmd_manifest(args) -> int:
    expected = expected_keys()
    sizes = dict(walk(args.source))

    sets: Dict = collections.defaultdict(lambda: {"sims": {}})
    missing = 0
    for key, (set_name, sim_slug, fileno) in expected.items():
        size = sizes.get(key)
        if size is None:
            missing += 1
            continue
        sim = sets[set_name]["sims"].setdefault(sim_slug, {"bytes": 0, "epochs": {}})
        sim["bytes"] += size
        sim["epochs"][fileno] = sim["epochs"].get(fileno, 0) + size

    manifest = {"sets": {k: v for k, v in sorted(sets.items())}}
    with open(args.output, "w") as f:
        json.dump(manifest, f, indent=1, sort_keys=True)
        f.write("\n")

    total = sum(s["bytes"] for v in sets.values() for s in v["sims"].values())
    print("wrote %s: %d sets, %d simulations, %s"
          % (args.output, len(sets),
             sum(len(v["sims"]) for v in sets.values()),
             storage.format_size(total)))
    if missing:
        print("warning: %d expected files were not found in the store; "
              "run 'check' for details" % missing, file=sys.stderr)
    return 0


def cmd_check(args) -> int:
    expected = expected_keys()
    present = {key for key, _size in walk(args.source)}

    missing = sorted(set(expected) - present)
    extra = sorted(present - set(expected))

    print("expected %d files, store has %d" % (len(expected), len(present)))
    for label, items in (("MISSING (site will link to a 404)", missing),
                         ("UNREFERENCED (nothing on the site links to these)", extra)):
        if not items:
            continue
        print("\n%s: %d" % (label, len(items)))
        for key in items[:args.limit]:
            print("  %s" % key)
        if len(items) > args.limit:
            print("  ... and %d more" % (len(items) - args.limit))
    if not missing and not extra:
        print("store matches the simulation definitions exactly")
    return 1 if missing else 0


def cmd_index(args) -> int:
    # Imported here so that `manifest` and `check` keep working without pyarrow.
    import pyarrow.parquet as pq                                    # noqa: E402

    from gcmc import index                                          # noqa: E402

    written = index.write_index(args.output_dir)
    for name in index.TABLES:
        path = written[name]
        table = pq.read_metadata(path)
        print("%-12s %7d rows  %8s  %s"
              % (name, table.num_rows, storage.format_size(os.path.getsize(path)),
                 os.path.relpath(path, args.output_dir)))
    return 0


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    subparsers = parser.add_subparsers(dest="command", required=True)

    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--source", required=True,
                        help="local data directory, or an rclone remote such as 'gcmc:'")

    p_manifest = subparsers.add_parser("manifest", parents=[common],
                                       help="write manifest.json with data sizes")
    p_manifest.add_argument("-o", "--output", default="manifest.json")
    p_manifest.set_defaults(func=cmd_manifest)

    p_check = subparsers.add_parser("check", parents=[common],
                                    help="verify the store against the definitions")
    p_check.add_argument("--limit", type=int, default=20,
                         help="how many paths to print per category (default: 20)")
    p_check.set_defaults(func=cmd_check)

    p_index = subparsers.add_parser(
        "index", help="build the Parquet index from the simulation definitions")
    p_index.add_argument("-o", "--output-dir", default="upload",
                         help="directory to write the index into, laid out as "
                              "it should be uploaded (default: upload)")
    p_index.set_defaults(func=cmd_index)

    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
