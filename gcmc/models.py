"""Data model for the Galaxy Cluster Merger Catalog.

A catalog is a list of :class:`SimulationSet` objects, each holding a number of
:class:`Simulation` objects, each of which has a number of "epochs" (or halos).

Nothing in here touches the network. Field descriptions and simulation names are
written as Markdown with inline LaTeX in ``\\(...\\)`` delimiters, which MathJax
renders in the browser.
"""

from dataclasses import dataclass, field as dc_field
from typing import Dict, List, Optional, Sequence, Tuple, Union

#: Human-readable descriptions of every field that may appear in a FITS file,
#: keyed by image type and then by the short field name used in the set modules.
UNIT_MAP: Dict[str, Dict[str, str]] = {
    "slice": {
        "dens": r"Gas density in units of \({\rm M_\odot~kpc^{-3}}\)",
        "pden": r"Dark matter density in units of \({\rm M_\odot~kpc^{-3}}\)",
        "temp": r"Gas temperature in units of keV",
        "velx": r"The x-component of the gas velocity in units of \({\rm km~s^{-1}}\)",
        "vely": r"The y-component of the gas velocity in units of \({\rm km~s^{-1}}\)",
        "bmag": r"The magnetic field strength in units of \({\rm \mu{G}}\)",
        "clr1": r"Mass fraction of gas from the primary cluster",
        "clr2": r"Mass fraction of gas from the secondary cluster",
    },
    "proj": {
        "xray": r"X-ray photon surface brightness in the 0.5-7.0 keV (observer) band, "
                r"in units of \({\rm photons~s^{-1}~{cm}^{-2}~{arcsec}^{-2}}\)",
        "temp": r"Emission-weighted projected temperature in units of keV",
        "dens": r"Total mass density (gas and dark matter) in units of \({\rm M_\odot~{kpc}^{-2}}\)",
        "szy": r"Integrated y-parameter for the thermal Sunyaev-Zeldovich (S-Z) effect",
        "szk": r"Integrated y-parameter for the kinetic S-Z effect",
        "rm": r"Faraday rotation measure in units of \({\rm rad~m^{-2}}\)",
    },
    "SZ": {
        "tau": r"Compton optical depth of the cluster gas",
        "temp": r"Mass-weighted projected temperature in units of keV",
        "inty90": r"S-Z signal at 90 GHz in units of \({\rm MJy~{steradian}^{-1}}\)",
        "inty180": r"S-Z signal at 180 GHz in units of \({\rm MJy~{steradian}^{-1}}\)",
        "inty240": r"S-Z signal at 240 GHz in units of \({\rm MJy~{steradian}^{-1}}\)",
    },
}

#: Maps the short field name used in the set modules to
#: ``(name as it appears in filenames and FITS extensions, display name)``.
NAME_MAP: Dict[str, Dict[str, Tuple[str, str]]] = {
    "slice": {
        "dens": ("density", "Density"),
        "temp": ("kT", "Temperature"),
        "bmag": ("magnetic_field_strength", "Magnetic Field Strength"),
        "pden": ("dark_matter_density", "Dark Matter Density"),
        "velx": ("velocity_x", "X-Velocity"),
        "vely": ("velocity_y", "Y-Velocity"),
        "clr1": ("clr1", "Primary Mass Fraction"),
        "clr2": ("clr2", "Secondary Mass Fraction"),
    },
    "proj": {
        "xray": ("xray_emissivity", "X-ray Emissivity"),
        "temp": ("kT", "Temperature"),
        "dens": ("total_density", "Total Density"),
        "szy": ("szy", "Compton-y"),
        "szk": ("sz_kinetic", "Compton-y Kinetic"),
        "rm": ("rotation_measure", "Faraday Rotation Measure"),
    },
    "SZ": {
        "tau": ("Tau", "Compton Optical Depth"),
        "temp": ("TeSZ", "Temperature"),
        "inty90": ("90_GHz", "S-Z Signal (90 GHz)"),
        "inty180": ("180_GHz", "S-Z Signal (180 GHz)"),
        "inty240": ("240_GHz", "S-Z Signal (240 GHz)"),
    },
    "cxo_evt": {"counts": ("counts", "ACIS-I Counts Map")},
    "galaxies": {"ppv": ("ppv", "Galaxy Positions and Velocities")},
}

#: Display headings for each image type, used on the epoch pages.
ITYPE_TITLES = {
    "slice": "Slices",
    "proj": "Projections",
    "SZ": "S-Z Projections",
    "cxo_evt": "X-ray Events",
    "galaxies": "Galaxies",
}

#: The FITS extension JS9 should display first for each image type.
JS9_DEFAULT_EXTENSION = {
    "slice": "DENSITY",
    "proj": "XRAY_EMISSIVITY",
    "SZ": "180_GHZ",
    "cxo_evt": "EVENTS",
}


def process_filenos(filenos: Sequence[int], fmt: str = "%04d") -> List[str]:
    """Format a list of integer file numbers as the zero-padded strings used in filenames."""
    return [fmt % fileno for fileno in filenos]


@dataclass
class Cosmology:
    hubble: float = 71
    omega_m: float = 0.27
    omega_l: float = 0.73
    omega_b: Optional[float] = None
    sigma8: Optional[float] = None


class Simulation:
    """A single simulation: a named sequence of epochs (or halos) with images and FITS files.

    Parameters
    ----------
    name
        Display name, e.g. ``"R = 1:1, b = 0 kpc"``. May contain inline LaTeX.
    filenos
        Zero-padded epoch (or halo) identifiers, in order.
    fields
        Mapping of image type to the short names of the fields present in that
        type's FITS file. Determines the field tables shown on the epoch pages.
    pngs
        Mapping of image type to the short names of the fields for which a
        rendered PNG exists. Determines which images are shown.
    proj_axes
        Lines of sight along which projections were taken.
    slice_axes
        Lines of sight along which slices were taken.
    cat_type
        ``"epoch"`` for time sequences, ``"halo"`` for a set of halos.
    halo_info
        Optional per-halo property tables, one dict per entry in ``filenos``.
    """

    def __init__(self, name, filenos, fields, pngs, proj_axes, slice_axes,
                 cat_type="epoch", halo_info=None, hubble=71, omega_m=0.27,
                 omega_l=0.73, **kwargs):
        self.name = name
        self.filenos = list(filenos)
        self.proj_axes = list(proj_axes)
        self.slice_axes = list(slice_axes)
        self.cat_type = cat_type
        self.halo_info = halo_info
        self.fields = fields
        self.pngs = pngs

        # Short (filename) and long (display) names for every field with a PNG.
        self.sname_map: Dict[str, Dict[str, str]] = {}
        self.lname_map: Dict[str, Dict[str, str]] = {}
        for itype, names in pngs.items():
            self.sname_map[itype] = {n: NAME_MAP[itype][n][0] for n in names}
            self.lname_map[itype] = {n: NAME_MAP[itype][n][1] for n in names}

        # Descriptions of every field in each FITS file, keyed by FITS extension name.
        self.unit_map: Dict[str, Dict[str, str]] = {}
        for itype, names in fields.items():
            self.unit_map[itype] = {
                NAME_MAP[itype][n][0]: UNIT_MAP[itype][n] for n in names
            }

        self.cosmo = Cosmology(hubble=hubble, omega_m=omega_m, omega_l=omega_l,
                               omega_b=kwargs.get("omega_b"),
                               sigma8=kwargs.get("sigma8"))

        # Set by SimulationSet.__post_init__.
        self.key: Union[str, Tuple[str, ...]] = ""
        self.set_name: str = ""

    @property
    def path_parts(self) -> List[str]:
        """The storage path components for this simulation, below the set name."""
        return list(self.key) if isinstance(self.key, tuple) else [self.key]

    @property
    def slug(self) -> str:
        """The single path segment used for this simulation's directory on the website."""
        return "_".join(self.path_parts)

    @property
    def filespec_key(self) -> str:
        """The value substituted into the set's ``filespec`` for this simulation."""
        return self.path_parts[-1]

    @property
    def itypes(self) -> List[str]:
        """Image types that have both a FITS file and at least one rendered image."""
        return [i for i in self.pngs if self.pngs[i]]

    def epoch_label(self, fileno: str, cadence: float) -> str:
        """The human-readable label for one epoch, e.g. ``"t = 3.80 Gyr"``."""
        if self.cat_type == "epoch":
            return "t = %4.2f Gyr" % (float(fileno) * cadence)
        return "Halo ID %d" % int(fileno)


@dataclass
class SimulationSet:
    """A group of simulations from a single investigation, with shared metadata."""

    name: str                       # URL slug, e.g. "fiducial"
    title: str                      # Display title of the set
    filespec: str                   # Printf template: filespec % (sim_key, fileno)
    cadence: float                  # Gyr between successive file numbers
    box_size: str
    cell_size: str
    sim_type: str
    code: str
    sims: Dict[Union[str, Tuple[str, ...]], Simulation]
    journals: List[Tuple[str, str]] = dc_field(default_factory=list)
    notes: List[str] = dc_field(default_factory=list)
    sim_notes: str = ""
    primary_mass: str = ""
    acks: str = ""
    cosmo_warning: bool = False
    redshift: Union[str, float] = ""
    #: Keys of simulations that differ only in input physics, and so are worth
    #: cross-linking at the same epoch.
    physics: List[Union[str, Tuple[str, ...]]] = dc_field(default_factory=list)

    def __post_init__(self):
        for key, sim in self.sims.items():
            sim.key = key
            sim.set_name = self.name

    @property
    def cosmo(self) -> Cosmology:
        """The cosmology of the set, taken from its first simulation."""
        return next(iter(self.sims.values())).cosmo

    def physics_variants(self, fileno: str) -> List[Simulation]:
        """Sibling simulations that also have the given epoch, for cross-linking."""
        return [self.sims[k] for k in self.physics
                if k in self.sims and fileno in self.sims[k].filenos]
