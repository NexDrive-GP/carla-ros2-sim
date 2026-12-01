"""carla-ros2-sim — clean layered CARLA spawning service.

Layers (dependencies point inward; top layer depends on the ones below):

* **interface**       — `server.py` (thin entry point; re-exports the API)
* **application**     — `sim.application` (use cases: `spawn`, `tick`, `run`)
* **infrastructure**  — `sim.infrastructure` (CARLA + filesystem adapters)
* **mangers**         — `mangers` package (`Context`, `ActorManager`,
                        `VehicleManager`, `HeroVehicleManager`, geometry)
* **settings**        — `settings.py` (shared values;
                        nothing duplicated across files)

There is no `sim.domain`; `Context` and pure geometry live in `mangers`.
"""

from mangers.ContextManger import Context
from sim.application import advance, maintain, run, spawn, tick
from sim.infrastructure import connect, connect_from_settings

__all__ = [
    "Context",
    "advance",
    "connect",
    "connect_from_settings",
    "maintain",
    "run",
    "spawn",
    "tick",
]
