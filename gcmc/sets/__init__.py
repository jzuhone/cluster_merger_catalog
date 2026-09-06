"""The simulation sets that make up the catalog.

To add a set, drop a module in this package that defines a module-level ``SET``
of type :class:`gcmc.models.SimulationSet`, then list it in ``SET_MODULES``
below, under the section of the catalog it belongs to.
"""

from importlib import import_module
from typing import Dict, List, Tuple

from gcmc.models import SimulationSet

#: Sections of the "Simulations" page, in display order, and the set modules in each.
SECTIONS: List[Tuple[str, List[str]]] = [
    ("N-body/Hydrodynamic Binary Mergers", ["fiducial", "sloshing"]),
    ("Hydrodynamic Binary Mergers with Rigid Gravitational Potentials",
     ["virgo", "sloshing_magnetic"]),
    ("Clusters in Cosmological Simulations", ["omega500"]),
]

SET_MODULES: List[str] = [name for _, names in SECTIONS for name in names]


def load_sets() -> Dict[str, SimulationSet]:
    """Import every set module and return its ``SET``, keyed by set name."""
    sets = {}
    for module_name in SET_MODULES:
        module = import_module("gcmc.sets.%s" % module_name)
        sets[module.SET.name] = module.SET
    return sets
