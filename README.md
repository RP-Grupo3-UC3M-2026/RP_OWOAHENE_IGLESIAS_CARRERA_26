# Mars Rover

A top-down 2D arcade game written in Python with pygame. You drive a purple
rover across the surface of Mars, collecting crystal samples while dodging
falling rocks and enemy drones that chase you. You have 3 lives. Runs are
short (1-5 minutes), restarting is instant, and the only thing saved between
runs is the high score.

Everything is drawn with pygame shapes: there are no image or sound assets.
The whole game is a single file, `game.py`, structured so it can later be
migrated to ROS 2 (see [ROS 2 migration plan](#ros-2-migration-plan)).

---

## Features

- **Rover**: smooth acceleration and friction, diagonal movement normalized,
  the drawing turns toward the direction of travel. The hitbox
  (`ROVER_HITBOX_RADIUS`) is slightly smaller than the drawing, so near misses
  are forgiven.
- **Samples**: up to 3 cyan crystals on screen at once, each worth 10 points
  (times the combo).
- **Combo**: collecting a sample within 3 seconds of the previous one raises
  the multiplier, up to x5. Getting hit resets it to x1.
- **Near misses**: a rock or drone that passes within 25 px of the rover
  without touching it gives +5 points and a "CLOSE!" text.
- **Golden sample**: 15% of new samples are golden. They are worth 50 points
  (times the combo), last only 5 seconds and blink before disappearing.
- **Rocks with warning**: a warning triangle appears at the top edge 0.6 s
  before each rock falls in at that position. Rocks have random sizes and
  slightly different speeds.
- **Drones**: from level 3 on, drones enter from the edges and chase the
  rover, keeping apart from each other. More and faster drones appear at
  higher levels.
- **Power-ups**: a token appears every few seconds. **Shield** makes the rover
  immune to hits; **Turbo** multiplies its speed by 1.5. Both last 5 seconds.
- **Upgrades on level up**: each level up freezes the game and offers 3 random
  upgrades out of 6 (Engines, Magnet, Repair, Batteries, Focus, Scanner). They
  stack up to level 3 and are lost on restart.
- **Events** (from level 4 on, one at a time, with a 3 s warning band):
  - **Dust storm**: visibility is reduced to a circle around the rover and the
    wind pushes it in a random direction.
  - **Meteor shower**: normal rocks are replaced by many small, fast meteors.
  - During an event, drones retreat off screen. Each event is followed by a
    short *breather* with fewer rocks.
- **Persistent high score**: stored in `highscore.txt` next to `game.py`.
  A "NEW RECORD!" message appears the moment you beat it.
- **Feedback**: particles, floating score texts, screen shake, hit-stop and
  a white flash on hits, an explosion on game over, and a terrain that slowly
  turns to sunset as the level rises.

---

## Requirements

- **Python** 3.8 or newer (developed and tested with Python 3.13.1)
- **pygame** 2.x (developed and tested with pygame 2.6.1)

No other dependencies.

## Installation

1. Install Python from <https://www.python.org/downloads/> and check it works:

   ```bash
   python --version
   ```

2. (Optional) Create and activate a virtual environment in the project folder:

   ```bash
   python -m venv venv
   # Windows
   venv\Scripts\activate
   # Linux / macOS
   source venv/bin/activate
   ```

3. Install pygame:

   ```bash
   pip install pygame
   ```

4. Check that pygame is installed:

   ```bash
   python -c "import pygame; print(pygame.version.ver)"
   ```

## Running the game

From the project folder:

```bash
python game.py
```

The window is 800 x 600 and runs at 60 FPS.

---

## Controls

| Action           | Keys                  | Where                           |
|------------------|-----------------------|---------------------------------|
| Start            | Any key               | Start screen                    |
| Move             | Arrow keys or `WASD`  | While playing                   |
| Pause / resume   | `P` or `Esc`          | While playing or paused         |
| Choose upgrade   | `1`, `2`, `3`         | Level-up (upgrade) screen       |
| Restart          | `R` or `Space`        | Game over screen                |
| Exit             | `Esc`                 | Start or game over screen       |
| Exit             | Close the window      | Anywhere                        |

---

## How to play

**Goal**: score as many points as possible before losing your 3 lives.
Touching a rock or a drone costs one life (unless the Shield is active) and
gives 2 seconds of invulnerability, during which the rover blinks.

**Levels**: every 5 samples collected (golden ones count as one) you go up a
level and get +25 points. Each level makes rocks faster, more frequent and
more numerous, up to fixed limits. Drones join at level 3 and events start at
level 4.

**Combo**: after collecting a sample, a timer bar starts in the HUD. Collect
another sample before it runs out to raise the multiplier (x2, x3 ... x5).
The multiplier applies to both normal and golden samples, so chaining samples
and grabbing golden ones at a high combo is the main way to score big.

**Upgrades**: every level up opens the upgrade screen with up to 3 random
choices. Press `1`, `2` or `3` to pick one:

| Upgrade   | Effect per level                              | Max level |
|-----------|-----------------------------------------------|-----------|
| Engines   | +30 px/s rover speed                          | 3         |
| Magnet    | Pulls samples within 60 px (per level)        | 3         |
| Repair    | +1 life (never above 5)                       | 3         |
| Batteries | +2 s power-up duration                        | 3         |
| Focus     | +1 s to keep the combo                        | 3         |
| Scanner   | +8% golden sample chance                      | 3         |

Upgrades at their max level are not offered, and Repair is not offered when
you already have 5 lives.

**Events**: from level 4 on, every 25-40 seconds a warning band announces
either a **dust storm** (10 s, limited visibility and wind) or a **meteor
shower** (8 s, many small fast meteors with their own warnings). Drones leave
the screen during the event and the following 6-second breather, when rocks
also fall less often.

---

## Code structure

All the code lives in `game.py`, organized in sections marked by comment
banners:

| Section                              | Contents                                                                  |
|--------------------------------------|---------------------------------------------------------------------------|
| Configuration constants              | Every tunable value: gameplay, difficulty, colors, art, layout, effects   |
| Interface                            | Fonts, panels, keycaps, HUD and screen layout constants                   |
| Impact effects (constants)           | Particles, shake, hit-stop and burst definitions                          |
| Game states                          | `START`, `PLAYING`, `PAUSED`, `UPGRADE`, `GAME_OVER`                      |
| Game state                           | The `GameState` dataclass                                                 |
| Input and movement                   | `read_keyboard_command()`, `apply_command()`, heading, wind, bounds       |
| Collisions                           | Circle-vs-circle helpers                                                  |
| High score file                      | `load_high_score()`, `save_high_score()`                                  |
| Score, levels and floating texts     | Points, level ups, combo, sunset                                          |
| Impact effects (logic)               | Particle bursts, shake, hit-stop, rover flash                             |
| Near misses                          | Near-miss detection and bonus                                             |
| Samples                              | Spawning, golden samples, magnet, collection                              |
| Rocks                                | Difficulty curve, warnings, meteors, falling                              |
| Drones                               | Spawning, chasing with separation, retreat                                |
| Power-ups                            | Spawning, pickup and countdown                                            |
| Special events                       | Event cycle: idle → warning → active → breather                           |
| Collisions and lives                 | `check_collisions()`, `lose_life()`                                       |
| Upgrades                             | Available upgrades and the upgrade screen                                 |
| Discrete actions                     | `reset_game()`, `toggle_pause()`, `activate_powerup()`, `select_upgrade()`|
| Drawing                              | Terrain, objects, HUD and every screen (pure rendering, no logic)        |
| Main loop                            | Event handling, per-frame update order and drawing                       |

### GameState

The entire game state is a single dataclass:

```python
@dataclass
class GameState:
    screen: str = START
    rover_x: float = PLAYFIELD_RECT.centerx
    rover_y: float = PLAYFIELD_RECT.centery
    rover_vx: float = 0
    rover_vy: float = 0
    score: int = 0
    lives: int = STARTING_LIVES
    level: int = 1
    samples: list = ...          # {"x", "y", "golden", "time_left"}
    rocks: list = ...            # {"x", "y", "radius", "speed_factor", "near_miss", "meteor"}
    drones: list = ...           # {"x", "y", "speed_factor", "near_miss"}
    active_powerups: dict = ...  # kind -> seconds left
    upgrades: dict = ...         # upgrade id -> level
    event_phase: str = EVENT_PHASE_IDLE
    # ... plus combo, timers, high score, particles and screen effects
```

Every update function takes the state as its first argument and modifies it
in place. The drawing functions only read it. The only things kept outside
`GameState` are rendering resources (fonts, the pre-drawn terrain) and a small
`screen_clock` that only drives menu entry animations.

### Time-based logic

Speeds are in pixels per second and timers in seconds. The main loop computes
`dt` from the pygame clock, capped at `MAX_DT`:

```python
dt = min(clock.tick(FPS) / MS_PER_SECOND, MAX_DT)
```

### Input separated from logic

The keyboard never moves the rover directly. `read_keyboard_command()` turns
the pressed keys into a command dict shaped like a ROS `Twist` message, and
`apply_command()` applies it to the state:

```python
def read_keyboard_command():
    """Return {"linear_x": -1..1, "linear_y": -1..1} from arrows / WASD."""
    ...

# In the main loop, while PLAYING:
command = read_keyboard_command()   # e.g. {"linear_x": 1.0, "linear_y": 0.0}
apply_command(state, command, dt)   # accelerate, move and clamp the rover
```

`apply_command()` does not know where the command came from, so any other
source (a ROS subscriber, an AI, a test) can drive the rover by producing the
same dict.

### Discrete actions

One-off actions are standalone functions that take the state and act on it:

| Function                              | What it does                                                                                 |
|---------------------------------------|----------------------------------------------------------------------------------------------|
| `reset_game(state)`                   | Resets every field to its default and starts playing; keeps the high score                  |
| `toggle_pause(state)`                 | Switches between `PLAYING` and `PAUSED`                                                      |
| `activate_powerup(state, kind)`       | Activates `POWERUP_SHIELD` or `POWERUP_TURBO` for `powerup_duration()` seconds               |
| `select_upgrade(state, upgrade_id)`   | Applies an offered upgrade; returns `False` and does nothing if it is not currently offered |

The main loop calls them from key presses; the game logic also calls
`activate_powerup()` when the rover picks up a token.

---

## ROS 2 migration plan

The architecture rules exist so each part maps directly onto a ROS 2 concept.
The plan is to wrap the game in a ROS 2 node (e.g. with `rclpy`) that keeps
running the same update and drawing functions.

| Game part                          | ROS 2 concept       | Plan                                                                     |
|------------------------------------|---------------------|--------------------------------------------------------------------------|
| Movement command (`linear_x/y`)    | Topic (subscriber)  | `geometry_msgs/msg/Twist` on e.g. `/cmd_vel`                             |
| `GameState`                        | Topic (publisher)   | Custom message published every frame, e.g. `/game_state`                 |
| `reset_game`, `toggle_pause`, ...  | Services            | One service server per action                                            |
| UPPERCASE constants                | Parameters          | Declared on the node, read at startup                                    |

### Command → Twist topic

A subscriber callback stores the latest `Twist`, and the loop builds the same
dict that `read_keyboard_command()` returns today:

```python
def cmd_vel_callback(self, msg):
    self.command = {"linear_x": msg.linear.x, "linear_y": msg.linear.y}

# In the loop, instead of read_keyboard_command():
apply_command(state, self.command, dt)
```

Note that screen `y` grows downward, so a sign convention for `linear_y` has to
be agreed on (or flipped) when mapping from a standard ROS frame.

### GameState → published message

A custom interface (e.g. `GameState.msg`) mirrors the dataclass fields:
scalars map to `string`, `float64`, `int32` and `bool`; the lists of samples,
rocks and drones become arrays of small custom messages (`Sample.msg`,
`Rock.msg`, `Drone.msg`). Purely visual fields (particles, shake, flash) can
be left out of the message. A publisher sends it every frame or at a fixed
rate.

### Discrete actions → services

| Function             | Possible service type                                              |
|----------------------|--------------------------------------------------------------------|
| `reset_game`         | `std_srvs/srv/Trigger`                                             |
| `toggle_pause`       | `std_srvs/srv/Trigger`                                             |
| `activate_powerup`   | Custom: request `string kind`, response `bool success`             |
| `select_upgrade`     | Custom: request `string upgrade_id`, response `bool success`       |

The service callbacks simply call the existing functions. `select_upgrade()`
already returns `True`/`False`, which maps directly to the response.

### Constants → parameters

Every UPPERCASE constant at the top of `game.py` becomes a node parameter:

```python
self.declare_parameter("rover_speed", ROVER_SPEED)
rover_speed = self.get_parameter("rover_speed").value
```

This makes it possible to tune difficulty from a launch file or YAML config
without touching the code.

---

## Configuration

All tuning is done by editing the UPPERCASE constants at the top of
`game.py`. There are no magic numbers in the logic. The most relevant ones
for difficulty:

| Constant                                   | Default | Effect                                              |
|--------------------------------------------|---------|-----------------------------------------------------|
| `STARTING_LIVES`                           | 3       | Lives at the start of a run                         |
| `ROVER_SPEED`                              | 300     | Rover top speed (px/s)                              |
| `ROVER_HITBOX_RADIUS`                      | 13      | Smaller = more forgiving collisions                 |
| `SAMPLES_PER_LEVEL`                        | 5       | Samples needed per level                            |
| `ROCK_SPEED` / `ROCK_SPEED_PER_LEVEL`      | 240 / 20| Rock speed at level 1 and its increase per level    |
| `ROCK_SPEED_MAX`                           | 420     | Rock speed cap                                      |
| `ROCK_SPAWN_INTERVAL`                      | 0.75    | Seconds between rocks at level 1                    |
| `ROCK_SPAWN_INTERVAL_DECREASE_PER_LEVEL`   | 0.04    | How much faster rocks appear per level              |
| `ROCK_MIN_SPAWN_INTERVAL`                  | 0.35    | Fastest rock spawn rate                             |
| `ROCKS_MAX_COUNT_START` / `ROCKS_MAX_COUNT`| 5 / 7   | Simultaneous rocks at level 1 / cap                 |
| `ROCK_WARNING_TIME`                        | 0.6     | Warning time before a rock falls                    |
| `DRONE_START_LEVEL`                        | 3       | First level with drones                             |
| `DRONE_SPEED` / `DRONE_SPEED_MAX`          | 90 / 160| Drone speed at start / cap                          |
| `DRONE_MAX_COUNT`                          | 3       | Maximum simultaneous drones                         |
| `COMBO_TIMEOUT` / `COMBO_MAX`              | 3.0 / 5 | Combo window (s) and highest multiplier             |
| `GOLDEN_SAMPLE_CHANCE`                     | 0.15    | Probability of a golden sample                      |
| `POWERUP_SPAWN_INTERVAL`                   | 8       | Seconds before a new power-up appears               |
| `POWERUP_DURATION_SECONDS`                 | 5       | Power-up duration                                   |
| `EVENT_START_LEVEL`                        | 4       | First level with events                             |
| `EVENT_MIN_INTERVAL` / `EVENT_MAX_INTERVAL`| 25 / 40 | Random wait between events (s)                      |
| `BREATHER_DURATION`                        | 6       | Calm period after an event (s)                      |
| `INVULNERABILITY_SECONDS`                  | 2       | Invulnerability after a hit                         |

To reset the high score, delete `highscore.txt`.

---

## Authors

- `ALBERTO IGLESIAS GALLEGO`
- `GODFRED OWOAHENE AMPIM`
- `ALEJANDRO CARRERA PEREZ`

Robot Programming course - `<uc3m / 3º>`
