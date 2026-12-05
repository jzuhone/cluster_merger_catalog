"""Execute the AWS Open Data tutorial notebook against a stand-in bucket.

The notebook is a deliverable for the AWS Open Data Sponsorship Program, and
the program asks for it *before* the sponsored bucket is created. That leaves
no real endpoint to test against, so this test stands one up: an in-process S3
implementation holding the catalog's exact key layout and synthetic files of
the right shape, served through a local endpoint that botocore picks up from
``AWS_ENDPOINT_URL``.

The notebook itself is unmodified apart from the one placeholder constant the
data provider has to fill in anyway, so what runs here is the code that ships.

This needs more than the site build does -- moto, jupyter, astropy and
matplotlib -- and so is skipped when they are absent rather than being made a
requirement of the ordinary test run::

    pip install 'moto[s3,server]' nbconvert nbformat astropy matplotlib pyarrow
    pytest tests/test_notebook.py
"""

import json
import os
import socket
import sys

import pytest

pytest.importorskip("moto")
pytest.importorskip("nbformat")
pytest.importorskip("astropy")
pytest.importorskip("matplotlib")
pytest.importorskip("pyarrow")

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))), "scripts"))

import mock_bucket                                                  # noqa: E402

NOTEBOOK = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                        "notebooks", "get-to-know-a-dataset.ipynb")
PLACEHOLDER = "REPLACE-WITH-SPONSORED-BUCKET-NAME"
BUCKET = "gcmc-test"


def _free_port():
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


@pytest.fixture(scope="module")
def endpoint():
    """A populated stand-in for the catalog's bucket."""
    import boto3
    from moto.server import ThreadedMotoServer

    port = _free_port()
    server = ThreadedMotoServer(port=port, verbose=False)
    server.start()
    url = "http://127.0.0.1:%d" % port
    try:
        client = boto3.client("s3", endpoint_url=url, region_name="us-west-2",
                              aws_access_key_id="test", aws_secret_access_key="test")
        # Smaller images than the default: this is about whether the code runs,
        # not about how the pictures look.
        mock_bucket.populate(client, BUCKET, size=96, quiet=True)
        yield url
    finally:
        server.stop()


def test_the_notebook_has_exactly_one_placeholder_bucket():
    """If this fails the notebook was published with a real or missing bucket."""
    with open(NOTEBOOK, encoding="utf-8") as handle:
        source = handle.read()
    assert source.count(PLACEHOLDER) == 1


def test_the_notebook_ships_without_outputs():
    """The template requires outputs to be cleared before committing."""
    with open(NOTEBOOK, encoding="utf-8") as handle:
        notebook = json.load(handle)
    for position, cell in enumerate(notebook["cells"]):
        assert not cell.get("outputs"), "cell %d has outputs" % position
        assert cell.get("execution_count") is None, "cell %d has run" % position


def test_the_notebook_covers_every_template_question():
    """Every question heading from the AWS template must be answered.

    https://github.com/awslabs/open-data-docs/tree/main/get-to-know-a-dataset
    """
    with open(NOTEBOOK, encoding="utf-8") as handle:
        notebook = json.load(handle)
    headings = [line.strip() for cell in notebook["cells"]
                if cell["cell_type"] == "markdown"
                for line in cell["source"] if line.startswith("### Q:")]
    expected = ["How have you organized your dataset?",
                "What data formats are present in your dataset?",
                "Can you show us an example of downloading and loading data",
                "A picture is worth a thousand words",
                "What is one question that you have answered using these data?",
                "What is one unanswered question"]
    assert len(headings) == len(expected)
    for heading, fragment in zip(headings, expected):
        assert fragment in heading, "expected %r in %r" % (fragment, heading)


def test_the_notebook_runs(endpoint, tmp_path):
    """Execute every cell, and fail on the first one that raises."""
    import nbformat
    from nbconvert.preprocessors import ExecutePreprocessor

    with open(NOTEBOOK, encoding="utf-8") as handle:
        notebook = nbformat.read(handle, as_version=4)
    for cell in notebook.cells:
        cell.source = cell.source.replace(PLACEHOLDER, BUCKET)

    environment = dict(os.environ, AWS_ENDPOINT_URL=endpoint,
                       AWS_DEFAULT_REGION="us-west-2")
    with _environment(environment):
        ExecutePreprocessor(timeout=300, kernel_name="python3").preprocess(
            notebook, {"metadata": {"path": str(tmp_path)}})

    figures = [output for cell in notebook.cells
               for output in cell.get("outputs", [])
               if "image/png" in output.get("data", {})]
    assert len(figures) == 4, "expected four figures, got %d" % len(figures)


class _environment:
    """Temporarily replace os.environ, which the kernel inherits."""

    def __init__(self, values):
        self.values = values
        self.saved = None

    def __enter__(self):
        self.saved = dict(os.environ)
        os.environ.clear()
        os.environ.update(self.values)

    def __exit__(self, *exception):
        os.environ.clear()
        os.environ.update(self.saved)
        return False
