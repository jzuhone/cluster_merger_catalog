#!/usr/bin/env python3
"""One-time migration of the catalog data out of Girder.

Girder's folder hierarchy is already the layout the new site expects
(``<set>/<simulation>/<epoch>/<file>``), so this downloads each set's folder
tree verbatim. Upload the result with rclone; see README.md.

    pip install girder-client
    python scripts/migrate_from_girder.py --out /data/gcmc            # everything
    python scripts/migrate_from_girder.py --out /data/gcmc --set virgo

The download is resumable: files that already exist locally with the size Girder
reports are skipped, so re-running after an interruption picks up where it left
off. Nothing is ever written to Girder.
"""

import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from gcmc.sets import load_sets                                   # noqa: E402

GIRDER_API_URL = "https://girder.hub.yt/api/v1"
COLLECTION = "/collection/cluster_mergers"


def iter_items(client, folder_id):
    """Yield every item in a folder tree, with the path relative to that folder."""
    stack = [(folder_id, "")]
    while stack:
        current, prefix = stack.pop()
        for child in client.listFolder(current):
            stack.append((child["_id"], os.path.join(prefix, child["name"])))
        for item in client.listItem(current):
            yield item, prefix


def download_set(client, name, out_dir, dry_run):
    folder = client.get("resource/lookup", {"path": "%s/%s" % (COLLECTION, name)})
    downloaded = skipped = 0
    for item, prefix in iter_items(client, folder["_id"]):
        for f in client.listFile(item["_id"]):
            dest = os.path.join(out_dir, name, prefix, f["name"])
            if os.path.exists(dest) and os.path.getsize(dest) == f.get("size", -1):
                skipped += 1
                continue
            if dry_run:
                print("would download %s (%d bytes)" % (dest, f.get("size", 0)))
                downloaded += 1
                continue
            os.makedirs(os.path.dirname(dest), exist_ok=True)
            # Download to a temporary name so an interrupted transfer is not
            # mistaken for a complete file on the next run.
            partial = dest + ".part"
            with open(partial, "wb") as handle:
                client.downloadFile(f["_id"], handle)
            os.replace(partial, dest)
            downloaded += 1
            if downloaded % 100 == 0:
                print("  %s: %d downloaded, %d already present" % (name, downloaded, skipped))
    print("%s: %d downloaded, %d already present" % (name, downloaded, skipped))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--out", required=True, help="directory to download into")
    parser.add_argument("--set", dest="sets", action="append",
                        help="only this set (repeatable); default is all of them")
    parser.add_argument("--api-url", default=GIRDER_API_URL)
    parser.add_argument("--dry-run", action="store_true",
                        help="list what would be downloaded without transferring")
    args = parser.parse_args(argv)

    try:
        import girder_client
    except ImportError:
        raise SystemExit("girder-client is required: pip install girder-client")

    client = girder_client.GirderClient(apiUrl=args.api_url)
    names = args.sets or list(load_sets())
    for name in names:
        print("=== %s ===" % name)
        download_set(client, name, args.out, args.dry_run)

    print("\nNext: verify and upload.")
    print("  python scripts/data.py check --source %s" % args.out)
    print("  rclone sync -P --checksum %s gcmc:" % args.out)
    print("  python scripts/data.py manifest --source gcmc: -o manifest.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
