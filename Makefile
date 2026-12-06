PY ?= python3
export PYTHONPATH := src

.PHONY: run test bench gen docker
run:            ## build+run end-to-end on sample data (<10 s)
	$(PY) -m bondengine run --data data --out out
test:           ## unit + edge + invariant suite
	$(PY) -m unittest discover -s tests -v
bench:          ## latency / throughput benchmark
	$(PY) -m bondengine bench --data data --workers 2
gen:            ## regenerate deterministic sample data (seeded)
	$(PY) -m bondengine gen --data data --n 5000 --seed 7
docker:
	docker build -t yubi-bond . && docker run --rm yubi-bond
