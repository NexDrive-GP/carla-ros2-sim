"""carla-ros2-sim — clean layered CARLA spawning service.

Layers (dependencies point inward; top layer depends on the ones below):

* **interface**       — `runner.py` (thin entry point; re-exports the API)
* **application**     — `sim.application` (use cases + CARLA adapters)
* **mangers**         — `mangers` package (`Context`, `ActorManager`, `HeroVehicleManager`)
* **settings**        — `settings.py` (shared values;
                        nothing duplicated across files)
"""

from mangers.ContextManger import Context
from sim.application import connect, spawn

__all__ = [
    "Context",
    "connect",
    "spawn",
]
