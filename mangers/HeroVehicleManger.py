"""`HeroVehicleManager` — vehicle spawning + hero-only extras.

* `spawn_hero`   — spawn the hero vehicle, NOT autopiloted, record it.
* `set_autopilot`— toggle autopilot via the CARLA Traffic Manager.
* `spawn_sensors`— spawn every sensor attached to the hero (data NOT read).

sensor DATA is not read here. Spawned sensors are recorded on `.sensors`.
"""

import carla


def _sensor_transform(t):
    return carla.Transform(
        carla.Location(x=t["x"], y=t["y"], z=t["z"]),
        carla.Rotation(pitch=t["pitch"], yaw=t["yaw"], roll=t["roll"]),
    )


class HeroVehicleManager:
    """`VehicleManager` + hero extras: hero spawn, autopilot-off, sensor attach."""

    def __init__(self, world, traffic_manager=None):
        self.world = world
        self.traffic_manager = traffic_manager
        self.hero = None
        self.sensors = []



    def spawn_vehicle(self, blueprint_name, transform=None):
        """Spawn a vehicle. Raises RuntimeError if CARLA cannot place it.

        Tries `transform` first, then every CARLA map spawn point, until
        `try_spawn_actor` succeeds (a point can be occupied/blocked).

        `role_name`, when given, is applied to the blueprint BEFORE spawning.
        CARLA 0.9.16 native ROS 2 namespaces topics `/carla/<ego>/<sensor>/...`
        using the hero `ros_name` (+ `role_name`); a non-empty ego name is
        required, else the name has a repeated '/' (`/carla//...`) which is
        an INVALID ROS 2 topic name. `ros_name`, if present, is set to match.
        """
        blueprint = self.world.get_blueprint_library().find(blueprint_name)

        blueprint.set_attribute("role_name", str('hero'))
        blueprint.set_attribute("ros_name", str('hero'))

        
        point = transform if transform is not None else self.world.get_map().get_spawn_points()[0] 

        vehicle = self.world.try_spawn_actor(blueprint, point)
        if vehicle is not None:
            return vehicle

        raise RuntimeError(f"Vehicle spawn failed: {blueprint.id}")

    
    def spawn_hero(self, blueprint_name, transform=None):
        """Spawn the hero vehicle (inherited `spawn_vehicle`); NOT autopiloted.
        """
        hero = self.spawn_vehicle(blueprint_name, transform, role_name="hero")
        hero.set_autopilot(False)
        self.hero = hero
        return hero

    def spawn_sensors(self, sensors, hero=None):
        """Spawn every sensor attached to `hero`; attributes applied; data NOT read.
        `sensors` is a list of dicts (`type`, `id`, `transform`, `attributes`).
        """
        hero = hero if hero is not None else self.hero
        spawned = []
        for s in sensors:
            bp = self.world.get_blueprint_library().find(s["type"])
            for k, v in s.get("attributes", {}).items():
                bp.set_attribute(k, str(v))  

            bp.set_attribute("role_name", str(s["id"]))

            bp.set_attribute("ros_name", str(s["id"]))

            sensor = self.world.spawn_actor(bp, _sensor_transform(s["transform"]), attach_to=hero)
            sensor.enable_for_ros()
            spawned.append(sensor)
        self.sensors = spawned
        return spawned
