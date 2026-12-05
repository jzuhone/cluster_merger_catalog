"""A Parquet index of the catalog, written to the bucket's ``metadata/`` prefix.

The catalog is tens of thousands of small FITS and PNG objects spread over a
deep key hierarchy. Listing them with ``ListObjectsV2`` to find, say, every
X-ray projection along ``z`` means paging through the whole bucket. The index
answers those questions in one ``GetObject``.

Three tables, all derived from the simulation definitions in ``gcmc/sets`` --
nothing here reads the data itself, so the index can be built and published
before (or alongside) an upload:

``files``
    One row per object: which simulation and epoch it belongs to, what it
    shows, and its key.
``simulations``
    One row per simulation: code, box size, cosmology, cadence, axes.
``fields``
    The data dictionary: what each FITS extension and image name means.

Written with ``storage.index_key()``, so the keys follow the same configuration
as the data objects themselves.
"""

from typing import Any, Dict, Iterator, List, Optional

import pyarrow as pa
import pyarrow.parquet as pq

from gcmc import storage
from gcmc.models import NAME_MAP, UNIT_MAP
from gcmc.sets import load_sets

#: The tables written by :func:`write_index`, in dependency order.
TABLES = ("simulations", "files", "fields")

FILES_SCHEMA = pa.schema([
    ("set", pa.string()),
    ("simulation", pa.string()),
    ("epoch", pa.string()),
    ("time_gyr", pa.float64()),
    ("halo_id", pa.int32()),
    ("image_type", pa.string()),
    ("axis", pa.string()),
    ("field", pa.string()),
    ("format", pa.string()),
    ("extensions", pa.list_(pa.string())),
    ("key", pa.string()),
])

SIMULATIONS_SCHEMA = pa.schema([
    ("set", pa.string()),
    ("set_title", pa.string()),
    ("simulation", pa.string()),
    ("name", pa.string()),
    ("code", pa.string()),
    ("sim_type", pa.string()),
    ("box_size", pa.string()),
    ("cell_size", pa.string()),
    ("primary_mass", pa.string()),
    ("catalog_type", pa.string()),
    ("n_epochs", pa.int32()),
    ("cadence_gyr", pa.float64()),
    ("proj_axes", pa.list_(pa.string())),
    ("slice_axes", pa.list_(pa.string())),
    ("image_types", pa.list_(pa.string())),
    ("hubble", pa.float64()),
    ("omega_m", pa.float64()),
    ("omega_l", pa.float64()),
    ("omega_b", pa.float64()),
    ("sigma8", pa.float64()),
    ("redshift", pa.float64()),
])

FIELDS_SCHEMA = pa.schema([
    ("image_type", pa.string()),
    ("field", pa.string()),
    ("display_name", pa.string()),
    ("description", pa.string()),
])


def _plain(text: str) -> str:
    r"""Strip the ``\(...\)`` MathJax delimiters, leaving the LaTeX source."""
    return text.replace(r"\(", "").replace(r"\)", "").strip()


def _number(value: Any) -> Optional[float]:
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def file_rows(sets: Optional[Dict] = None) -> Iterator[Dict[str, Any]]:
    """One row per object in the catalog.

    The order and composition must match :func:`gcmc.storage.epoch_keys`; the
    test suite asserts that the two agree exactly.
    """
    for sim_set in (sets if sets is not None else load_sets()).values():
        for sim in sim_set.sims.values():
            is_epoch = sim.cat_type == "epoch"
            for fileno in sim.filenos:
                common = {
                    "set": sim_set.name,
                    "simulation": sim.slug,
                    "epoch": fileno,
                    "time_gyr": float(fileno) * sim_set.cadence if is_epoch else None,
                    "halo_id": None if is_epoch else int(fileno),
                }
                for itype in sim.itypes:
                    axes = sim.slice_axes if itype == "slice" else sim.proj_axes
                    # The FITS extensions documented for this image type. Event
                    # lists and galaxy tables have no field descriptions, and
                    # are left null rather than guessed at.
                    extensions = sorted(sim.unit_map.get(itype, {})) or None
                    for axis in axes:
                        stem = storage.basename(sim, fileno, itype, axis,
                                                sim_set.filespec)
                        yield dict(common, image_type=itype, axis=axis, field=None,
                                   format="fits", extensions=extensions,
                                   key=storage.key(sim, fileno, stem + ".fits"))
                        if itype == "galaxies":
                            yield dict(common, image_type=itype, axis=axis,
                                       field=None, format="reg", extensions=None,
                                       key=storage.key(sim, fileno, stem + ".reg"))
                        for field in sim.sname_map[itype].values():
                            name = "%s_%s.png" % (stem, field)
                            yield dict(common, image_type=itype, axis=axis,
                                       field=field, format="png", extensions=None,
                                       key=storage.key(sim, fileno, name))


def simulation_rows(sets: Optional[Dict] = None) -> Iterator[Dict[str, Any]]:
    """One row per simulation, carrying the metadata shown on the website."""
    for sim_set in (sets if sets is not None else load_sets()).values():
        for sim in sim_set.sims.values():
            cosmo = sim.cosmo
            yield {
                "set": sim_set.name,
                "set_title": sim_set.title,
                "simulation": sim.slug,
                "name": _plain(sim.name),
                "code": sim_set.code,
                "sim_type": sim_set.sim_type,
                "box_size": _plain(sim_set.box_size),
                "cell_size": _plain(sim_set.cell_size),
                "primary_mass": _plain(sim_set.primary_mass) or None,
                "catalog_type": sim.cat_type,
                "n_epochs": len(sim.filenos),
                "cadence_gyr": sim_set.cadence if sim.cat_type == "epoch" else None,
                "proj_axes": list(sim.proj_axes),
                "slice_axes": list(sim.slice_axes),
                "image_types": list(sim.itypes),
                "hubble": _number(cosmo.hubble),
                "omega_m": _number(cosmo.omega_m),
                "omega_l": _number(cosmo.omega_l),
                "omega_b": _number(cosmo.omega_b),
                "sigma8": _number(cosmo.sigma8),
                "redshift": _number(sim_set.redshift),
            }


def field_rows() -> Iterator[Dict[str, Any]]:
    """The data dictionary: one row per (image type, field) the catalog defines."""
    for itype, names in NAME_MAP.items():
        for short, (filename, display) in names.items():
            description = UNIT_MAP.get(itype, {}).get(short)
            yield {
                "image_type": itype,
                "field": filename,
                "display_name": display,
                "description": _plain(description) if description else None,
            }


def build_table(name: str, sets: Optional[Dict] = None) -> pa.Table:
    """Build one named table of the index."""
    if name == "files":
        return pa.Table.from_pylist(list(file_rows(sets)), schema=FILES_SCHEMA)
    if name == "simulations":
        return pa.Table.from_pylist(list(simulation_rows(sets)),
                                    schema=SIMULATIONS_SCHEMA)
    if name == "fields":
        return pa.Table.from_pylist(list(field_rows()), schema=FIELDS_SCHEMA)
    raise ValueError("unknown table %r (expected one of %s)" % (name, ", ".join(TABLES)))


def write_index(output_dir: str, sets: Optional[Dict] = None) -> Dict[str, str]:
    """Write every table under ``output_dir``, laid out as it is in the bucket.

    Returns a mapping of table name to the local path written, whose relative
    part is the object key the table should be uploaded to.
    """
    import os

    if sets is None:
        sets = load_sets()
    written = {}
    for name in TABLES:
        path = os.path.join(output_dir, storage.index_key(name))
        os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
        # Compression and dictionary encoding matter here: the files table is
        # mostly repeated short strings, and compresses by well over 100x.
        pq.write_table(build_table(name, sets), path, compression="zstd",
                       use_dictionary=True)
        written[name] = path
    return written
