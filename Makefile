PYTHON ?= python3
export PYTHONPATH := src
export PYTHONHASHSEED := 0
.PHONY: run test benchmark serve clean
run: test
	$(PYTHON) -m sentinelmm run --live

test:
	$(PYTHON) -m unittest discover -s tests -v

benchmark:
	$(PYTHON) -m sentinelmm benchmark

serve:
	$(PYTHON) -m sentinelmm serve

clean:
	rm -rf results
