title: Frequently Asked Questions

[TOC]

## What software can I use to analyze this data?

Since the primary data products are FITS images and tables, you can use the standard tools
that work with astronomical data in the FITS format, such as:

* [ds9](https://ds9.si.edu)
* [HEASOFT](https://heasarc.gsfc.nasa.gov/lheasoft/)
* [CIAO](https://cxc.cfa.harvard.edu/ciao/)
* [Astropy](https://www.astropy.org)
* [pyregion](https://pyregion.readthedocs.io/en/latest/)
* [APLpy](https://aplpy.github.io/)
* [Glue](https://glueviz.org/)

[yt also has some support for analyzing and visualizing FITS image and X-ray event
data.](https://yt-project.org/doc/examining/loading_data.html#fits-data)

## How do I download a lot of files at once?

Every simulation page and epoch page links a `files.txt` containing one download URL per
line, which works with `wget -i`, `xargs curl`, or any download manager. For anything
large, use [rclone](https://rclone.org) against the catalog's public bucket. See
[How to Use the Catalog](how-to-use.html#downloading-data-in-bulk) for the exact commands.

The catalog no longer serves generated ZIP archives of whole folders. They were slow to
build, could not be resumed if the transfer dropped, and ran into the 4 GB limits of some
ZIP tools. A URL list plus a resumable downloader is faster and far more reliable at these
sizes.

## Why does the resolution appear to be non-uniform in many of the images?

Because it actually is non-uniform. These simulations are run with
[adaptive mesh refinement (AMR)](https://en.wikipedia.org/wiki/Adaptive_mesh_refinement),
a technique for solving physics equations on a mesh which allows for different parts of the
grid to be at higher resolution than others. In these simulations, the mesh is refined on
sharp jumps in the density and temperature (e.g., shocks and cold fronts), as well as on
regions of high density (e.g., the cores of clusters). In static mesh refinement (SMR)
simulations, the refinement pattern is set from the beginning of the simulation and is
static in time. More details on how the mesh refinement in these simulations works can be
found in the original papers associated with the simulations or in any of the method papers
associated with AMR/SMR codes (e.g.,
[FLASH](https://www.sciencedirect.com/science/article/pii/S0167819109000945),
[Enzo](https://ui.adsabs.harvard.edu/abs/2014ApJS..211...19B), or
[Athena](https://ui.adsabs.harvard.edu/abs/2008ApJS..178..137S)).

## Why are the *Chandra* events not at the normal resolution? Where are the chips?

These are not "standard" X-ray events files. The main differences with normal events files
are:

* The pixel sizes correspond to the minimum resolution of the simulation, given the angular
  diameter distance to the source
* A uniform ACIS-I response has been assumed over the entire image
* No PSF smoothing has been applied, since the pixel sizes are much larger than the PSF

The idea is not to create an exact simulation, but one that approximates the statistical
properties of what the source would look like while allowing one to use standard X-ray
tools to analyze the spectral and spatial properties of the data. If you have any issues
applying standard X-ray analysis to these files,
[submit a bug report](https://github.com/jzuhone/cluster_merger_catalog/issues/).

## Why is background not included in the simulated X-ray event files?

Though the events have been simulated for a particular detector, *Chandra*'s ACIS-I, it
seemed prudent to not include background events and instead let the end-user decide what
background to simulate, if any. For example, one could use background events from the
[ACIS blank-sky background files](https://cxc.harvard.edu/ciao/threads/acisbackground/).

## You didn't include projections in my favorite wavelength range. Why not?

Mainly for lack of time, but also for lack of knowledge about the best way to go about it.
If you have some ideas of other derived data products that may be useful, do not hesitate
to [hit up the mailing list](https://groups.google.com/forum/#!forum/gcmc).

## I have some really cool data I'd like to include in the catalog. How can I do this?

If you have some galaxy cluster-related simulation data that fits within the goals of the
catalog, please [contact the mailing list](https://groups.google.com/forum/#!forum/gcmc)
and we can discuss getting it set up.

## How do I cite the catalog?

Watch this space for a future journal reference. For now, include this text in the
acknowledgments:

> This work made use of data from the Galaxy Cluster Merger Catalog
> (https://gcmc.hub.yt).

## Is the data licensed?

The data is made available under
[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).

## Where was the data generated?

On each simulation set page there is an "Acknowledgements" section which details the
computational resources used to perform the simulations. At this time, most of the
simulations and the mock observations were produced using
[NASA's Pleiades Supercomputer](https://www.nas.nasa.gov/hecc/resources/pleiades.html).

## I found a problem! How do I report it?

Please report any problems on our
[GitHub issues page](https://github.com/jzuhone/cluster_merger_catalog/issues/).

## I have a question that isn't answered here. How do I get more information?

If you have a question related to the catalog itself, contact
[the mailing list](https://groups.google.com/forum/#!forum/gcmc). If you have questions
regarding yt, see the [yt community page](https://yt-project.org/community.html).
