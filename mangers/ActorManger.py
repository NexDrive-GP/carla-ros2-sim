import math
import random
import carla

from settings import SETTINGS

# --- spawn geometry -------------------------------------------------------

# Shared values live in settings.py ([spawn] / [blueprints]); nothing
# duplicated as a module-level literal. Read via `settings`.


def blueprint_names(world, pattern):
    """Blueprint ids matching a CARLA filter pattern."""
    return [bp.id for bp in world.get_blueprint_library().filter(pattern)]


def car_blueprint_names(world):
    """`vehicle.*` restricted to real 4-wheeled cars (no bikes/trucks)."""
    lib = world.get_blueprint_library()
    cars = [
        bp.id
        for bp in lib.filter(SETTINGS["blueprints"]["vehicle"])
        if bp.has_attribute("number_of_wheels") and bp.get_attribute("number_of_wheels").as_int() == 4
    ]
    return cars or [bp.id for bp in lib.filter(SETTINGS["blueprints"]["vehicle"])]


def distance_2d(a, b):
    """Ground-plane distance between two locations, ignoring z."""
    return math.hypot(a.x - b.x, a.y - b.y)


def in_annulus(origin, point, min_radius=SETTINGS["spawn"]["min_radius"], max_radius=SETTINGS["spawn"]["max_radius"]):
    """min_radius < distance <= max_radius around origin (2D)."""
    return min_radius < distance_2d(origin, point) <= max_radius


def out_of_range(origin, point, max_radius=SETTINGS["spawn"]["max_radius"]):
    """distance > max_radius around origin (2D)."""
    return distance_2d(origin, point) > max_radius


class ActorManager:
    """Spawn and range-maintenance for NPC actors around the hero car.

    * annulus: min_radius < distance <= max_radius (2D); see `mangers`.
    * any spawned NPC outside the outer circle can be destroyed and replaced
      inside the annulus (`maintain_range`); only what we spawned is tracked;
      hero + attached sensors are exempt.
    * NPC cars are autopiloted via the CARLA Traffic Manager; hero is not.
    """

    def __init__(self, world, traffic_manager=None):
        self.world = world
        self.traffic_manager = traffic_manager

    @staticmethod
    def distance_2d(a, b):
        """Ground-plane distance, ignoring z."""
        return math.hypot(a.x - b.x, a.y - b.y)

    @classmethod
    def in_range(cls, car, location, min_radius=SETTINGS["spawn"]["min_radius"], max_radius=SETTINGS["spawn"]["max_radius"]):
        """min_radius < distance <= max_radius around the car (2D)."""
        return in_annulus(car.get_location(), location, min_radius, max_radius)

    @classmethod
    def out_of_range(cls, car, location, max_radius=SETTINGS["spawn"]["max_radius"]):
        """distance > max_radius around the car (2D)."""
        return out_of_range(car.get_location(), location, max_radius)

    def spawn_points_around(self, car, min_radius=SETTINGS["spawn"]["min_radius"], max_radius=SETTINGS["spawn"]["max_radius"]):
        """CARLA map spawn points inside the annulus around the car."""
        origin = car.get_location()
        return [p for p in self.world.get_map().get_spawn_points() if in_annulus(origin, p.location, min_radius, max_radius)]

    def drivable_point_around(self, car, min_radius=SETTINGS["spawn"]["min_radius"], max_radius=SETTINGS["spawn"]["max_radius"], rng=random):
        """A random point inside the annulus snapped to a Driving lane."""
        origin = car.get_location()
        for _ in range(20):
            angle = rng.uniform(0.0, 2.0 * math.pi)
            dist = rng.uniform(min_radius, max_radius)
            loc = carla.Location(x=origin.x + dist * math.cos(angle), y=origin.y + dist * math.sin(angle), z=origin.z)
            wp = self.world.get_map().get_waypoint(loc, project_to_road=True, lane_type=carla.LaneType.Driving)
            if wp is None:
                continue
            if in_annulus(origin, wp.transform.location, min_radius, max_radius):
                return wp.transform
        return None

    def spawn_actor(self, car, blueprint_name, min_radius=SETTINGS["spawn"]["min_radius"], max_radius=SETTINGS["spawn"]["max_radius"], rng=random):
        """Spawn one actor at a random spawn point inside the annulus.

        Returns None if no free spawn point inside the annulus could take it.
        """
        blueprint = self.world.get_blueprint_library().find(blueprint_name)
        points = self.spawn_points_around(car, min_radius, max_radius)
        if not points:
            snapped = self.drivable_point_around(car, min_radius, max_radius, rng)
            points = [snapped] if snapped is not None else []
        rng.shuffle(points)
        for point in points:
            actor = self.world.try_spawn_actor(blueprint, point)
            if actor is not None:
                return actor
        return None

    def set_autopilot(self, actor, enabled):
        """Enable/disable CARLA autopilot via the Traffic Manager."""
        if self.traffic_manager is None:
            actor.set_autopilot(enabled)
        else:
            actor.set_autopilot(enabled, self.traffic_manager.get_port())

    def spawn_npcs(self, car, blueprint_names_, count, min_radius=SETTINGS["spawn"]["min_radius"], max_radius=SETTINGS["spawn"]["max_radius"], rng=random, autopilot=False):
        """Spawn `count` NPCs inside the annulus; returns the spawned actors.

        `autopilot=True` puts each spawned car on Traffic Manager autopilot.
        """
        spawned = []
        if not blueprint_names_:
            return spawned
        for _ in range(count):
            actor = self.spawn_actor(car, rng.choice(blueprint_names_), min_radius, max_radius, rng)
            if actor is not None:
                if autopilot:
                    self.set_autopilot(actor, True)
                spawned.append(actor)
        return spawned

    def attach_walker_ai(self, walker):
        """Attach CARLA `controller.ai.walker`, start it, random nav target.

        CARLA walkers do not move on their own. (Pedestrian AI, not hero control.)
        """
        controller_bp = self.world.get_blueprint_library().find("controller.ai.walker")
        controller = self.world.spawn_actor(controller_bp, carla.Transform(), attach_to=walker)
        controller.start()
        target = self.world.get_random_location_from_navigation()
        if target is not None:
            controller.go_to_location(target)
        return controller

    def spawn_walkers(self, car, count, min_radius=SETTINGS["spawn"]["min_radius"], max_radius=SETTINGS["spawn"]["max_radius"], rng=random):
        """Spawn `count` pedestrians inside the annulus and start walker AI."""
        walkers = self.spawn_npcs(car, blueprint_names(self.world, SETTINGS["blueprints"]["walker"]), count, min_radius, max_radius, rng)
        for walker in walkers:
            self.attach_walker_ai(walker)
        return walkers

    @staticmethod
    def destroy(actor):
        if actor is not None and actor.is_alive:
            actor.destroy()

    def maintain_range(self, car, actors, blueprint_names_, min_radius=SETTINGS["spawn"]["min_radius"], max_radius=SETTINGS["spawn"]["max_radius"],
                       rng=random, autopilot=False, walker_ai=False):
        """In-place range maintenance.

        Any actor outside the outer circle (distance > max_radius) is destroyed
        and one replacement is spawned inside the annulus. Silent; returns actors.
        `autopilot=True` puts each replacement on Traffic Manager autopilot;
        `walker_ai=True` attaches a `controller.ai.walker` to replacements.
        """
        for actor in list(actors):  # copy: we mutate `actors` while iterating
            if out_of_range(car.get_location(), actor.get_location(), max_radius):
                self.destroy(actor)
                actors.remove(actor)
                if blueprint_names_:
                    replacement = self.spawn_actor(car, rng.choice(blueprint_names_), min_radius, max_radius, rng)
                    if replacement is not None:
                        if autopilot:
                            self.set_autopilot(replacement, True)
                        if walker_ai:
                            self.attach_walker_ai(replacement)
                        actors.append(replacement)
        return actors
