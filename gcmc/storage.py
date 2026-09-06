"""Where the data files live, and what they are called.

The catalog used to resolve every single image and FITS file by querying the
Girder search API at build time -- roughly 50,000 HTTP round trips per build,
each of which could return the wrong item or nothing at all.

Instead, object keys are derived from the simulation definitions. A file's URL is
its key appended to a base URL, so the build needs no network access, and moving
the data to a different bucket or provider is a one-line configuration change.

Layout, which is the same as the old Girder folder hierarchy::

    <set>/<sim path...>/<fileno>/<filename>

For example::

    fiducial/1to1_b0/0190/fiducial_1to1_b0_hdf5_plt_cnt_0190_proj_z.fits
    omega500/non_radiative/1.0005/00001/a1.0005_cl00001_slice_x_density.png
"""

import os
from typing import List, Optional
from urllib.parse import quote

#: Base URL the data is served from. Override with the GCMC_DATA_URL environment
#: variable to build against a staging bucket or a local copy of the data.
DATA_URL = os.environ.get(
    "GCMC_DATA_URL", "https://data.gcmc.hub.yt"
).rstrip("/")

#: Base URL the site itself is served from, used for absolute links.
SITE_URL = os.environ.get("GCMC_SITE_URL", "https://gcmc.hub.yt").rstrip("/")

#: Where JS9 is loaded from. Set GCMC_JS9_URL to a local path such as
#: "/js9" to serve a vendored copy instead of the one at js9.si.edu.
JS9_URL = os.environ.get("GCMC_JS9_URL", "https://js9.si.edu/js9/dev").rstrip("/")


def basename(sim, fileno: str, itype: str, axis: str, filespec: str) -> str:
    """The filename stem shared by one epoch's FITS file and its rendered images."""
    if itype == "galaxies":
        stem = "_".join([sim.set_name, sim.filespec_key, fileno])
    else:
        stem = filespec % (sim.filespec_key, fileno)
    return "%s_%s_%s" % (stem, itype, axis)


def key(sim, fileno: str, filename: str) -> str:
    """The object key for one file belonging to a given simulation and epoch."""
    return "/".join([sim.set_name, *sim.path_parts, fileno, filename])


def url(path: str) -> str:
    """Turn an object key into a full download URL."""
    return "%s/%s" % (DATA_URL, quote(path))


def fits_url(sim, fileno: str, itype: str, axis: str, filespec: str) -> str:
    name = basename(sim, fileno, itype, axis, filespec) + ".fits"
    return url(key(sim, fileno, name))


def region_url(sim, fileno: str, axis: str, filespec: str) -> str:
    name = basename(sim, fileno, "galaxies", axis, filespec) + ".reg"
    return url(key(sim, fileno, name))


def png_url(sim, fileno: str, itype: str, axis: str, field: str, filespec: str) -> str:
    name = "%s_%s.png" % (basename(sim, fileno, itype, axis, filespec), field)
    return url(key(sim, fileno, name))


def epoch_keys(sim, fileno: str, filespec: str) -> List[str]:
    """Every object key belonging to one epoch, in a stable order.

    This is the authoritative list of what should exist in storage for an epoch:
    it drives the per-epoch file listings on the site and the ``gcmc check``
    command that verifies the bucket against the definitions.
    """
    keys: List[str] = []
    for itype in sim.itypes:
        axes = sim.slice_axes if itype == "slice" else sim.proj_axes
        for axis in axes:
            stem = basename(sim, fileno, itype, axis, filespec)
            keys.append(key(sim, fileno, stem + ".fits"))
            if itype == "galaxies":
                keys.append(key(sim, fileno, stem + ".reg"))
            for field in sim.sname_map[itype].values():
                keys.append(key(sim, fileno, "%s_%s.png" % (stem, field)))
    return keys


def sim_keys(sim, filespec: str) -> List[str]:
    """Every object key belonging to a whole simulation."""
    return [k for fileno in sim.filenos for k in epoch_keys(sim, fileno, filespec)]


def format_size(nbytes: Optional[int]) -> Optional[str]:
    """Format a byte count as a human-readable size, or None if unknown."""
    if not nbytes:
        return None
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if nbytes < 1024 or unit == "TB":
            return "%.2f %s" % (nbytes, unit) if unit != "B" else "%d B" % nbytes
        nbytes /= 1024.0
    return None
