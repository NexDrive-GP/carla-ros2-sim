"""Infrastructure layer: CARLA + filesystem adapters.

Managers live in `mangers`; shared values in `settings.py` via `settings`.
`Context` comes from `mangers.ContextManger` (there is no `sim.domain`).
"""

import carla

from mangers.ContextManger import Context
from settings import CARLA


# --- connection + settings ------------------------------------------------


def connect(host=CARLA["host"], port=CARLA["port"], timeout=CARLA.get("timeout", 10.0)):
    """Connect to a running CARLA server; returns a `Context`.

    `client.get_world()`, not `client.world`. Defaults from `CARLA` in `settings.py`.
    """
    client = carla.Client(host, port)
    client.set_timeout(timeout)
    return Context(client=client, world=client.get_world(), traffic_manager=client.get_trafficmanager())


def connect_from_settings():
    """Connect using the `carla` settings defined in `settings.py`."""
    return connect(CARLA["host"], CARLA["port"], CARLA.get("timeout", 10.0))


# --- sensor rig -----------------------------------------------------------




def apply_simulation_settings(world, traffic_manager, sim):
    """Synchronous mode + `fixed_delta_seconds`; Traffic Manager matches the world. `sim` is a dict."""
    world_settings = world.get_settings()
    world_settings.synchronous_mode = sim.get("synchronous_mode", True)
    world_settings.fixed_delta_seconds = sim.get("fixed_delta_seconds", 0.05)
    world.apply_settings(world_settings)

    if traffic_manager is not None:
        traffic_manager.set_synchronous_mode(world_settings.synchronous_mode)
