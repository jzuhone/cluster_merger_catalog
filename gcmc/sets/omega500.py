"""Clusters drawn from the Omega500 cosmological simulation (Nelson et al. 2014)."""

import math
import os
from collections import OrderedDict

from gcmc.models import Simulation, SimulationSet, process_filenos

NOTES = [
    r"For the non-radiative simulation, there is no metallicity field; hence for computing "
    r"X-ray emissivities a constant metallicity of \(Z = 0.3~Z_\odot\) is assumed.",
    "All images are centered on the cluster potential minimum.",
]

ACKS = ""

fields = {}
fields["slice"] = ["dens","temp","velx","vely"]
fields["proj"] = ["xray","temp","dens","szy","szk"]
#fields["SZ"] = ["tau","temp","inty90","inty180","inty240"]
pngs = {}
pngs["slice"] = ["dens","temp"]
pngs["proj"] = ["xray","temp","dens","szy"]
#pngs["SZ"] = ["tau","inty240"]
#pngs["cxo_evt"] = ["counts"]

omega_physics = [("non_radiative", "1.0005")]

f = open(os.path.join(os.path.dirname(__file__), "halolist_a1.0005.txt"))
lines = f.readlines()
f.close()

halo_ids = []
halo_info = []

for line in lines[1:]:
    halo_dict = OrderedDict()
    words = line.strip().split()
    halo_ids.append(int(words[0]))
    for label, value in zip((r"M_{vir}", r"M_{200c}", r"M_{500c}"), words[1:4]):
        frac, exponent = math.modf(math.log10(float(value)))
        halo_dict[r"\(%s\)" % label] = (
            r"\(\rm{%5.3f \times 10^{%d}~M_\odot}\)" % (10 ** frac, exponent))
    halo_dict[r"\(r_{vir}\)"] = r"\(\rm{%s~Mpc}\)" % words[4]
    halo_dict[r"\(r_{200c}\)"] = r"\(\rm{%s~Mpc}\)" % words[5]
    halo_dict[r"\(r_{500c}\)"] = r"\(\rm{%s~Mpc}\)" % words[6]
    halo_info.append(halo_dict)
    
omega_dict = OrderedDict()
omega_dict[("non_radiative", "1.0005")] = Simulation("Non-Radiative, z = 0", process_filenos(halo_ids, fmt="%05d"),
                                                     fields, pngs, ["x", "y", "z"], ["x", "y", "z"], cat_type='halo',
                                                     halo_info=halo_info, hubble=70, omega_b=0.0469, sigma8=0.82)

SET = SimulationSet(
    name="omega500",
    title="Omega 500 Simulations",
    filespec="a%s_cl%s",
    cadence=0.0,
    box_size="500 comoving Mpc/h",
    cell_size="3.81 comoving kpc/h",
    sim_type="AMR",
    code="ART",
    primary_mass="",
    journals=[
        ("Nelson, K., Lau, E. T., Nagai, D., Rudd, D. H., & Yu, L. 2014, ApJ, 782, 107",
         "https://ui.adsabs.harvard.edu/abs/2014ApJ...782..107N"),
    ],
    notes=NOTES,
    sim_notes="",
    acks=ACKS,
    cosmo_warning=False,
    redshift="",
    sims=omega_dict,
    physics=omega_physics,
)
