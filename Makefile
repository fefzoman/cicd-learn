.PHONY: site verify integration docker browser

site:
	python3 tools/site.py

verify:
	python3 tools/site.py --check
	node --check assets/course.js
	python3 -m unittest discover -s tests

integration:
	python3 labs/integration.py helm
	python3 labs/integration.py terraform

docker:
	python3 labs/integration.py docker

browser:
	node tests/browser.mjs
