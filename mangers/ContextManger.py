from settings import SETTINGS

# Shared radii live in settings.py ([spawn]); nothing duplicated here.


class Context:
    """Holds the CARLA client, world, hero, sensors, NPCs and spawn radii."""

    def __init__(self, client, world, traffic_manager, hero=None, sensors=None, npc_vehicles=None, npc_walkers=None,
                 min_radius=SETTINGS["spawn"]["min_radius"], max_radius=SETTINGS["spawn"]["max_radius"]):
        self.client = client
        self.world = world
        self.traffic_manager = traffic_manager
        self.hero = hero
        self.sensors = sensors if sensors is not None else []
        self.npc_vehicles = npc_vehicles if npc_vehicles is not None else []
        self.npc_walkers = npc_walkers if npc_walkers is not None else []
        self.min_radius = min_radius
        self.max_radius = max_radius
