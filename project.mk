# Comandos propios de GlobalHealth — extensión local del Makefile del harness (lo carga vía -include project.mk).
# El Makefile del harness es dependencia vendida y no se edita; lo del producto vive aquí.

.PHONY: setup up migrate front down stop logs

setup: ## Prepara el entorno local: .env desde .env.example (si falta) + dependencias de backend y frontend
	@test -f .env || { cp .env.example .env; echo "⚠ .env creado desde .env.example: revisa SECRET_KEY, FIRST_SUPERUSER* y, si usarás Google, las GOOGLE_*"; }
	cd backend && uv sync
	bun install
	cd frontend && bunx playwright install chromium

up: ## Levanta la aplicación en Docker (API :8000, Mailpit :8025, BD y BD de prueba), espera a que esté sana y migra la BD
	docker compose up -d --wait db db-test backend mailpit
	@$(MAKE) --no-print-directory migrate

# El compose de este repo no trae el servicio prestart del template: sin este paso, una migración nueva deja
# la BD de desarrollo atrás y la API responde 500 ("relation ... does not exist") hasta migrar a mano.
migrate: ## Aplica las migraciones pendientes y los datos iniciales a la BD de desarrollo (idempotente; correr tras crear una migración)
	docker compose exec -T backend bash scripts/prestart.sh

front: ## Dev server del frontend con recarga (http://localhost:5173); la API la da make up
	cd frontend && bunx vite

down: ## Detiene y ELIMINA los contenedores (la BD de desarrollo conserva su volumen)
	docker compose down

stop: ## Detiene los contenedores sin eliminarlos
	docker compose stop

logs: ## Sigue los logs del backend (Ctrl-C para salir)
	docker compose logs -f backend

# --- Mock primero (openspec/changes/mock-primero): capa de revisión del mock y su aprobación ---
.PHONY: mock-feedback mock-aprobar
mock-feedback: ## Capa de revisión en un mock (feedback por sección, orden de captura, origen de datos): make mock-feedback FILE=product/prototipos/x.html [VERSION=n] [CAMBIOS="…"]
	@test -n "$(FILE)" || { echo "usage: make mock-feedback FILE=product/prototipos/<slug>.html [VERSION=n] [CAMBIOS=\"…\"]"; exit 2; }
	@python3 scripts/mock-feedback.py "$(FILE)" $(if $(VERSION),--version "$(VERSION)") $(if $(CAMBIOS),--cambios "$$CAMBIOS")

# APROBADO_POR cuenta solo en la línea de comandos: un valor exportado en el entorno no es la aprobación de nadie.
mock-aprobar: ## Registra la aprobación de un mock (la persona la pega en el chat): make mock-aprobar FILE=… APROBADO_POR="<nombre>"
	@test -n "$(FILE)" || { echo "usage: make mock-aprobar FILE=product/prototipos/<slug>.html APROBADO_POR=\"<name>\""; exit 2; }
	@python3 scripts/mock-feedback.py --aprobar "$(FILE)" --por "$(if $(filter command line,$(origin APROBADO_POR)),$$APROBADO_POR)"

# --- Mock en la app (openspec/changes/archive/2026-12-17-mock-en-la-app): la pantalla real con la red simulada ---
.PHONY: front-mock mock-aprobar-app build-check
front-mock: ## App con la API simulada y feedback por sección (http://localhost:5174, también por la IP de la red); no necesita Docker
	cd frontend && VITE_MOCK=1 bunx vite

mock-aprobar-app: ## Registra la aprobación de una pantalla de la app (commit + screenshots): make mock-aprobar-app SLUG=resumen-medico APROBADO_POR="<nombre>"
	@python3 scripts/mock-feedback.py --aprobar-app frontend/mock/revision$(if $(filter-out resumen-medico,$(SLUG)),-$(SLUG)).json --por "$(if $(filter command line,$(origin APROBADO_POR)),$$APROBADO_POR)"

build-check: ## Build de producción en una carpeta temporal; falla si contiene MSW, fixtures del mock o la capa de revisión
	@python3 scripts/build-check.py
