"""Tests for the catalog build.

These run without network access and without any data present, which is the
point: the build derives everything from the simulation definitions.
"""

import json
import os
import re
from html.parser import HTMLParser

import pytest

from gcmc import storage
from gcmc.build import Builder, js_filespec, render_markdown
from gcmc.manifest import Manifest
from gcmc.sets import SET_MODULES, load_sets

SETS = load_sets()

# Elements that are allowed to be unclosed.
VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link",
        "meta", "param", "source", "track", "wbr"}


@pytest.fixture(scope="session")
def site(tmp_path_factory):
    output = tmp_path_factory.mktemp("site")
    Builder(str(output), Manifest()).build()
    return output


# --- definitions ------------------------------------------------------------

def test_every_set_module_is_loaded():
    assert sorted(SETS) == sorted(SET_MODULES)


@pytest.mark.parametrize("name", sorted(SETS))
def test_set_is_well_formed(name):
    sim_set = SETS[name]
    assert sim_set.sims, "%s has no simulations" % name
    assert sim_set.title and sim_set.code and sim_set.box_size
    for sim in sim_set.sims.values():
        assert sim.filenos, "%s/%s has no epochs" % (name, sim.slug)
        assert len(set(sim.filenos)) == len(sim.filenos), "duplicate epochs"
        assert sim.set_name == name
        # Slices are only ever computed along axes that were also projected,
        # which the epoch page's axis selector relies on.
        assert set(sim.slice_axes) <= set(sim.proj_axes)


@pytest.mark.parametrize("name", sorted(SETS))
def test_simulation_slugs_are_unique(name):
    slugs = [sim.slug for sim in SETS[name].sims.values()]
    assert len(set(slugs)) == len(slugs)


def test_physics_keys_refer_to_real_simulations():
    for name, sim_set in SETS.items():
        for key in sim_set.physics:
            assert key in sim_set.sims, "%s: unknown physics key %r" % (name, key)


# --- storage paths ----------------------------------------------------------

def test_filenames_match_the_historical_scheme():
    """The layout must match the old Girder one, or existing links break."""
    sim = SETS["fiducial"].sims["1to3_b1"]
    filespec = SETS["fiducial"].filespec
    assert storage.basename(sim, "0190", "proj", "z", filespec) == \
        "fiducial_1to3_b1_hdf5_plt_cnt_0190_proj_z"
    # Galaxy files are named after the set, not the filespec.
    assert storage.basename(sim, "0190", "galaxies", "x", filespec) == \
        "fiducial_1to3_b1_0190_galaxies_x"


def test_tuple_keyed_simulations_keep_their_nested_path():
    sim_set = SETS["omega500"]
    sim = sim_set.sims[("non_radiative", "1.0005")]
    assert sim.path_parts == ["non_radiative", "1.0005"]
    assert sim.slug == "non_radiative_1.0005"
    assert sim.filespec_key == "1.0005"
    assert storage.key(sim, "00001", "f.fits") == \
        "data/omega500/non_radiative/1.0005/00001/f.fits"


def test_every_key_sits_under_the_data_prefix():
    """Top-level prefixes are reserved for data/, metadata/ and a README."""
    sim_set = SETS["fiducial"]
    sim = sim_set.sims["1to3_b1"]
    for key in storage.epoch_keys(sim, "0190", sim_set.filespec):
        assert key.startswith("data/")
    assert storage.index_key("files") == "metadata/files.parquet"


def test_epoch_keys_cover_every_axis_and_field():
    sim_set = SETS["fiducial"]
    sim = sim_set.sims["1to3_b1"]
    keys = storage.epoch_keys(sim, "0190", sim_set.filespec)
    assert len(keys) == len(set(keys)), "duplicate keys"
    # One FITS file per image type per axis, plus a region file for galaxies.
    fits = [k for k in keys if k.endswith(".fits")]
    expected = sum(len(sim.slice_axes if t == "slice" else sim.proj_axes)
                   for t in sim.itypes)
    assert len(fits) == expected
    assert any(k.endswith(".reg") for k in keys)


def test_js_filespec_placeholders():
    assert js_filespec("fiducial_%s_hdf5_plt_cnt_%s") == "fiducial_{sim}_hdf5_plt_cnt_{epoch}"
    assert js_filespec("a%s_cl%s") == "a{sim}_cl{epoch}"


# --- markdown ---------------------------------------------------------------

def test_math_delimiters_survive_markdown():
    """Python-Markdown would otherwise eat the backslash before the paren."""
    html = render_markdown(r"a constant metallicity of \(Z = 0.3~Z_\odot\) is assumed")
    assert r"\(Z = 0.3~Z_\odot\)" in html


def test_markdown_still_renders_normally():
    assert "<strong>bold</strong>" in render_markdown("**bold**")
    assert '<a href="https://example.com">x</a>' in render_markdown("[x](https://example.com)")


# --- manifest ---------------------------------------------------------------

def test_absent_manifest_is_falsy_and_returns_none():
    manifest = Manifest.load("/nonexistent/manifest.json")
    assert not manifest
    assert manifest.sim_bytes("fiducial", "1to3_b1") is None
    assert manifest.epoch_bytes("fiducial", "1to3_b1", "0190") is None


def test_manifest_reports_sizes():
    manifest = Manifest({"sets": {"fiducial": {"sims": {
        "1to3_b1": {"bytes": 3, "epochs": {"0190": 2}}}}}})
    assert manifest.sim_bytes("fiducial", "1to3_b1") == 3
    assert manifest.epoch_bytes("fiducial", "1to3_b1", "0190") == 2
    assert manifest.set_bytes("fiducial") == 3
    assert storage.format_size(1536) == "1.50 KB"


# --- the published index ----------------------------------------------------

def test_the_index_lists_exactly_the_keys_storage_derives():
    """The index and the website must agree on what exists, to the key."""
    pytest.importorskip("pyarrow")
    from gcmc import index

    expected = set()
    for sim_set in SETS.values():
        for sim in sim_set.sims.values():
            for fileno in sim.filenos:
                expected |= set(storage.epoch_keys(sim, fileno, sim_set.filespec))

    rows = list(index.file_rows(SETS))
    keys = [row["key"] for row in rows]
    assert len(keys) == len(set(keys)), "the index has duplicate keys"
    assert set(keys) == expected


def test_index_rows_describe_their_own_key():
    pytest.importorskip("pyarrow")
    from gcmc import index

    rows = {row["key"]: row for row in index.file_rows(SETS)}
    key = ("data/fiducial/1to3_b1/0190/"
           "fiducial_1to3_b1_hdf5_plt_cnt_0190_proj_z_kT.png")
    row = rows[key]
    assert (row["set"], row["simulation"], row["epoch"]) == \
        ("fiducial", "1to3_b1", "0190")
    assert (row["image_type"], row["axis"], row["field"], row["format"]) == \
        ("proj", "z", "kT", "png")
    # 0190 at a 0.02 Gyr cadence.
    assert row["time_gyr"] == pytest.approx(3.80)
    assert row["halo_id"] is None


def test_halo_catalogs_carry_an_id_instead_of_a_time():
    pytest.importorskip("pyarrow")
    from gcmc import index

    rows = [row for row in index.file_rows(SETS) if row["set"] == "omega500"]
    assert rows
    for row in rows:
        assert row["time_gyr"] is None
        assert row["halo_id"] == int(row["epoch"])


def test_index_tables_build_with_their_declared_schemas():
    pytest.importorskip("pyarrow")
    from gcmc import index

    for name in index.TABLES:
        table = index.build_table(name, SETS)
        assert table.num_rows > 0, "%s is empty" % name
    assert index.build_table("simulations", SETS).num_rows == \
        sum(len(s.sims) for s in SETS.values())


# --- build output -----------------------------------------------------------

def test_every_page_exists(site):
    for name, sim_set in SETS.items():
        assert (site / name / "index.html").exists()
        for sim in sim_set.sims.values():
            assert (site / name / sim.slug / "index.html").exists()
            assert (site / name / sim.slug / "files.txt").exists()
            for fileno in sim.filenos:
                assert (site / name / sim.slug / ("%s.html" % fileno)).exists()


def test_prose_pages_exist(site):
    for page in ("index.html", "introduction.html", "description.html",
                 "how-to-use.html", "faqs.html", "simulations.html"):
        assert (site / page).exists()


def test_no_internal_link_is_broken(site):
    """Every relative href/src in the built site must resolve to a real file."""
    broken = []
    for dirpath, _dirnames, filenames in os.walk(site):
        for filename in filenames:
            if not filename.endswith(".html"):
                continue
            page = os.path.join(dirpath, filename)
            html = open(page, encoding="utf-8").read()
            for url in re.findall(r'(?:href|src)="([^"]+)"', html):
                if url.startswith(("http://", "https://", "#", "mailto:", "data:")):
                    continue
                target = url.split("#")[0].split("?")[0]
                if not target:
                    continue
                # base_path is empty in tests, so internal links are site-absolute.
                resolved = os.path.join(site, target.lstrip("/"))
                if not os.path.exists(resolved):
                    broken.append("%s -> %s" % (os.path.relpath(page, site), url))
    assert not broken, "broken internal links:\n" + "\n".join(sorted(set(broken))[:20])


def test_pages_are_well_formed(site):
    """Catch unbalanced tags, which templates make easy to introduce."""
    class Checker(HTMLParser):
        def __init__(self):
            super().__init__()
            self.stack = []
            self.errors = []

        def handle_starttag(self, tag, attrs):
            if tag not in VOID:
                self.stack.append(tag)

        def handle_endtag(self, tag):
            if tag in VOID:
                return
            if not self.stack:
                self.errors.append("unexpected </%s>" % tag)
            elif self.stack[-1] != tag:
                self.errors.append("</%s> closes <%s>" % (tag, self.stack[-1]))
                self.stack.pop()
            else:
                self.stack.pop()

    for page in ("index.html", "faqs.html", "description.html",
                 "fiducial/index.html", "fiducial/1to3_b1/index.html",
                 "fiducial/1to3_b1/0190.html",
                 "omega500/non_radiative_1.0005/00001.html"):
        checker = Checker()
        checker.feed(open(os.path.join(site, page), encoding="utf-8").read())
        assert not checker.errors, "%s: %s" % (page, checker.errors)
        assert not checker.stack, "%s: unclosed %s" % (page, checker.stack)


def test_page_config_is_valid_json(site):
    html = open(os.path.join(site, "fiducial", "1to3_b1", "0190.html"),
                encoding="utf-8").read()
    blob = re.search(r'<script id="epoch-data"[^>]*>(.*?)</script>', html, re.S).group(1)
    config = json.loads(blob)
    assert config["epoch"] == "0190"
    assert config["prefix"] == "fiducial/1to3_b1"
    assert {t["name"] for t in config["itypes"]} == set(
        SETS["fiducial"].sims["1to3_b1"].itypes)


def test_files_txt_lists_absolute_urls(site):
    lines = open(os.path.join(site, "fiducial", "1to3_b1", "0190.files.txt")).read().split()
    assert lines
    assert all(line.startswith(storage.DATA_URL + "/") for line in lines)
    assert len(set(lines)) == len(lines)


def test_no_page_references_the_old_hosts(site):
    """The Girder and jQuery CDN references should all be gone."""
    offenders = []
    for dirpath, _dirnames, filenames in os.walk(site):
        for filename in filenames:
            if not filename.endswith((".html", ".js", ".css")):
                continue
            path = os.path.join(dirpath, filename)
            text = open(path, encoding="utf-8", errors="ignore").read()
            for needle in ("girder.hub.yt", "code.jquery.com", "http://"):
                if needle in text:
                    offenders.append("%s: %s" % (os.path.relpath(path, site), needle))
    assert not offenders, sorted(set(offenders))[:20]
