---
status: accepted
date: 2026-12-31
---
# Guardián antes de matar procesos

**Qué pasó (2026-12-30):** el agente cerró procesos con `pkill -f` por patrón sin listar antes qué coincidía; se
reiniciaron todos los VS Code y navegadores de Earvin Saúl Pérez Ramos (author). Sesión en modo bypass.

**Hueco:** `guard-commands.py` no tiene ninguna regla sobre `pkill`, `killall` ni `kill` (verificado 2026-12-31).

**Propuesta (pedida por Earvin Saúl Pérez Ramos):** bloquear también en perfil autónomo `pkill`, `killall`,
`kill` alimentado por `pgrep`/`lsof`/`ps`, `xargs kill`, `kill -1` y `kill 0`. Permitir `kill <PID literal>` y
`%job`. El mensaje de bloqueo indica el camino: listar (`pgrep -fl`), revisar, matar por PID.

**Límite:** no ve un script que mate por dentro, ni comprueba que el PID literal sea el correcto.

**Veredicto (2026-12-31, Earvin Saúl Pérez Ramos):** va a nivel de harness, no en la configuración personal del equipo. Después del PR #31 y antes del producto.

**Where it lives:** earhackerdem/harness#32 (C-39, 0.9.0). Pasa a `applied` en el PR de `make harness-update`.
