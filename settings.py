from __future__ import annotations

#: Root shared settings.
SETTINGS = {
    "carla": {
        "host": "127.0.0.1",
        "port": 2000,
        "timeout": 10.0,
    },
    "spawn": {
        "num_vehicles": 20,
        "num_walkers": 20,
        "config_path": "carla_sensors_veh-35.yaml",
        "min_radius": 40.0,
        "max_radius": 100.0,
        "walker_speed": 1.4,
    },
    "blueprints": {
        "vehicle": "vehicle.*",
        "walker": "walker.pedestrian.*",
    },
}