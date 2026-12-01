from settings import SETTINGS
from mangers.ActorManger import ActorManager


class Context:
    """Holds the CARLA client, world, hero, sensors, NPCs and spawn radii.

    Owns the simulation step: `tick()` advances the world synchronously, then
    keeps NPCs in range and drives the pedestrians. Blueprint name lists are
    resolved once here instead of on every tick.
    """

    def __init__(self, client, world, traffic_manager, hero=None, sensors=None, npc_vehicles=None, npc_walkers=None,
                 min_radius=SETTINGS["spawn"]["min_radius"], max_radius=SETTINGS["spawn"]["max_radius"]):
        self.client = client
        self.world = world
        self.traffic_manager = traffic_manager
        self.hero = hero
        self.sensors = sensors if sensors is not None else []
        self.npc_vehicles = npc_vehicles if npc_vehicles is not None else []
        self.npc_walkers = npc_walkers if npc_walkers is not None else []
        self.walker_targets = {}
        self.min_radius = min_radius
        self.max_radius = max_radius

        self.actors = ActorManager(world, traffic_manager)
        self.vehicle_names = ActorManager.blueprint_names(world, SETTINGS["blueprints"]["vehicle"], wheels=4)
        self.walker_names = ActorManager.blueprint_names(world, SETTINGS["blueprints"]["walker"])

    def advance(self):
        """Advance one synchronous step; returns the CARLA frame number.

        `world.tick()` is called only here. Blocks until CARLA applies
        physics + autopilot + hero control for the step.
        """
        return self.world.tick()

    def maintain(self):
        """Range maintenance + pedestrian motion (called after `advance`)."""
        self.actors.maintain_range(self.hero, self.npc_vehicles, self.vehicle_names, self.min_radius, self.max_radius, autopilot=True)
        self.actors.maintain_range(self.hero, self.npc_walkers, self.walker_names, self.min_radius, self.max_radius)
        self.actors.drive_walkers(self.hero, self.npc_walkers, self.walker_targets, max_radius=self.max_radius)

    def tick(self):
        """One synchronization step; returns the CARLA frame number.

        `advance`: `world.tick()`, block until the step is done.
        `maintain`: range-keep actors we spawned and move the pedestrians.
        """
        frame = self.advance()  # `world.tick()` is called only inside `advance`
        self.maintain()
        return frame
