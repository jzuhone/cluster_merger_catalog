title: How to Use the Catalog

This page describes how to interact with and obtain the data in the catalog. There is a
hierarchy of three page types to work with: the "set page", the "simulation page", and the
"epoch page".

## The Set Page

The set page describes the general characteristics of a set of simulations from a
particular investigation and provides links to the individual simulations. This page links
to the original journal articles the simulation data appeared in, as well as basic
characteristics of the simulation data including the size of the domain, the finest cell
size, the characteristic mass of the clusters, and the assumed cosmology.

The set pages are all linked from [The Simulation Data](simulations.html).

## The Simulation Page

Clicking a simulation's link from the set page takes you to a simulation page, which shows
various quantities projected along the z-axis for every epoch of the simulation that is
available. The different epochs can be navigated using the slider. The buttons above the
slider switch the line of sight. Clicking a set of images takes you to the images and files
for that particular epoch.

## The Epoch Page

This page is where you can examine images from a particular simulation epoch in more detail
and obtain data. From this page you can:

1. **Examine the images.** Click any image to enlarge it.
2. **Download FITS files.** Download links are provided for all of the FITS files for this
   particular epoch.
3. **Choose a line of sight.** Changing the axis in the drop-down menu updates the images
   and the file links together. Fields that were only computed along one axis (slices,
   usually) stay put and are marked as such.
4. **Open FITS files in JS9.** [JS9](https://js9.si.edu) displays astronomical images in the
   browser. Links on each epoch page open a FITS file in the JS9 window at the bottom of
   the page, and the drop-down menu above it navigates between the HDUs in the file.

## Downloading Data in Bulk

Individual files are plain HTTPS downloads, so anything that speaks HTTP will do. For whole
epochs or whole simulations, each page publishes a `files.txt` listing every download URL,
one per line. This is more reliable than a single large archive, and it lets you resume
interrupted transfers and parallelize:

```
# every file for one epoch
curl -sL https://gcmc.hub.yt/fiducial/1to3_b1/0190.files.txt | xargs -P4 -n1 curl -sfOL

# every file for one simulation
wget -i https://gcmc.hub.yt/fiducial/1to3_b1/files.txt
```

For large transfers, [rclone](https://rclone.org) is the better tool, since it retries,
resumes, and verifies checksums. Configure a remote pointing at the catalog's public
bucket once — leaving the credentials empty makes rclone send unsigned requests, which is
what a public bucket wants:

```
rclone config create gcmc s3 \
    provider=AWS \
    region=us-west-2 \
    access_key_id= secret_access_key=
```

Then copy any part of the hierarchy, which is laid out as
`data/<set>/<simulation>/<epoch>/`:

```
rclone copy -P gcmc:BUCKET/data/fiducial/1to3_b1/0190 ./0190      # one epoch
rclone copy -P gcmc:BUCKET/data/fiducial/1to3_b1     ./1to3_b1    # one simulation
rclone copy -P gcmc:BUCKET/data/fiducial             ./fiducial   # a whole set
```

The AWS CLI does the same thing, and `--no-sign-request` is the equivalent of the empty
credentials above:

```
aws s3 sync --no-sign-request s3://BUCKET/data/fiducial/1to3_b1/0190 ./0190
```

Because filenames are predictable, you can also construct URLs yourself. A file is always
at:

```
https://data.gcmc.hub.yt/data/<set>/<simulation>/<epoch>/<stem>_<type>_<axis>[_<field>].<ext>
```

for example:

```
https://data.gcmc.hub.yt/data/fiducial/1to3_b1/0190/fiducial_1to3_b1_hdf5_plt_cnt_0190_proj_z.fits
https://data.gcmc.hub.yt/data/fiducial/1to3_b1/0190/fiducial_1to3_b1_hdf5_plt_cnt_0190_proj_z_kT.png
```

## Finding Files Without Listing the Bucket

Alongside the data, the bucket publishes a small Parquet index under `metadata/`. It has
one row per object — which simulation and epoch it belongs to, what it shows, and its
key — so searching the catalog is one download rather than an exhaustive listing:

```python
import io, boto3, pandas as pd
from botocore import UNSIGNED
from botocore.config import Config

s3 = boto3.client("s3", config=Config(signature_version=UNSIGNED))
body = s3.get_object(Bucket="BUCKET", Key="metadata/files.parquet")["Body"].read()
files = pd.read_parquet(io.BytesIO(body))

# every X-ray projection along z, across the whole catalog
files[(files.image_type == "proj") & (files.axis == "z") & (files.format == "fits")]
```

`metadata/simulations.parquet` describes each run, and `metadata/fields.parquet` is the
data dictionary for every image and FITS extension name. There is a worked tutorial in
[get-to-know-a-dataset.ipynb](https://github.com/jzuhone/cluster_merger_catalog/blob/main/notebooks/get-to-know-a-dataset.ipynb).
