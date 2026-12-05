"""Simulations of the Virgo cold fronts (ZuHone et al. 2015; Werner et al. 2016)."""

from collections import OrderedDict
from copy import deepcopy

from gcmc.models import Simulation, SimulationSet, process_filenos

SUBCLUSTER_TABLE = (
    "https://data.gcmc.hub.yt/virgo/subcluster_trajectory.txt"
)

NOTES = [
    r"There is no metallicity field in these simulations; hence for computing X-ray "
    r"emissivities a constant metallicity of \(Z = 0.3~Z_\odot\) is assumed.",
    "Simulations with viscosity and/or thermal conduction were restarted from their "
    "corresponding ideal HD/MHD simulations at core passage, hence for these simulations "
    "there are no earlier snapshots available.",
    "For each simulation, the main cluster is fixed at **r** = [0, 0, 0] kpc. "
    "A tab-separated ASCII table containing the subcluster position, velocity, "
    "and acceleration as a function of time may be found "
    "[here](%s)." % SUBCLUSTER_TABLE,
]

ACKS = (
    "This set of simulations was performed using the Pleiades supercomputer at NASA's "
    "Ames Research Center."
)

fields = {}
fields["slice"] = ["dens","temp","bmag","velx","vely"]
fields["proj"] = ["xray","temp","szy","szk","rm"]
fields["SZ"] = []
pngs = {}
pngs["slice"] = ["dens","temp","bmag"]
pngs["proj"] = ["xray","temp","szy","rm"]
pngs["cxo_evt"] = ["counts"]
pngs["SZ"] = []

fields_nomag = deepcopy(fields)
fields_nomag["slice"].remove("bmag")
fields_nomag["proj"].remove("rm")

pngs_nomag = deepcopy(pngs)
pngs_nomag["slice"].remove("bmag")
pngs_nomag["proj"].remove("rm")

virgo_dict = OrderedDict()
virgo_dict["nomag"] = Simulation("Unmagnetized, Inviscid",
                                 process_filenos([0, 18, 20, 22, 24, 26,
                                 28, 30, 32, 34, 36, 38, 40, 42, 44, 46,
                                 48, 50, 52, 54]), fields_nomag, pngs_nomag,
                                 ["x", "y", "z"], ["z"])
virgo_dict["nomag_visc"] = Simulation("Unmagnetized, 10% Isotropic Spitzer Viscosity",
                                      process_filenos([22, 24, 26, 28, 30, 32, 34, 36,
                                      38, 40, 42, 44, 46, 48, 50, 52, 54]), fields_nomag,
                                      pngs_nomag, ["x", "y", "z"], ["z"])
virgo_dict["novisc"] = Simulation(r"\(\beta\) = 1000, Inviscid",
                                  process_filenos([0, 18, 20, 22, 24,
                                  26, 28, 30, 32, 34, 36, 38, 40, 42,
                                  44, 46, 48, 50, 52, 54]), fields, pngs,
                                  ["x", "y", "z"], ["z"])
virgo_dict["beta_100"] = Simulation(r"\(\beta\) = 100, Inviscid",
                                    process_filenos([0, 18, 20, 22, 24,
                                    26, 28, 30, 32, 34, 36, 40, 42, 44,
                                    46, 48, 50, 52, 54]), fields, pngs,
                                    ["x", "y", "z"], ["z"])
virgo_dict["avisc1"] = Simulation(r"\(\beta\) = 1000, Braginskii Viscosity",
                                  process_filenos([22, 24, 26, 28, 30, 32, 34,
                                  36, 38, 40, 42, 44, 46, 48, 50, 52, 54]), fields,
                                  pngs, ["x", "y", "z"], ["z"])
virgo_dict["ivisc1"] = Simulation(r"\(\beta\) = 1000, Isotropic Spitzer Viscosity",
                                  process_filenos([22, 24, 26, 28, 30, 32, 34, 36, 38,
                                  40, 42, 44, 46, 48, 50, 52, 54]), fields, pngs,
                                  ["x", "y", "z"], ["z"])
virgo_dict["ivisc0.1"] = Simulation(r"\(\beta\) = 1000, 10% Isotropic Spitzer Viscosity",
                                    process_filenos([22, 24, 26, 28, 30, 32, 34, 36, 38, 40,
                                    42, 44, 46, 48, 50, 52, 54]), fields, pngs, ["x", "y", "z"], ["z"])
virgo_dict["cond"] = Simulation(r"\(\beta\) = 1000, Anisotropic Thermal Conduction",
                                process_filenos([22, 24, 26, 28, 30, 32, 34, 36, 38, 40,
                                42, 44, 46, 48, 50, 52, 54]), fields, pngs, ["x", "y", "z"], ["z"])
virgo_dict["cond_visc"] = Simulation(r"\(\beta\) = 1000, Braginskii Viscosity, Anisotropic Thermal Conduction",
                                     process_filenos([22, 24, 26, 28, 30, 32, 34, 36, 38, 40, 42, 44, 46, 48, 50,
                                     52, 54]), fields, pngs, ["x", "y", "z"], ["z"])

virgo_physics = list(virgo_dict.keys())

SET = SimulationSet(
    name="virgo",
    title="Simulations of the Virgo Cold Fronts with Magnetic Fields and Viscosity",
    filespec="virgo_%s.%s",
    cadence=0.05,
    box_size="4 Mpc",
    cell_size="0.488-0.977 kpc",
    sim_type="SMR",
    code="Athena",
    primary_mass=r"M_{200} = 1.51\times10^{14}~M_{\odot}",
    journals=[
        ("ZuHone, J. A., Kunz, M. W., Markevitch, M., Stone, J. M., & Biffi, V. 2015, "
         "ApJ, 798, 90",
         "https://ui.adsabs.harvard.edu/abs/2015ApJ...798...90Z"),
        ("Werner, N., ZuHone, J. A., Zhuravleva, I., et al. 2016, MNRAS, 455, 846",
         "https://ui.adsabs.harvard.edu/abs/2016MNRAS.455..846W"),
    ],
    notes=NOTES,
    sim_notes=r"For the following simulations, \(\beta = p_{\rm th}/p_B\).",
    acks=ACKS,
    cosmo_warning=True,
    redshift=0.0036,
    sims=virgo_dict,
    physics=virgo_physics,
)
