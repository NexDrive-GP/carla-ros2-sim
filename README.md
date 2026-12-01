# carla-ros2-sim

CARLA 0.9.16 simulation for a ROS 2 autonomous stack: one hero vehicle with
a full sensor rig (8 cameras + 1 LiDAR), NPC traffic on autopilot, synchronous
world ticking, and CARLA's native ROS 2 bridge (`--ros2`) publishing sensors.

## What it does

- **`connect(host, port, timeout)`** — connect to CARLA, return `Context`
  (`client`, `world`, `traffic_manager`).
- **`spawn(ctx, ...)`** — spawn one hero (blueprint from the sensor YAML),
  attach all sensors, set sync mode + `fixed_delta_seconds`, and spawn
  `num_vehicles`/`num_walkers` NPCs in the annulus (`min_radius < d <= max_radius`).
  NPC cars are autopiloted; the hero is not.
- **`tick(ctx)` / `advance(ctx)`** — one synchronous `world.tick()`; then range
  maintenance: NPCs outside the outer radius are destroyed and respawned in range.
- **`run(ctx, **opts)`** — `spawn` then `while True: tick(ctx)`.
- **`main()`** — `connect_from_settings()` → `run()`.
- **`settings.py`** — constants `CARLA`, `SPAWN`, `BLUEPRINTS` (no TOML file).
- **`tools/save_image.py`** — save one `sensor_msgs/Image` frame to PNG.

Layers: `server.py` (entry) → `sim/application.py` (use cases) →
`sim/infrastructure.py` (CARLA) → `mangers/` (context + actor/vehicle managers).

## Quick start

```bash
# 1) CARLA server
VK_ICD_FILENAMES=/usr/share/vulkan/icd.d/nvidia_icd.json \
__NV_PRIME_RENDER_OFFLOAD=1 __NV_PRIME_RENDER_OFFLOAD_PROVIDER=NVIDIA-G0 \
__GLX_VENDOR_LIBRARY_NAME=nvidia __VK_LAYER_NV_optimus=NVIDIA_only \
./CarlaUE4.sh -quality-level=Low -ResX=800 -ResY=600 --ros2

# 2) ROS 2
source /opt/ros/humble/setup.bash

# 3) This repo (env with carla + PyYAML)
python3 server.py
```

Config: `settings.py` (`CARLA`, `SPAWN`, `BLUEPRINTS`). Sensor rig:
`carla_sensors_veh-35.yaml` (vehicle + transforms). Hero `ros_name` is `hero`,
so every topic is under `/carla/hero/`.

## Layout

```
server.py        entry point: connect -> spawn -> loop tick
settings.py      constants (carla, spawn, blueprints)
mangers/         Context, Actor, Vehicle, HeroVehicle managers
sim/             application.py (spawn/tick/run), infrastructure.py (CARLA)
tools/           save_image.py (save one Image frame to PNG)
carla_sensors_veh-35.yaml
```

## ROS 2 topics

`ros2 topic list -t` while the sim runs. `CAM_<ID>` = `CAM_B0,F0,L0,L1,L2,R0,R1,R2`.

| Topic | Type |
|---|---|
| `/carla/hero/CAM_<ID>/image` | `sensor_msgs/msg/Image` |
| `/carla/hero/CAM_<ID>/camera_info` | `sensor_msgs/msg/CameraInfo` |
| `/carla/hero/LIDAR_MERGED/point_cloud` | `sensor_msgs/msg/PointCloud2` |
| `/carla/hero/vehicle_control_cmd` | `carla_msgs/msg/CarlaEgoVehicleControl` |
| `/carla/hero/ackermann_control_cmd` | `ackermann_msgs/msg/AckermannDriveStamped` |
| `/clock` | `rosgraph_msgs/msg/Clock` |
| `/tf` | `tf2_msgs/msg/TFMessage` |
| `/rosout` | `rcl_interfaces/msg/Log` |
| `/parameter_events` | `rcl_interfaces/msg/ParameterEvent` |

Cameras: `1920x1080`, `bgra8`, `sensor_tick 0.1` (~10 Hz). LiDAR: 40 ch,
`[-25,+15]°`, 20 Hz, 360°.

## Camera example

```bash
ros2 topic info /carla/hero/CAM_B0/camera_info     # Type + publisher count
ros2 topic hz /carla/hero/CAM_B0/image              # ~10 Hz
ros2 topic echo /carla/hero/CAM_B0/image --once --field header

# save one frame (bgra8 -> RGB PNG)
python3 tools/save_image.py /carla/hero/CAM_B0/image ~/Pictures/carla/CAM_B0.png

# save every camera
for c in B0 F0 L0 L1 L2 R0 R1 R2; do
  python3 tools/save_image.py /carla/hero/CAM_$c/image ~/Pictures/carla/CAM_$c.png
done
```

If `/carla//...` appears or old topics linger, restart `server.py` and run
`ros2 daemon stop && ros2 daemon start`. Hero name must not be `ego_vehicle`
(CARLA emits `//` for it); it is set to `hero`.
