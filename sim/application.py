"""Application layer: use cases orchestrating `mangers` + infrastructure.

Synchronous mode; nothing advances until `tick`, and the caller waits until
`tick` returns (event-driven synchronization). No read-data, no hero control;
NPC cars are autopiloted; people move via CARLA walker AI.

Hero spawning + sensor attach live in `mangers.HeroVehicleManager`.
Shared defaults (`num_vehicles`, `num_walkers`, `config_path`, radii,
blueprint filters) come from `settings.py`; nothing duplicated.
"""

import random

from mangers.ActorManger import ActorManager, blueprint_names, car_blueprint_names
from mangers.ContextManger import Context
from mangers.HeroVehicleManger import HeroVehicleManager
from settings import SETTINGS
from sim.infrastructure import apply_simulation_settings
import yaml

# --- spawn ----------------------------------------------------------------

# Shared defaults live in settings.py [spawn]; no module-level duplicates.

def load_sensor_rig(config_path):
    """Parse the sensor-rig YAML; returns the plain dict (`vehicle`, `simulation`, `sensors`)."""
    with open(config_path, "r") as f:
        return yaml.safe_load(f)

def spawn(ctx, config_path=None, num_vehicles=None, num_walkers=None,
          rng=random, min_radius=None, max_radius=None):
    """Spawn one hero + attached sensors + NPCs; returns ctx.

    Shared defaults read from `settings.py` `[spawn]`; explicit args win:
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
    actors = ActorManager(world, ctx.traffic_manager)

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
    ctx.npc_vehicles = actors.spawn_npcs(hero, car_blueprint_names(world), num_vehicles, ctx.min_radius, ctx.max_radius, rng, autopilot=True)
    ctx.npc_walkers = actors.spawn_walkers(hero, num_walkers, ctx.min_radius, ctx.max_radius, rng)

    return ctx


# --- simulation -----------------------------------------------------------


def advance(ctx):
    """Advance one synchronous step; returns the CARLA frame number.

    `world.tick()` is called only here. Blocks until CARLA applies
    physics + autopilot + hero control for the step.
    """
    return ctx.world.tick()


def maintain(ctx):
    """Range maintenance on actors we spawned (called after `advance`)."""
    world = ctx.world
    hero = ctx.hero
    actors = ActorManager(world, ctx.traffic_manager)
    actors.maintain_range(hero, ctx.npc_vehicles, car_blueprint_names(world), ctx.min_radius, ctx.max_radius, autopilot=True)
    actors.maintain_range(hero, ctx.npc_walkers, blueprint_names(world, SETTINGS["blueprints"]["walker"]), ctx.min_radius, ctx.max_radius, walker_ai=True)


def tick(ctx):
    """One synchronization step; returns the CARLA frame number.

    `advance`: `world.tick()`, block until the step is done.
    `maintain`: range-keep actors we spawned (nothing else reads/controls).
    """
    frame = advance(ctx)  # `world.tick()` is called only inside `advance`
    maintain(ctx)
    return frame


def run(ctx, **spawn_options):
    """Spawn hero + sensors + NPCs, then `while True: tick(ctx)`.

    `**spawn_options` are passed straight to `spawn`, e.g.
    `config_path=...`, `num_vehicles=...`, `num_walkers=...`, `rng=...`.
    """
    spawn(ctx, **spawn_options)
    while True:
        tick(ctx)
