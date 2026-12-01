from settings import SETTINGS

# Blueprint filter lives in settings.py ([blueprints]); nothing duplicated here.


class VehicleManager:
    """Vehicle spawning. No control and no read-data."""

    def __init__(self, world):
        self.world = world

    def find_vehicle_blueprint(self, blueprint_name):
        """Resolve a vehicle blueprint id.

        Order: exact `find`, then substring match, then first `vehicle.*`.
        Raises RuntimeError only if the library has no vehicles at all.
        """
        lib = self.world.get_blueprint_library()
        try:
            return lib.find(blueprint_name)
        except IndexError:
            pass

        needle = blueprint_name.lower().split(".")[-1]
        vehicles = sorted(lib.filter(SETTINGS["blueprints"]["vehicle"]), key=lambda bp: bp.id)
        for bp in vehicles:
            if needle in bp.id.lower():
                return bp
        if vehicles:
            return vehicles[0]
        raise RuntimeError(f"No vehicle blueprints available (wanted {blueprint_name!r})")

    def spawn_vehicle(self, blueprint_name, transform=None, role_name=None):
        """Spawn a vehicle. Raises RuntimeError if CARLA cannot place it.

        Tries `transform` first, then every CARLA map spawn point, until
        `try_spawn_actor` succeeds (a point can be occupied/blocked).

        `role_name`, when given, is applied to the blueprint BEFORE spawning.
        CARLA 0.9.16 native ROS 2 namespaces topics `/carla/<ego>/<sensor>/...`
        using the hero `ros_name` (+ `role_name`); a non-empty ego name is
        required, else the name has a repeated '/' (`/carla//...`) which is
        an INVALID ROS 2 topic name. `ros_name`, if present, is set to match.
        """
        blueprint = self.find_vehicle_blueprint(blueprint_name)

        if role_name:
            if blueprint.has_attribute("role_name"):
                blueprint.set_attribute("role_name", str(role_name))
            if blueprint.has_attribute("ros_name"):
                blueprint.set_attribute("ros_name", str(role_name))

        candidates = [] if transform is None else [transform]
        candidates += list(self.world.get_map().get_spawn_points())

        for point in candidates:
            vehicle = self.world.try_spawn_actor(blueprint, point)
            if vehicle is not None:
                return vehicle

        raise RuntimeError(f"Vehicle spawn failed: {blueprint.id}")
