# Laboratorio OPNsense + sensor ML — targets canónicos
# Regla: ningún procedimiento oficial fuera de este Makefile.

PY ?= python3
VENV ?= .venv
BIN := $(if $(wildcard $(VENV)/bin),$(VENV)/bin/,)

.PHONY: help status venv test run-exp verify rules-snapshot up down snapshot clean

help: ## Lista de targets
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | awk 'BEGIN{FS=":.*?## "}{printf "  %-24s %s\n", $$1, $$2}'

venv: ## Crea el venv con las dependencias de las herramientas
	$(PY) -m venv $(VENV)
	$(VENV)/bin/pip install --quiet --upgrade pip
	$(VENV)/bin/pip install --quiet -r requirements.txt
	@echo "venv listo en $(VENV)"

status: ## Salud del entorno (RAM/disco/docker/KVM) y del lab si está levantado
	$(BIN)python tools/status.py

test: ## Ejecuta una prueba por ID: make test ID=SMOKE-01  (10 repeticiones → CSV)
	@test -n "$(ID)" || { echo "uso: make test ID=<ID>"; exit 1; }
	$(BIN)python tools/run_exp.py $(ID)

run-exp: ## Ejecuta un experimento completo: make run-exp ID=E1 N=10
	@test -n "$(ID)" || { echo "uso: make run-exp ID=<ID>"; exit 1; }
	$(BIN)python tools/run_exp.py $(ID) --n $(or $(N),10)

verify: ## Re-ejecuta una prueba desde snapshot limpio y compara (verificación cruzada)
	@test -n "$(ID)" || { echo "uso: make verify ID=<ID>"; exit 1; }
	$(BIN)python tools/verify.py $(ID)

rules-snapshot: ## Fija la instantánea de reglas de Suricata (versión + fecha → suricata/)
	$(BIN)python tools/rules_snapshot.py

images: ## Construye las imágenes personalizadas del lab (kali, sensor, db — ADR-0003)
	docker build -t lab-kali:2026.11 images/kali
	docker build -t lab-sensor:0.1.0 images/sensor
	docker build -t lab-db:16 images/db

up: ## Levanta el laboratorio completo (topología + OPNsense + playbooks)
	$(BIN)python tools/lab_up.py

down: ## Baja el laboratorio
	$(BIN)python tools/lab_down.py

snapshot: ## Snapshot del estado: make snapshot NAME=pre-E1
	@test -n "$(NAME)" || { echo "uso: make snapshot NAME=<nombre>"; exit 1; }
	$(BIN)python tools/snapshot.py save $(NAME)

clean: ## Elimina venv y artefactos temporales (no toca experiments/)
	rm -rf $(VENV) tools/__pycache__ lib/__pycache__
