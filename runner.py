"""CARLA simulation server — interface layer (thin entry point).

Everything lives in the `sim` package + `mangers`; this file only wires
arguments. `sim.application` = use cases + CARLA adapters (`connect`, `spawn`),
`mangers` = `Context` + `ActorManager`/`HeroVehicleManager`,
`settings.py` = shared values.

    ctx.tick()                             # one sync step: advance + maintain
    run(ctx, **spawn_options)              # spawn + loop tick
    main(**spawn_options)

Synchronous mode; nothing advances until `tick`, and the caller waits
until `tick` returns (event-driven synchronization). No read-data, no hero
control; NPC cars are autopiloted; people walk via `WalkerControl` (manual drive).
"""

from mangers.ContextManger import Context
from settings import SETTINGS
from sim.application import connect, spawn

__all__ = ["Context", "SETTINGS", "connect", "main", "spawn"]


def run(ctx, **spawn_options):
    """Spawn hero + sensors + NPCs, then `while True: ctx.tick()`.

    `**spawn_options` are passed straight to `spawn`, e.g.
    `config_path=...`, `num_vehicles=...`, `num_walkers=...`, `rng=...`.
    """
    spawn(ctx, **spawn_options)
    while True:
        ctx.tick()


def main(**spawn_options):
    """Build a `Context` from `settings.py`, then `run`.

    `**spawn_options` → `spawn`.
    """
    run(connect(), **spawn_options)


if __name__ == "__main__":
    main()
