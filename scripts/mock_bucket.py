#!/usr/bin/env python3
"""Serve a stand-in for the catalog's S3 bucket, so the tutorial can be tested.

The AWS Open Data Sponsorship Program asks for a "Get to Know a Dataset"
notebook *before* the sponsored bucket exists. This script closes that gap: it
runs an in-process S3 implementation (moto), creates a bucket with the exact
key layout that :mod:`gcmc.storage` and :mod:`gcmc.index` describe, and fills
it with synthetic FITS, PNG and region files whose structure -- extension
names, WCS, dtypes -- matches what the real files will have.

The notebook is then run unmodified against it by pointing botocore at the
local endpoint, which it supports natively::

    python scripts/mock_bucket.py serve --port 5000 &
    AWS_ENDPOINT_URL=http://localhost:5000 \
    AWS_DEFAULT_REGION=us-west-2 \
    GCMC_BUCKET=gcmc-mock \
        jupyter nbconvert --execute --to notebook notebooks/get-to-know-a-dataset.ipynb

Nothing about the notebook changes between the mock and the real bucket -- only
those environment variables, which are absent in normal use.

The *pixel values* here are invented. They are shaped like a binary cluster
merger (two beta models on an orbit) so that the plots are legible and change
sensibly with epoch and line of sight, but they are not simulation output and
must never be mistaken for it: every object carries ``GCMCMOCK = T`` in its
primary header.
"""

import argparse
import io
import json
import os
import sys
import zlib

import numpy as np
from astropy import wcs
from astropy.io import fits

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from gcmc import index, storage                                     # noqa: E402
from gcmc.sets import load_sets                                     # noqa: E402

#: The simulation the notebook's worked examples use, and the epochs it needs.
#: Every entry is a real epoch of that simulation; the catalog samples epochs
#: densely around core passage and sparsely either side of it.
DEMO_SET = "fiducial"
DEMO_SIM = "1to3_b1"
DEMO_EPOCHS = ("0000", "0050", "0065", "0080", "0125", "0200")
#: The single epoch the line-of-sight and WCS examples use.
DEMO_EPOCH = "0125"

#: Mass ratio and orbit of the stand-in merger, chosen to match the name of the
#: demo simulation -- a 1:3 mass ratio at a 1000 kpc impact parameter -- with
#: core passage placed where that simulation samples epochs most densely.
MASS_RATIO = 1.0 / 3.0
IMPACT_KPC = 1000.0
PERICENTER_GYR = 1.30
SPEED_KPC_PER_GYR = 700.0
#: Euler angles tilting the orbital plane out of the simulation axes. Without
#: this the separation vector would vary only along one axis, and projections
#: down the other two would be identical at every epoch -- a degeneracy of the
#: stand-in, not of the catalog, which would make any test run against it
#: misleading.
ORBIT_TILT_DEG = (35.0, 55.0)

FOV_DEG = 0.5           # angular width of every projection
CRVAL = (194.95, 27.98)  # somewhere plausible on the sky

README = """\
Galaxy Cluster Merger Catalog
=============================

Idealized N-body / hydrodynamic simulations of merging galaxy clusters, with
projections, slices, mock X-ray events and galaxy catalogs for each epoch.

    data/        the catalog itself, as <set>/<simulation>/<epoch>/<file>
    metadata/    a Parquet index of every object in data/ (start here)

Website:  https://gcmc.hub.yt
Registry: https://registry.opendata.aws/

The metadata/ tables are the fastest way in: metadata/files.parquet has one row
per object, metadata/simulations.parquet one row per simulation, and
metadata/fields.parquet explains what each image and FITS extension holds.
"""


# --- the stand-in merger ----------------------------------------------------

def _separation(time_gyr: float) -> np.ndarray:
    """Separation vector of the two clusters, in kpc, at a given epoch.

    A straight-line fly-by at ``IMPACT_KPC``, in an orbital plane tilted out of
    the simulation axes so that all three components vary with time.
    """
    along = SPEED_KPC_PER_GYR * (time_gyr - PERICENTER_GYR)
    in_plane = np.array([along, IMPACT_KPC, 0.0])

    first, second = np.radians(ORBIT_TILT_DEG)
    about_z = np.array([[np.cos(first), -np.sin(first), 0.0],
                        [np.sin(first), np.cos(first), 0.0],
                        [0.0, 0.0, 1.0]])
    about_x = np.array([[1.0, 0.0, 0.0],
                        [0.0, np.cos(second), -np.sin(second)],
                        [0.0, np.sin(second), np.cos(second)]])
    return about_x @ (about_z @ in_plane)


def _project(vector: np.ndarray, axis: str) -> np.ndarray:
    """The two components of a 3-vector seen when looking down ``axis``."""
    return {"x": vector[[1, 2]], "y": vector[[0, 2]], "z": vector[[0, 1]]}[axis]


def _beta_model(shape, kpc_per_pixel, center_kpc, core_kpc, amplitude, slope=-1.5):
    ny, nx = shape
    y, x = np.mgrid[0:ny, 0:nx]
    dx = (x - 0.5 * (nx - 1)) * kpc_per_pixel - center_kpc[0]
    dy = (y - 0.5 * (ny - 1)) * kpc_per_pixel - center_kpc[1]
    return amplitude * (1.0 + (dx * dx + dy * dy) / (core_kpc * core_kpc)) ** slope


def _merger_maps(shape, axis, time_gyr, kpc_per_pixel, seed):
    """Surface brightness, temperature and density maps for one line of sight."""
    offset = _project(_separation(time_gyr), axis)
    # The pair's centre of mass stays put; the clusters move around it.
    primary = -MASS_RATIO / (1.0 + MASS_RATIO) * offset
    secondary = 1.0 / (1.0 + MASS_RATIO) * offset

    bright1 = _beta_model(shape, kpc_per_pixel, primary, 180.0, 1.0e-3)
    bright2 = _beta_model(shape, kpc_per_pixel, secondary, 110.0, 4.0e-4)
    brightness = bright1 + bright2

    # Emission-weighted temperature, with a boost while the cores overlap.
    shock = 1.0 + 0.8 * np.exp(-((time_gyr - PERICENTER_GYR) / 0.8) ** 2)
    temperature = (6.5 * shock * bright1 + 3.0 * bright2) / brightness

    rng = np.random.default_rng(seed)
    noise = rng.normal(1.0, 0.02, shape)
    return brightness * noise, temperature, np.sqrt(brightness) * 3.0e7


def _header(shape, axis, kpc_per_pixel, extname=None):
    ny, nx = shape
    world = wcs.WCS(naxis=2)
    world.wcs.ctype = ["RA---TAN", "DEC--TAN"]
    world.wcs.crpix = [0.5 * (nx + 1), 0.5 * (ny + 1)]
    world.wcs.crval = list(CRVAL)
    scale = FOV_DEG / nx
    world.wcs.cdelt = [-scale, scale]
    header = world.to_header()
    if extname:
        header["EXTNAME"] = extname
    header["KPCPIX"] = (kpc_per_pixel, "kpc per pixel in the projection plane")
    header["LOS"] = (axis, "line of sight of this projection")
    return header


def _image_hdus(extensions, shape, axis, time_gyr, kpc_per_pixel):
    # A stable seed: str.__hash__ is salted per process, which would make the
    # mock bucket differ between runs.
    seed = zlib.crc32(("%s:%.3f" % (axis, time_gyr)).encode())
    brightness, temperature, density = _merger_maps(
        shape, axis, time_gyr, kpc_per_pixel, seed=seed)
    hdus = []
    for name in extensions:
        upper = name.upper()
        if "XRAY" in upper:
            data = brightness
        elif upper in ("KT", "TESZ"):
            data = temperature
        elif "DENSITY" in upper:
            data = density
        elif upper.startswith("SZ") or upper == "TAU" or upper.endswith("GHZ"):
            data = brightness ** 0.5 * temperature * 1.0e-2
        elif upper.startswith("CLR"):
            data = np.clip(brightness / brightness.max(), 0, 1)
        elif "VELOCITY" in upper:
            data = (temperature - temperature.mean()) * 150.0
        elif "ROTATION" in upper or "MAGNETIC" in upper:
            data = density * 1.0e-7
        else:
            data = brightness
        hdus.append(fits.ImageHDU(
            data=np.asarray(data, dtype=np.float32),
            header=_header(shape, axis, kpc_per_pixel, upper)))
    return hdus


# --- object synthesis -------------------------------------------------------

def _primary_header():
    header = fits.Header()
    header["GCMCMOCK"] = (True, "SYNTHETIC placeholder, not simulation output")
    header["ORIGIN"] = "scripts/mock_bucket.py"
    return header


def make_fits(row, size):
    """Bytes of a stand-in FITS file for one row of the files table."""
    extensions = list(row["extensions"]) if row["extensions"] is not None else []
    kpc_per_pixel = 4000.0 / size
    time_gyr = row["time_gyr"] if row["time_gyr"] is not None else 0.0
    hdus = [fits.PrimaryHDU(header=_primary_header())]
    if extensions:
        hdus += _image_hdus(extensions, (size, size), row["axis"],
                            float(time_gyr), kpc_per_pixel)
    elif row["image_type"] == "galaxies":
        rng = np.random.default_rng(7)
        count = 60
        hdus.append(fits.BinTableHDU.from_columns([
            fits.Column(name="x", format="E", unit="kpc",
                        array=rng.normal(0, 600, count)),
            fits.Column(name="y", format="E", unit="kpc",
                        array=rng.normal(0, 600, count)),
            fits.Column(name="vz", format="E", unit="km/s",
                        array=rng.normal(0, 900, count)),
        ], name="GALAXIES", header=_header((size, size), row["axis"], kpc_per_pixel)))
    else:  # cxo_evt: an event list
        rng = np.random.default_rng(11)
        count = 4000
        hdus.append(fits.BinTableHDU.from_columns([
            fits.Column(name="x", format="E", array=rng.normal(size / 2, size / 8, count)),
            fits.Column(name="y", format="E", array=rng.normal(size / 2, size / 8, count)),
            fits.Column(name="energy", format="E", unit="eV",
                        array=rng.gamma(2.0, 900.0, count)),
        ], name="EVENTS", header=_header((size, size), row["axis"], kpc_per_pixel)))

    buffer = io.BytesIO()
    fits.HDUList(hdus).writeto(buffer)
    return buffer.getvalue()


def make_png(row, size):
    """Bytes of a stand-in rendering for one PNG row of the files table."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    time_gyr = row["time_gyr"] if row["time_gyr"] is not None else 0.0
    brightness, temperature, _density = _merger_maps(
        (size, size), row["axis"], float(time_gyr), 4000.0 / size, seed=3)
    data = temperature if row["field"] in ("kT", "TeSZ") else np.log10(brightness)

    figure = plt.figure(figsize=(3, 3), dpi=100)
    axes = figure.add_axes((0, 0, 1, 1))
    axes.imshow(data, origin="lower", cmap="inferno")
    axes.set_axis_off()
    buffer = io.BytesIO()
    figure.savefig(buffer, format="png")
    plt.close(figure)
    return buffer.getvalue()


def make_region(row):
    """A DS9 region file, as the galaxy overlays use."""
    rng = np.random.default_rng(13)
    lines = ["# Region file format: DS9 version 4.1",
             "# SYNTHETIC placeholder, not simulation output",
             'global color=green width=1', "fk5"]
    for _ in range(25):
        lines.append("circle(%.6f,%.6f,2.000\")"
                     % (CRVAL[0] + rng.normal(0, 0.05),
                        CRVAL[1] + rng.normal(0, 0.05)))
    return ("\n".join(lines) + "\n").encode()


# --- bucket population ------------------------------------------------------

def selected_rows(files, sets):
    """The subset of the catalog the mock bucket materializes.

    Everything for the simulation and epochs the notebook walks through, plus
    one complete epoch of the first simulation of every other set, so that
    prefix listings look like the real thing.
    """
    keep = (files["set"] == DEMO_SET) & (files["simulation"] == DEMO_SIM) & \
        files["epoch"].isin(DEMO_EPOCHS)
    for name, sim_set in sets.items():
        if name == DEMO_SET:
            continue
        sim = next(iter(sim_set.sims.values()))
        keep |= ((files["set"] == name) & (files["simulation"] == sim.slug) &
                 (files["epoch"] == sim.filenos[len(sim.filenos) // 2]))
    return files[keep]


def populate(client, bucket, size=256, quiet=False):
    """Create the bucket and fill it with the index, a README and stand-in data."""
    import pyarrow.parquet as pq

    client.create_bucket(Bucket=bucket,
                         CreateBucketConfiguration={"LocationConstraint": "us-west-2"})
    # The same public read-only policy the Open Data CloudFormation template
    # installs. Without it, unsigned GetObject is refused -- which is exactly
    # the failure the notebook would hit against a misconfigured real bucket,
    # so it is worth reproducing here rather than working around.
    client.put_bucket_policy(Bucket=bucket, Policy=json.dumps({
        "Version": "2012-10-17",
        "Statement": [
            {"Sid": "AllowPublicRead", "Effect": "Allow", "Principal": "*",
             "Action": ["s3:GetObject"],
             "Resource": "arn:aws:s3:::%s/*" % bucket},
            {"Sid": "AllowPublicList", "Effect": "Allow", "Principal": "*",
             "Action": ["s3:ListBucket", "s3:GetBucketLocation"],
             "Resource": "arn:aws:s3:::%s" % bucket},
        ],
    }))
    client.put_object(Bucket=bucket, Key="README.txt", Body=README.encode(),
                      ContentType="text/plain")

    sets = load_sets()
    tables = {name: index.build_table(name, sets) for name in index.TABLES}
    for name, table in tables.items():
        buffer = io.BytesIO()
        pq.write_table(table, buffer, compression="zstd", use_dictionary=True)
        client.put_object(Bucket=bucket, Key=storage.index_key(name),
                          Body=buffer.getvalue())

    files = tables["files"].to_pandas()
    rows = selected_rows(files, sets)
    for _position, row in rows.iterrows():
        if row["format"] == "fits":
            body, content_type = make_fits(row, size), "application/fits"
        elif row["format"] == "png":
            body, content_type = make_png(row, size), "image/png"
        else:
            body, content_type = make_region(row), "text/plain"
        client.put_object(Bucket=bucket, Key=row["key"], Body=body,
                          ContentType=content_type)

    if not quiet:
        print("populated s3://%s with %d index tables, a README and %d data objects"
              % (bucket, len(tables), len(rows)))
    return len(rows)


def cmd_serve(args) -> int:
    import boto3
    from moto.server import ThreadedMotoServer

    server = ThreadedMotoServer(port=args.port, verbose=False)
    server.start()
    endpoint = "http://localhost:%d" % args.port
    client = boto3.client("s3", endpoint_url=endpoint, region_name="us-west-2",
                          aws_access_key_id="mock", aws_secret_access_key="mock")
    populate(client, args.bucket, size=args.size)
    print("serving %s at %s -- run the notebook with:" % (args.bucket, endpoint))
    print("    AWS_ENDPOINT_URL=%s AWS_DEFAULT_REGION=us-west-2 GCMC_BUCKET=%s"
          % (endpoint, args.bucket))
    print("Ctrl-C to stop.")
    try:
        import threading
        threading.Event().wait()
    except KeyboardInterrupt:
        pass
    finally:
        server.stop()
    return 0


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    subparsers = parser.add_subparsers(dest="command", required=True)
    serve = subparsers.add_parser("serve", help="run the mock bucket until interrupted")
    serve.add_argument("--port", type=int, default=5000)
    serve.add_argument("--bucket", default="gcmc-mock")
    serve.add_argument("--size", type=int, default=256,
                       help="pixels per side of the synthetic images (default: 256)")
    serve.set_defaults(func=cmd_serve)
    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
