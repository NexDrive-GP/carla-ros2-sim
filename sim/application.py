"""Application layer:

Synchronous mode; nothing advances until `Context.tick()`, and the caller waits
until it returns (event-driven synchronization). 

NPC cars are autopiloted; people walk via `WalkerControl` (manual drive).

Hero spawning + sensor attach live in `HeroVehicleManager`.
"""

import random

import carla
import yaml

from mangers.ContextManger import Context
from mangers.HeroVehicleManger import HeroVehicleManager
from settings import SETTINGS


# --- connection -----------------------------------------------------------


def connect(host=SETTINGS["carla"]["host"], port=SETTINGS["carla"]["port"], timeout=SETTINGS["carla"].get("timeout", 10.0)):
    """
    Connect to a running CARLA server; returns a `Context`.
    """
    client = carla.Client(host, port)
    client.set_timeout(timeout)
    return Context(client=client, world=client.get_world(), traffic_manager=client.get_trafficmanager(), min_radius=SETTINGS["spawn"]["min_radius"], max_radius=SETTINGS["spawn"]["max_radius"])


# --- world settings -------------------------------------------------------


def apply_simulation_settings(world, traffic_manager, sim):
    """
    Synchronous mode + `fixed_delta_seconds`
    """
    world_settings = world.get_settings()
    world_settings.synchronous_mode = sim.get("synchronous_mode", True)
    world_settings.fixed_delta_seconds = sim.get("fixed_delta_seconds", 0.05)
    world.apply_settings(world_settings)

    if traffic_manager is not None:
        traffic_manager.set_synchronous_mode(world_settings.synchronous_mode)


# --- sensor rig -----------------------------------------------------------


def load_sensor_rig(config_path):
    """
    Parse the sensor-rig YAML; returns the plain dict (`vehicle`, `simulation`, `sensors`).
    """
    with open(config_path, "r") as f:
        return yaml.safe_load(f)


# --- spawn ----------------------------------------------------------------


def spawn(ctx, config_path=SETTINGS["spawn"]["config_path"], num_vehicles=SETTINGS["spawn"]["num_vehicles"], num_walkers=SETTINGS["spawn"]["num_walkers"],
          rng=random, min_radius=None, max_radius=None):
    """
    Spawn one hero + attached sensors + NPCs; returns ctx.
    Sensors are spawned attached to the hero from a CARLA sensor-rig YAML (carla_sensors_veh-35.yaml).
    """

    world = ctx.world

    cfg = load_sensor_rig(config_path)
    apply_simulation_settings(world, ctx.traffic_manager, cfg.get("simulation", {}))

    hero_vehicles = HeroVehicleManager(world, ctx.traffic_manager)

    hero = hero_vehicles.spawn_hero(cfg["vehicle"]["blueprint"])
    ctx.hero = hero

    # sensors attached to hero
    ctx.sensors = hero_vehicles.spawn_sensors(cfg.get("sensors", []), hero=hero)

    ctx.npc_vehicles = ctx.actors.spawn_npcs(hero, ctx.vehicle_names, num_vehicles, min_radius or ctx.min_radius, max_radius or ctx.max_radius, rng, autopilot=True)
    ctx.npc_walkers = ctx.actors.spawn_walkers(hero, num_walkers, min_radius or ctx.min_radius, max_radius or ctx.max_radius, rng)

    return ctx
