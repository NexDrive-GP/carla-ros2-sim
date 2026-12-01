import math
import random
import carla

from settings import SETTINGS


def distance_2d(a, b):
    """Ground-plane distance between two locations, ignoring z."""
    return math.hypot(a.x - b.x, a.y - b.y)


def in_annulus(origin, point, min_radius=SETTINGS["spawn"]["min_radius"], max_radius=SETTINGS["spawn"]["max_radius"]):
    """min_radius < distance <= max_radius around origin (2D)."""
    return min_radius < distance_2d(origin, point) <= max_radius


class PointGenerator:
    """Random spawn and walk points around the hero car."""

    def __init__(self, world):
        self.world = world

    def spawn_points_around(self, car, min_radius=SETTINGS["spawn"]["min_radius"], max_radius=SETTINGS["spawn"]["max_radius"]):
        """CARLA map spawn points inside the annulus around the car."""
        origin = car.get_location()
        return [p for p in self.world.get_map().get_spawn_points()
                if in_annulus(origin, p.location, min_radius, max_radius)]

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

    def walker_point_around(self, car, min_radius=SETTINGS["spawn"]["min_radius"], max_radius=SETTINGS["spawn"]["max_radius"], rng=random, attempts=300):
        """A free pedestrian nav-mesh location inside the annulus around `car`."""
        origin = car.get_location()
        taken = [w.get_location() for w in self.world.get_actors().filter("walker.pedestrian.*")]
        for _ in range(attempts):
            loc = self.world.get_random_location_from_navigation()
            if loc is None:
                return None
            if not in_annulus(origin, loc, min_radius, max_radius):
                continue
            if any(distance_2d(loc, other) < 1.5 for other in taken):
                continue
            return carla.Transform(carla.Location(loc.x, loc.y, loc.z + 0.1))
        return None


class WalkerMotion:
    """Moves existing pedestrians toward random targets around the hero car."""

    def __init__(self, points):
        self.points = points

    def walker_target(self, car, walker, targets, max_radius=SETTINGS["spawn"]["max_radius"], rng=random):
        """Walking target for `walker`; re-picked when reached or out of range."""
        target = targets.get(walker.id)
        if target is not None:
            reached = distance_2d(walker.get_location(), target) <= 2.0
            in_bounds = in_annulus(car.get_location(), target, 0.0, max_radius)
            if not reached and in_bounds:
                return target
        transform = self.points.walker_point_around(car, 0.0, max_radius, rng)
        if transform is None:
            return None
        target = transform.location
        targets[walker.id] = target
        return target

    def drive_walkers(self, car, walkers, targets, speed=SETTINGS["spawn"].get("walker_speed", 1.4),
                      max_radius=SETTINGS["spawn"]["max_radius"], rng=random):
        """Walk every pedestrian toward its target with `WalkerControl`.

        CARLA's `controller.ai.walker` is not used: its nav agent rejects these
        walkers (`NAV: failed to set max speed`), so they never move.
        """
        for walker in walkers:
            if not walker.is_alive:
                continue
            target = self.walker_target(car, walker, targets, max_radius, rng)
            if target is None:
                continue
            location = walker.get_location()
            dx, dy = target.x - location.x, target.y - location.y
            distance = math.hypot(dx, dy)
            if distance < 0.5:
                continue
            walker.apply_control(carla.WalkerControl(carla.Vector3D(dx / distance, dy / distance, 0.0), speed))


class ActorManager:
    """Spawn and range-maintenance for NPC actors around the hero car.

    * annulus: min_radius < distance <= max_radius (2D, measured from the hero).
    * any spawned NPC outside the outer circle can be destroyed and replaced
      inside the annulus (`maintain_range`); only what we spawned is tracked;
      hero + attached sensors are exempt.
    * NPC cars are autopiloted via the CARLA Traffic Manager; hero is not.
    """

    def __init__(self, world, traffic_manager=None):
        self.world = world
        self.traffic_manager = traffic_manager
        self.points = PointGenerator(world)
        self.walker_motion = WalkerMotion(self.points)

    @staticmethod
    def blueprint_names(world, pattern, wheels=None):
        """Blueprint ids matching `pattern`, optionally only those with `wheels` wheels.

        With `wheels`, matches without `number_of_wheels` are skipped; if none
        pass the filter, all pattern matches are returned as a fallback.
        """
        blueprints = list(world.get_blueprint_library().filter(pattern))
        if wheels is not None:
            filtered = [
                bp.id
                for bp in blueprints
                if bp.has_attribute("number_of_wheels") and bp.get_attribute("number_of_wheels").as_int() == wheels
            ]
            if filtered:
                return filtered
        return [bp.id for bp in blueprints]

    @staticmethod
    def destroy(actor):
        """Destroy an actor if it is still alive."""
        if actor is not None and actor.is_alive:
            actor.destroy()

    def get_points(self, car, min_radius, max_radius, rng):
        points = self.points.spawn_points_around(car, min_radius, max_radius)
        if points:
            rng.shuffle(points)
            return points
        snapped = self.points.drivable_point_around(car, min_radius, max_radius, rng)
        return [snapped] if snapped is not None else []

    def spawn_actor(self, car, blueprint_name, min_radius=SETTINGS["spawn"]["min_radius"], max_radius=SETTINGS["spawn"]["max_radius"], rng=random):
        """
        Spawn one actor at a random spawn point inside the annulus.
        Returns None if no free spawn point inside the annulus could take it.
        """
        blueprint = self.world.get_blueprint_library().find(blueprint_name)
        for point in self.get_points(car, min_radius, max_radius, rng):
            actor = self.world.try_spawn_actor(blueprint, point)
            if actor is not None:
                return actor
        return None

    def spawn_walker(self, car, blueprint_name, min_radius=SETTINGS["spawn"]["min_radius"], max_radius=SETTINGS["spawn"]["max_radius"], rng=random):
        """Spawn one pedestrian on the nav mesh inside the annulus (None if no spot)."""
        blueprint = self.world.get_blueprint_library().find(blueprint_name)
        for _ in range(20):
            transform = self.points.walker_point_around(car, min_radius, max_radius, rng)
            if transform is None:
                return None
            actor = self.world.try_spawn_actor(blueprint, transform)
            if actor is not None:
                return actor
        return None

    def spawn_npcs(self, car, names, count, min_radius=SETTINGS["spawn"]["min_radius"], max_radius=SETTINGS["spawn"]["max_radius"], rng=random, autopilot=False):
        """Spawn `count` NPCs inside the annulus; returns the spawned actors."""
        spawned = []
        if not names:
            return spawned
        for _ in range(count):
            actor = self.spawn_actor(car, rng.choice(names), min_radius, max_radius, rng)
            if actor is not None:
                if autopilot:
                    actor.set_autopilot(True)
                spawned.append(actor)
        return spawned

    def spawn_walkers(self, car, count, min_radius=SETTINGS["spawn"]["min_radius"], max_radius=SETTINGS["spawn"]["max_radius"], rng=random):
        """Spawn `count` pedestrians on the nav mesh inside the annulus."""

        names = self.blueprint_names(self.world, SETTINGS["blueprints"]["walker"])
        walkers = []
        if not names:
            return walkers
        for _ in range(count):
            walker = self.spawn_walker(car, rng.choice(names), min_radius, max_radius, rng)
            if walker is not None:
                walkers.append(walker)
        return walkers
    
    def drive_walkers(self, *args, **kwargs):
        return self.walker_motion.drive_walkers(*args, **kwargs)
    
    def maintain_range(self, car, actors, names, min_radius=SETTINGS["spawn"]["min_radius"], max_radius=SETTINGS["spawn"]["max_radius"],
                       rng=random, autopilot=False):
        """
        Destroy actors outside the outer circle and replace each one inside the annulus.
        puts each replacement on Traffic Manager autopilot.
        """
        walkers = any(name.startswith("walker.") for name in names)
        origin = car.get_location()
        for actor in list(actors):
            if not in_annulus(origin, actor.get_location(), 0.0, max_radius):
                self.destroy(actor)
                actors.remove(actor)
                if names:
                    spawn = self.spawn_walker if walkers else self.spawn_actor
                    replacement = spawn(car, rng.choice(names), min_radius, max_radius, rng)
                    if replacement is not None:
                        if autopilot:
                            replacement.set_autopilot(True)
                        actors.append(replacement)
        return actors