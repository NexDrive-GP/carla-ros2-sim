# carla-ros2-sim

A CARLA **0.9.16** driving simulation for a ROS 2 autonomous stack. It spawns one
hero vehicle with a full sensor rig (8 cameras + 1 LiDAR), populates the map with
NPC traffic, runs the world in synchronous mode, and publishes every sensor
through CARLA's native ROS 2 bridge (`--ros2`).

<p align="center">
  <img src="Screenshot%20from%202026-12-01%2011-50-04.png" alt="CARLA running the simulation with the hero vehicle, NPC traffic and pedestrians" width="880">
</p>
<p align="center"><em>The running simulation: hero vehicle (foreground), Traffic Manager NPCs and nav-mesh pedestrians.</em></p>

```
connect() ──► Context ──► spawn(ctx) ──► while True: ctx.tick()
                │                             │
                │                             ├─ world.tick()      (one sync step)
                │                             ├─ keep NPCs in range
                │                             └─ drive pedestrians
                └─ client, world, traffic_manager, actors, cached blueprint names
```

---

## Project structure

```
carla-ros2-sim/
├── runner.py                  # entry point
├── settings.py                # SETTINGS dict
├── carla_sensors_veh-35.yaml  # vehicle + sensor rig
├── mangers/
│   ├── ContextManger.py       # Context: state + tick (advance + maintain)
│   ├── ActorManger.py         # PointGenerator, WalkerMotion, ActorManager
│   └── HeroVehicleManger.py   # hero spawn + sensor attach
├── sim/
│   ├── __init__.py            # re-exports Context, connect, spawn
│   └── application.py         # connect, world settings, rig, spawn
├── tools/
│   ├── save_image.py          # Image topic -> PNG
│   └── save_snapshots.py      # all 8 cameras -> PNG + camera_info
└── snapshots/                 # camera captures written by save_snapshots.py
```

---

## What you get

| Component | Details |
|---|---|
| **Hero vehicle** | `vehicle.mercedes.coupe_2020`, spawned at a CARLA map spawn point with `role_name` / `ros_name` = `hero` (so every topic is `/carla/hero/...`), **not** autopiloted. |
| **Sensors** | 8 × RGB camera (1920×1080, 63.71° FOV, 10 Hz) + 1 × LiDAR (40 ch, 360°, 100 m, 20 Hz, −25°…+15°), attached to the hero from `carla_sensors_veh-35.yaml` and published with `enable_for_ros()`. |
| **NPC cars** | 20 by default, autopiloted through the CARLA Traffic Manager, spawned in a ring 40–100 m around the hero and recycled when they leave it. |
| **Pedestrians** | 20 by default, spawned on the navigation mesh (sidewalks, never stacked) and driven with `WalkerControl`. |
| **Simulation mode** | Synchronous, `fixed_delta_seconds = 0.05`; nothing advances until `ctx.tick()`. |

---

## Requirements

- **CARLA 0.9.16** server + its Python API (`carla` module)
- **ROS 2 Humble** — only needed on the machine that *views* the topics; the bridge itself runs inside CARLA
- Python packages:
  - runtime: `carla`, `PyYAML`
  - `tools/save_image.py` / `tools/save_snapshots.py`: `rclpy`, `numpy`, `Pillow`

> The 8 × 1080p cameras are heavy. On a 4 GB GPU expect a low tick rate unless
> you lower the camera resolution or raise `sensor_tick` in the rig YAML.

---

## Quick start

```bash
# 1) CARLA server (the --ros2 flag is required for publishing)
VK_ICD_FILENAMES=/usr/share/vulkan/icd.d/nvidia_icd.json \
__NV_PRIME_RENDER_OFFLOAD=1 __NV_PRIME_RENDER_OFFLOAD_PROVIDER=NVIDIA-G0 \
__GLX_VENDOR_LIBRARY_NAME=nvidia __VK_LAYER_NV_optimus=NVIDIA_only \
./CarlaUE4.sh -quality-level=Low -ResX=800 -ResY=600 --ros2

# 2) ROS 2 environment (second terminal)
source /opt/ros/humble/setup.bash

# 3) This repo (same shell that can import `carla` + `yaml`)
python3 runner.py
```

`runner.py` calls `connect()`, spawns the hero + sensors + NPCs, then loops
`ctx.tick()` forever. Stop it with `Ctrl+C`.

---

## How it works

| File | Role |
|---|---|
| `runner.py` | Entry point. `main()` → `connect()` → `run()` → `spawn()` → `while True: ctx.tick()`. |
| `sim/application.py` | Use cases + CARLA adapters: `connect`, `apply_simulation_settings`, `load_sensor_rig`, `spawn`. |
| `mangers/ContextManger.py` | `Context`: holds client/world/actors and owns the step — `advance()`, `maintain()`, `tick()`. Caches blueprint name lists once. |
| `mangers/ActorManger.py` | `PointGenerator` (spawn/walk points), `WalkerMotion` (pedestrian targets + `WalkerControl`), `ActorManager` (blueprints, spawn, range maintenance). `distance_2d` / `in_annulus` are module-level helpers. |
| `mangers/HeroVehicleManger.py` | Hero blueprint (`role_name` / `ros_name` = `hero`), `spawn_hero` (not autopiloted), `spawn_sensors` (attach + `enable_for_ros`). |
| `settings.py` | One `SETTINGS` dict: `carla`, `spawn`, `blueprints`. |
| `tools/save_image.py` | Save one `sensor_msgs/Image` frame to PNG/JPEG. |
| `tools/save_snapshots.py` | Save one frame from every hero camera (images + `camera_info`) in a single run. |

**The step, in order:**

1. `ctx.advance()` → `world.tick()` (blocks until physics + sensors are ready)
2. `ctx.maintain()` →
   - NPC cars/walkers beyond `max_radius` are destroyed and replaced inside the ring
   - pedestrians are steered toward a target inside `max_radius`

---

## Configuration — `settings.py`

```python
SETTINGS = {
    "carla":      {"host": "127.0.0.1", "port": 2000, "timeout": 10.0},
    "spawn":      {"num_vehicles": 20, "num_walkers": 20,
                   "config_path": "carla_sensors_veh-35.yaml",
                   "min_radius": 40.0, "max_radius": 100.0,
                   "walker_speed": 1.4},
    "blueprints": {"vehicle": "vehicle.*", "walker": "walker.pedestrian.*"},
}
```

| Key | Meaning |
|---|---|
| `carla.*` | CARLA server address/timeout used by `connect()`. |
| `spawn.num_vehicles` / `num_walkers` | How many NPCs to spawn (overridable per call). |
| `spawn.config_path` | Sensor-rig YAML (vehicle blueprint + sensors + transforms). |
| `spawn.min_radius` / `max_radius` | Spawn ring and recycle boundary, in metres from the hero (2D). |
| `spawn.walker_speed` | Pedestrian walking speed, m/s. |
| `blueprints.*` | CARLA blueprint filters used for cars and pedestrians. |

`spawn(ctx, ...)` accepts `config_path=`, `num_vehicles=`, `num_walkers=`,
`min_radius=`, `max_radius=`, `rng=` to override the defaults for one run.

**Sensor rig** (`carla_sensors_veh-35.yaml`) uses
`vehicle.mercedes.coupe_2020` (the real reference car, a Chrysler Pacifica, does
not exist in CARLA 0.9.16). Cameras are `1920×1080`, `fov 63.71`,
`sensor_tick 0.1`; the single merged LiDAR is 40 channels, 360°, 100 m range,
20 Hz, `rotation_frequency 20.0`. Sensors get `role_name` / `ros_name` equal to
their rig `id` (`CAM_B0`, `CAM_F0`, …).

---

## ROS 2 topics

While the sim runs, list them:

```bash
ros2 topic list
```

<p align="center">
  <img src="Screenshot%20from%202026-12-01%2011-45-00.png" alt="ros2 topic list output while the simulation is running" width="880">
</p>
<p align="center"><em><code>ros2 topic list</code> while the sim runs — 8 × <code>image</code>/<code>camera_info</code> pairs plus LiDAR, control, clock and tf topics.</em></p>

`CAM_<ID>` below means one of `CAM_B0, CAM_F0, CAM_L0, CAM_L1, CAM_L2, CAM_R0, CAM_R1, CAM_R2`.

| Topic | Message type | Interface fields |
|---|---|---|
| `/carla/hero/CAM_<ID>/image` | `sensor_msgs/msg/Image` | `header`, `height`, `width`, `encoding`, `is_bigendian`, `step`, `data` |
| `/carla/hero/CAM_<ID>/camera_info` | `sensor_msgs/msg/CameraInfo` | `header`, `height`, `width`, `distortion_model`, `d`, `k`, `r`, `p`, `binning_x`, `binning_y`, `roi` |
| `/carla/hero/LIDAR_MERGED/point_cloud` | `sensor_msgs/msg/PointCloud2` | `header`, `height`, `width`, `fields`, `is_bigendian`, `point_step`, `row_step`, `data`, `is_dense` |
| `/carla/hero/vehicle_control_cmd` | `carla_msgs/msg/CarlaEgoVehicleControl` | `header`, `throttle`, `steer`, `brake`, `hand_brake`, `reverse`, `gear`, `manual_gear_shift` |
| `/carla/hero/ackermann_control_cmd` | `ackermann_msgs/msg/AckermannDriveStamped` | `header`, `drive` (`steering_angle`, `steering_angle_velocity`, `speed`, `acceleration`, `jerk`) |
| `/clock` | `rosgraph_msgs/msg/Clock` | `clock` |
| `/tf` | `tf2_msgs/msg/TFMessage` | `transforms` (`header`, `child_frame_id`, `transform`) |
| `/rosout` | `rcl_interfaces/msg/Log` | `stamp`, `level`, `name`, `msg`, `file`, `function`, `line` |
| `/parameter_events` | `rcl_interfaces/msg/ParameterEvent` | `stamp`, `node`, `new_parameters`, `changed_parameters`, `deleted_parameters` |

Images are `bgra8`; `camera_info` carries the matching intrinsics.

### One snapshot per camera

One run of `tools/save_snapshots.py` captures every view at once (B0 → F0 → L0 →
L1 → L2 → R0 → R1 → R2):

<table align="center">
  <tr>
    <td align="center"><img src="snapshots/20261201-115943/CAM_B0.png" width="96"><br><sub>CAM_B0</sub></td>
    <td align="center"><img src="snapshots/20261201-115943/CAM_F0.png" width="96"><br><sub>CAM_F0</sub></td>
    <td align="center"><img src="snapshots/20261201-115943/CAM_L0.png" width="96"><br><sub>CAM_L0</sub></td>
    <td align="center"><img src="snapshots/20261201-115943/CAM_L1.png" width="96"><br><sub>CAM_L1</sub></td>
    <td align="center"><img src="snapshots/20261201-115943/CAM_L2.png" width="96"><br><sub>CAM_L2</sub></td>
    <td align="center"><img src="snapshots/20261201-115943/CAM_R0.png" width="96"><br><sub>CAM_R0</sub></td>
    <td align="center"><img src="snapshots/20261201-115943/CAM_R1.png" width="96"><br><sub>CAM_R1</sub></td>
    <td align="center"><img src="snapshots/20261201-115943/CAM_R2.png" width="96"><br><sub>CAM_R2</sub></td>
  </tr>
</table>

---

## Camera example

```bash
# Inspect one camera
ros2 topic info  /carla/hero/CAM_B0/camera_info     # type + publisher count
ros2 topic hz    /carla/hero/CAM_B0/image           # ~10 Hz
ros2 topic echo  /carla/hero/CAM_B0/image --once --field header

# Save one frame (bgra8 -> RGB PNG)
python3 tools/save_image.py /carla/hero/CAM_B0/image ~/Pictures/carla/CAM_B0.png

# Save every camera at once (1920x1080 PNG + camera_info JSON)
source /opt/ros/humble/setup.bash
python3 tools/save_snapshots.py
# -> snapshots/<timestamp>/CAM_B0.png, CAM_B0_camera_info.json, ... for all 8

# Only some cameras / a chosen folder
python3 tools/save_snapshots.py --camera B0 --camera F0 --output-dir ~/Pictures/carla
```

`save_snapshots.py` subscribes to all `/carla/hero/CAM_*/image` and
`/carla/hero/CAM_*/camera_info` topics at once, waits until every camera has a
frame, then writes `CAM_<ID>.png` plus `CAM_<ID>_camera_info.json`
(`width`, `height`, `distortion_model`, `d`, `k`, `r`, `p`).

Options: `--output-dir DIR`, `--camera {B0,F0,L0,L1,L2,R0,R1,R2}` (repeatable),
`--timeout SECONDS` (default 30), `--no-camera-info`.

`save_image.py [TOPIC] [OUTPUT] [--timeout SECONDS]` defaults to
`/carla/hero/CAM_B0/image` → `cam_b0.png`, and supports
`bgra8/rgba8/bgr8/rgb8/mono8` (no `cv_bridge` needed).
