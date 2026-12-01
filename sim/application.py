"""Application layer: use cases + CARLA adapters (one file).

Synchronous mode; nothing advances until `Context.tick()`, and the caller waits
until it returns (event-driven synchronization). No read-data, no hero control;
NPC cars are autopiloted; people walk via `WalkerControl` (manual drive).

Hero spawning + sensor attach live in `HeroVehicleManager`.
Shared defaults (`num_vehicles`, `num_walkers`, `config_path`, radii,
blueprint filters) come from `settings.py`; nothing duplicated.
"""

import random

import carla
import yaml

from mangers.ContextManger import Context
from mangers.HeroVehicleManger import HeroVehicleManager
from settings import SETTINGS


# --- connection -----------------------------------------------------------


def connect(host=SETTINGS["carla"]["host"], port=SETTINGS["carla"]["port"], timeout=SETTINGS["carla"].get("timeout", 10.0)):
    """Connect to a running CARLA server; returns a `Context`.

    `client.get_world()`, not `client.world`. Defaults from `carla` in `settings.py`.
    """
    client = carla.Client(host, port)
    client.set_timeout(timeout)
    return Context(client=client, world=client.get_world(), traffic_manager=client.get_trafficmanager())


# --- world settings -------------------------------------------------------


def apply_simulation_settings(world, traffic_manager, sim):
    """Synchronous mode + `fixed_delta_seconds`; Traffic Manager matches the world. `sim` is a dict."""
    world_settings = world.get_settings()
    world_settings.synchronous_mode = sim.get("synchronous_mode", True)
    world_settings.fixed_delta_seconds = sim.get("fixed_delta_seconds", 0.05)
    world.apply_settings(world_settings)

    if traffic_manager is not None:
        traffic_manager.set_synchronous_mode(world_settings.synchronous_mode)


# --- sensor rig -----------------------------------------------------------


def load_sensor_rig(config_path):
    """Parse the sensor-rig YAML; returns the plain dict (`vehicle`, `simulation`, `sensors`)."""
    with open(config_path, "r") as f:
        return yaml.safe_load(f)


# --- spawn ----------------------------------------------------------------


def spawn(ctx, config_path=None, num_vehicles=None, num_walkers=None,
          rng=random, min_radius=None, max_radius=None):
    """Spawn one hero + attached sensors + NPCs; returns ctx.

    Shared defaults come from `SETTINGS["spawn"]`; explicit args win:
    `config_path` (sensor-rig YAML), `num_vehicles`, `num_walkers`,
    `min_radius`, `max_radius`. `rng` injectable.

    Sensors are spawned attached to the hero from a CARLA sensor-rig YAML
    (see carla_sensors_veh-35.yaml); sensor data is NOT read here.

    * hero: `vehicle` blueprint from the YAML, at a CARLA map spawn point
      (the hero itself is not subject to the annulus); NOT autopiloted.
    * sensors: every entry in `sensors`, attached to the hero, attributes
      applied; NOT read.
    * NPCs: `num_vehicles` cars + `num_walkers` people (user-settable),
      each inside min_radius < d <= max_radius around the hero.
      NPC cars are put on Traffic Manager autopilot.
    """
    if config_path is None:
        config_path = SETTINGS["spawn"]["config_path"]
    if num_vehicles is None:
        num_vehicles = SETTINGS["spawn"]["num_vehicles"]
    if num_walkers is None:
        num_walkers = SETTINGS["spawn"]["num_walkers"]

    world = ctx.world

    cfg = load_sensor_rig(config_path)
    apply_simulation_settings(world, ctx.traffic_manager, cfg.get("simulation", {}))

    hero_vehicles = HeroVehicleManager(world, ctx.traffic_manager)

    # hero (spawn_vehicle tries every CARLA map spawn point); not autopiloted
    hero = hero_vehicles.spawn_hero(cfg["vehicle"]["blueprint"])
    ctx.hero = hero

    # sensors attached to hero (not range-checked; not read)
    ctx.sensors = hero_vehicles.spawn_sensors(cfg.get("sensors", []), hero=hero)

    # NPCs inside the annulus around the hero
    if min_radius is not None:
        ctx.min_radius = min_radius
    if max_radius is not None:
        ctx.max_radius = max_radius
    ctx.npc_vehicles = ctx.actors.spawn_npcs(hero, ctx.vehicle_names, num_vehicles, ctx.min_radius, ctx.max_radius, rng, autopilot=True)
    ctx.npc_walkers = ctx.actors.spawn_walkers(hero, num_walkers, ctx.min_radius, ctx.max_radius, rng)

    return ctx
