"""`HeroVehicleManager` — vehicle spawning + hero-only extras.

Inherits `VehicleManager` (blueprint resolution + `spawn_vehicle`) and adds
what only the hero needs:

* `spawn_hero`   — spawn the hero vehicle, NOT autopiloted, record it.
* `set_autopilot`— toggle autopilot via the CARLA Traffic Manager.
* `spawn_sensors`— spawn every sensor attached to the hero (data NOT read).

`spawn_sensors` is a feature of the hero vehicle manager; attributes applied;
`role_name` + `ros_name` set; **`enable_for_ros()` called per sensor** (CARLA
0.9.16 native ROS 2 — requires CARLA server `--ros2`; attaching != publishing);
sensor DATA is not read here. Spawned sensors are recorded on `.sensors`.
Shared values come from `settings.py`, never duplicated.
"""

import carla

from mangers.VehicleManger import VehicleManager


def _sensor_transform(t):
    return carla.Transform(
        carla.Location(x=t["x"], y=t["y"], z=t["z"]),
        carla.Rotation(pitch=t["pitch"], yaw=t["yaw"], roll=t["roll"]),
    )


class HeroVehicleManager(VehicleManager):
    """`VehicleManager` + hero extras: hero spawn, autopilot-off, sensor attach."""

    def __init__(self, world, traffic_manager=None):
        super().__init__(world)
        self.traffic_manager = traffic_manager
        self.hero = None
        self.sensors = []

    def spawn_hero(self, blueprint_name, transform=None):
        """Spawn the hero vehicle (inherited `spawn_vehicle`); NOT autopiloted.

        Records + returns the hero. Hero itself is not range-limited; caller
        picks `transform`, else CARLA map spawn points are tried in order.
        """
        hero = self.spawn_vehicle(blueprint_name, transform, role_name="hero")
        self.set_autopilot(hero, False)
        self.hero = hero
        return hero

    def set_autopilot(self, vehicle, enabled):
        """Enable/disable autopilot; routes through Traffic Manager when present."""
        if self.traffic_manager is None:
            vehicle.set_autopilot(enabled)
        else:
            vehicle.set_autopilot(enabled, self.traffic_manager.get_port())

    def spawn_sensors(self, sensors, hero=None):
        """Spawn every sensor attached to `hero`; attributes applied; data NOT read.

        `sensors` is a list of dicts (`type`, `id`, `transform`, `attributes`).
        `hero` defaults to the hero recorded by `spawn_hero`. Applies
        attributes (stringified); sets `role_name` + `ros_name`; calls
        `sensor.enable_for_ros()` (CARLA 0.9.16 native ROS 2; needs server
        `--ros2`; data NOT read here). Returns spawned; stored on `.sensors`.
        """
        hero = hero if hero is not None else self.hero
        spawned = []
        for s in sensors:
            bp = self.world.get_blueprint_library().find(s["type"])
            for k, v in s.get("attributes", {}).items():
                bp.set_attribute(k, str(v))  # CARLA requires string values
            if bp.has_attribute("role_name"):
                bp.set_attribute("role_name", str(s["id"]))
            if bp.has_attribute("ros_name"):  # CARLA 0.9.16 native ROS 2 topic naming
                bp.set_attribute("ros_name", str(s["id"]))
            sensor = self.world.spawn_actor(bp, _sensor_transform(s["transform"]), attach_to=hero)
            # CARLA 0.9.16 native ROS 2: attaching != publishing; enable ROS output per sensor.
            # Requires CARLA server launched with `--ros2`.
            if hasattr(sensor, "enable_for_ros"):
                sensor.enable_for_ros()
            spawned.append(sensor)
        self.sensors = spawned
        return spawned
