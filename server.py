"""CARLA simulation server — interface layer (thin entry point).

Everything lives in the `sim` package's clean layers + `mangers`; this file
only wires arguments. `sim.application` = use cases (`spawn`, `tick`, `run`),
`mangers` = `Context` + `ActorManager`/`VehicleManager`/`HeroVehicleManager`
+ pure geometry, `sim.infrastructure` = CARLA + file I/O. Shared values live
in `settings.py`. (There is no `sim.domain`.)

    tick(ctx)                              # one sync step: advance + maintain
    run(ctx, **spawn_options)              # spawn + loop tick
    main(**spawn_options)

Synchronous mode; nothing advances until `tick`, and the caller waits
until `tick` returns (event-driven synchronization). No FastAPI, no
read-data, no hero control; NPC cars are autopiloted; people move via
CARLA walker AI.
"""

from mangers.ContextManger import Context
from settings import SETTINGS
from sim.application import run, spawn, tick
from sim.infrastructure import connect_from_settings

__all__ = ["Context", "SETTINGS", "connect_from_settings", "main", "run", "spawn", "tick"]


def main(**spawn_options):
    """Build a `Context` from `settings.py`, then `run`.

    `**spawn_options` → `spawn`.
    """
    run(connect_from_settings(), **spawn_options)


if __name__ == "__main__":
    main()
