PYTHON ?= python3
OUTPUT ?= build
PORT   ?= 8000
# Local data directory or rclone remote, for the data targets.
SOURCE ?= gcmc:
# Staging directory for things built locally and then uploaded, such as the index.
UPLOAD ?= upload

.PHONY: help
help:
	@echo "Website"
	@echo "  make html          build the site into $(OUTPUT)/"
	@echo "  make serve         build, then serve it at http://localhost:$(PORT)"
	@echo "  make clean         remove $(OUTPUT)/"
	@echo ""
	@echo "Data (SOURCE=$(SOURCE))"
	@echo "  make manifest      regenerate manifest.json with data sizes"
	@echo "  make check-data    verify the data store against the definitions"
	@echo "  make index         build the Parquet index into $(UPLOAD)/metadata/"
	@echo "  make upload FROM=  upload a local data directory to SOURCE"
	@echo ""
	@echo "Development"
	@echo "  make install       install build dependencies"
	@echo "  make test          run the test suite"
	@echo "  make mock          serve a stand-in bucket for the tutorial notebook"

.PHONY: install
install:
	$(PYTHON) -m pip install -e ".[dev]"

.PHONY: html
html:
	$(PYTHON) -m gcmc.build --output $(OUTPUT)

.PHONY: serve
serve: html
	@echo "Serving $(OUTPUT)/ at http://localhost:$(PORT)"
	@$(PYTHON) -m http.server $(PORT) --directory $(OUTPUT)

.PHONY: clean
clean:
	rm -rf $(OUTPUT)

.PHONY: manifest
manifest:
	$(PYTHON) scripts/data.py manifest --source $(SOURCE) -o manifest.json

.PHONY: check-data
check-data:
	$(PYTHON) scripts/data.py check --source $(SOURCE)

.PHONY: index
index:
	$(PYTHON) scripts/data.py index -o $(UPLOAD)

.PHONY: mock
mock:
	$(PYTHON) scripts/mock_bucket.py serve

.PHONY: upload
upload:
	@test -n "$(FROM)" || { echo "usage: make upload FROM=/path/to/data"; exit 2; }
	rclone sync -P --checksum --transfers 8 "$(FROM)" "$(SOURCE)"

.PHONY: test
test:
	$(PYTHON) -m pytest -q
