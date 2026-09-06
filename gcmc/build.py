"""Build the catalog website.

Renders Jinja2 templates straight to HTML. There is no documentation framework
in the way, and the build makes no network requests: every download URL is
derived from the simulation definitions in :mod:`gcmc.sets`.

    python -m gcmc.build [--output build] [--clean]
"""

import argparse
import os
import re
import shutil
import sys
from typing import Dict, List

import jinja2
import markdown as markdown_mod

from gcmc import storage
from gcmc.manifest import Manifest
from gcmc.models import ITYPE_TITLES, JS9_DEFAULT_EXTENSION, SimulationSet
from gcmc.sets import SECTIONS, load_sets

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TEMPLATE_DIR = os.path.join(ROOT, "templates")
CONTENT_DIR = os.path.join(ROOT, "content")
STATIC_DIR = os.path.join(ROOT, "static")

#: Path the site is served under, e.g. "/cluster_merger_catalog" for a GitHub
#: project page. Empty for a site at the root of its own domain.
BASE_PATH = os.environ.get("GCMC_BASE_PATH", "").rstrip("/")

#: Prose pages, in navigation order: (source file, output name, nav label).
PAGES = [
    ("introduction.md", "introduction.html", "Introduction"),
    ("description.md", "description.html", "Description of the Data"),
    ("how-to-use.md", "how-to-use.html", "How to Use the Catalog"),
    ("faqs.md", "faqs.html", "FAQs"),
]

_MATH_TOKEN = "\x00MATH%d\x00"
_MATH_RE = re.compile(r"\$\$.+?\$\$|\\\(.+?\\\)|\\\[.+?\\\]", re.DOTALL)


def render_markdown(text: str) -> str:
    """Render Markdown, leaving LaTeX spans untouched for MathJax.

    Python-Markdown treats a backslash before ``(`` as an escape, which would
    eat the ``\\(...\\)`` math delimiters, so spans are pulled out before
    conversion and put back afterwards.
    """
    spans: List[str] = []

    def stash(match):
        spans.append(match.group(0))
        return _MATH_TOKEN % (len(spans) - 1)

    html = markdown_mod.markdown(
        _MATH_RE.sub(stash, text),
        extensions=["extra", "sane_lists", "toc"],
    )
    for i, span in enumerate(spans):
        html = html.replace(_MATH_TOKEN % i, span)
    return html


def read_content(filename: str):
    """Read a Markdown page, returning ``(title, html)``.

    The title is taken from a leading ``title: ...`` line.
    """
    with open(os.path.join(CONTENT_DIR, filename), encoding="utf-8") as f:
        text = f.read()
    title = os.path.splitext(filename)[0].replace("-", " ").title()
    if text.startswith("title:"):
        line, _, text = text.partition("\n")
        title = line.split(":", 1)[1].strip()
    return title, render_markdown(text.strip())


def js_filespec(filespec: str) -> str:
    """Turn a printf filespec into the ``{sim}``/``{epoch}`` form used by the page scripts."""
    return filespec.replace("%s", "{sim}", 1).replace("%s", "{epoch}", 1)


class Builder:
    def __init__(self, output: str, manifest: Manifest):
        self.output = output
        self.manifest = manifest
        self.sets: Dict[str, SimulationSet] = load_sets()
        self.env = jinja2.Environment(
            loader=jinja2.FileSystemLoader(TEMPLATE_DIR),
            autoescape=jinja2.select_autoescape(["html"]),
            trim_blocks=True,
            lstrip_blocks=True,
        )
        self.env.filters["markdown"] = render_markdown
        self.env.globals.update(
            base_path=BASE_PATH,
            data_url=storage.DATA_URL,
            site_url=storage.SITE_URL,
            js9_url=storage.JS9_URL,
            nav=[("index.html", "Home")] + [(o, l) for _, o, l in PAGES]
                + [("simulations.html", "Simulations")],
            sections=SECTIONS,
            sets=self.sets,
            format_size=storage.format_size,
        )

    # -- output helpers ----------------------------------------------------
    def write(self, path: str, text: str):
        full = os.path.join(self.output, path)
        os.makedirs(os.path.dirname(full), exist_ok=True)
        with open(full, "w", encoding="utf-8") as f:
            f.write(text)

    def render(self, path: str, template: str, **context):
        self.write(path, self.env.get_template(template).render(page_url=path, **context))

    # -- pages -------------------------------------------------------------
    def build(self):
        self.build_static()
        self.build_prose()
        self.build_simulations_index()
        for sim_set in self.sets.values():
            self.build_set(sim_set)
        print("Built %d simulation sets into %s/" % (len(self.sets), self.output))

    def build_static(self):
        dest = os.path.join(self.output, "static")
        if os.path.exists(dest):
            shutil.rmtree(dest)
        shutil.copytree(STATIC_DIR, dest)
        # A CNAME lets GitHub Pages serve the site from the custom domain.
        host = storage.SITE_URL.split("://", 1)[-1]
        if host:
            self.write("CNAME", host + "\n")
        self.write(".nojekyll", "")

    def build_prose(self):
        title, html = read_content("index.md")
        self.render("index.html", "index.html", title=title, content=html)
        for source, out, _label in PAGES:
            title, html = read_content(source)
            self.render(out, "page.html", title=title, content=html)

    def build_simulations_index(self):
        self.render("simulations.html", "simulations.html", title="The Simulation Data")

    def build_set(self, sim_set: SimulationSet):
        self.render("%s/index.html" % sim_set.name, "set.html",
                    title=sim_set.title, set=sim_set,
                    total_size=storage.format_size(self.manifest.set_bytes(sim_set.name)))
        for sim in sim_set.sims.values():
            self.build_sim(sim_set, sim)

    def build_sim(self, sim_set: SimulationSet, sim):
        prefix = "%s/%s" % (sim_set.name, sim.slug)
        labels = [sim.epoch_label(f, sim_set.cadence) for f in sim.filenos]

        keys = storage.sim_keys(sim, sim_set.filespec)
        self.write("%s/files.txt" % prefix,
                   "".join(storage.url(k) + "\n" for k in keys))

        self.render("%s/index.html" % prefix, "sim.html",
                    title=sim.name, set=sim_set, sim=sim, labels=labels,
                    n_files=len(keys),
                    size=storage.format_size(
                        self.manifest.sim_bytes(sim_set.name, sim.slug)),
                    js_filespec=js_filespec(sim_set.filespec))

        for index, fileno in enumerate(sim.filenos):
            self.build_epoch(sim_set, sim, index, fileno)

    def build_epoch(self, sim_set: SimulationSet, sim, index: int, fileno: str):
        prefix = "%s/%s" % (sim_set.name, sim.slug)
        keys = storage.epoch_keys(sim, fileno, sim_set.filespec)
        self.write("%s/%s.files.txt" % (prefix, fileno),
                   "".join(storage.url(k) + "\n" for k in keys))

        itypes = []
        for itype in sim.itypes:
            itypes.append({
                "name": itype,
                "title": ITYPE_TITLES[itype],
                "axes": sim.slice_axes if itype == "slice" else sim.proj_axes,
                "images_display": [(sim.sname_map[itype][k], sim.lname_map[itype][k])
                                   for k in sim.sname_map[itype]],
                "fields": sim.unit_map.get(itype, {}),
                "js9": JS9_DEFAULT_EXTENSION.get(itype),
            })

        # Everything the page script needs. URLs are rebuilt in the browser from
        # this, rather than being written out one by one as they used to be.
        page_data = {
            "dataUrl": storage.DATA_URL,
            "prefix": "/".join([sim_set.name, *sim.path_parts]),
            "filespec": js_filespec(sim_set.filespec),
            "setName": sim_set.name,
            "simKey": sim.filespec_key,
            "epoch": fileno,
            "itypes": [{"name": t["name"], "axes": t["axes"],
                        "fields": [f for f, _ in t["images_display"]],
                        "js9": t["js9"], "region": t["name"] == "galaxies"}
                       for t in itypes],
        }

        self.render("%s/%s.html" % (prefix, fileno), "epoch.html",
                    title="%s: %s" % (sim.name, sim.epoch_label(fileno, sim_set.cadence)),
                    set=sim_set, sim=sim, fileno=fileno,
                    label=sim.epoch_label(fileno, sim_set.cadence),
                    itypes=itypes, n_files=len(keys), page_data=page_data,
                    default_axis="z" if "z" in sim.proj_axes else sim.proj_axes[0],
                    size=storage.format_size(
                        self.manifest.epoch_bytes(sim_set.name, sim.slug, fileno)),
                    prev=sim.filenos[index - 1] if index > 0 else None,
                    next=sim.filenos[index + 1] if index < len(sim.filenos) - 1 else None,
                    halo=sim.halo_info[index] if sim.halo_info else None,
                    variants=[v for v in sim_set.physics_variants(fileno) if v is not sim])


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("-o", "--output", default=os.path.join(ROOT, "build"),
                        help="directory to write the site into (default: build)")
    parser.add_argument("--clean", action="store_true",
                        help="remove the output directory first")
    parser.add_argument("--manifest", default=None,
                        help="path to manifest.json with data sizes (optional)")
    args = parser.parse_args(argv)

    if args.clean and os.path.exists(args.output):
        shutil.rmtree(args.output)

    manifest = Manifest.load(args.manifest) if args.manifest else Manifest.load()
    if not manifest:
        print("note: no manifest.json found; download sizes will be omitted",
              file=sys.stderr)

    Builder(args.output, manifest).build()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
