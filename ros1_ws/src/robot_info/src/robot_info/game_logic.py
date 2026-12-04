"""Mars Rover game logic: the GameState dataclass and every update rule (movement, samples, rocks,
drones, power-ups, upgrades, events, combo, near misses, levels, high score, impact effects).

No drawing and no ROS here: game_node feeds it commands and dt, and renderer.py draws the state.
"""

import math
import os
import random
from dataclasses import dataclass, field, fields

from robot_info import config as cfg
from robot_info.difficulty import DEFAULT_DIFFICULTY, difficulty_multiplier


# ---------------------------------------------------------------------------
# Game state
# ---------------------------------------------------------------------------
@dataclass
class GameState:
    """Everything that changes during a run (positions, timers, score, effects...). Only plain data."""

    screen: str = cfg.START
    rover_x: float = cfg.PLAYFIELD_RECT.centerx
    rover_y: float = cfg.PLAYFIELD_RECT.centery
    rover_vx: float = 0  # rover velocity (pixels per second)
    rover_vy: float = 0
    rover_heading: float = cfg.ROVER_START_HEADING  # degrees the rover drawing points to (0 = right)
    anim_time: float = 0  # seconds played in this run (drives pulses, blinks and moving dust)
    sunset: float = 0  # 0 = day, 1 = full bluish sunset (follows the level smoothly)
    samples: list = field(default_factory=list)  # each sample is {"x", "y", "golden": bool, "time_left": float}
    sample_spawn_timer: float = cfg.SAMPLE_SPAWN_INTERVAL  # seconds until the next sample appears
    score: int = 0
    lives: int = cfg.STARTING_LIVES
    level: int = 1
    samples_collected: int = 0  # samples collected in this run (sets the level)
    level_message_time_left: float = 0  # seconds the "LEVEL X" message is still shown
    active_powerups: dict = field(default_factory=dict)  # kind -> seconds left
    powerup_kind: str = ""  # power-up waiting on screen ("" means none)
    powerup_x: float = 0
    powerup_y: float = 0
    powerup_spawn_timer: float = cfg.POWERUP_SPAWN_INTERVAL  # seconds until the next power-up appears
    rocks: list = field(default_factory=list)  # each rock is {"x", "y", "radius", "speed_factor", "near_miss", "meteor"}
    rock_warnings: list = field(default_factory=list)  # each is {"x", "radius", "speed_factor", "time_left", "meteor"}
    rock_spawn_timer: float = 0  # seconds until the next rock warning appears
    drones: list = field(default_factory=list)  # each drone is {"x", "y", "speed_factor", "near_miss"}
    drone_spawn_timer: float = 0  # seconds until the next drone appears
    invulnerable_time: float = 0  # seconds of invulnerability left after a hit
    combo: int = 1  # current sample points multiplier
    combo_time_left: float = 0  # seconds left to collect the next sample and keep the combo
    high_score: int = 0  # best score ever (kept by reset_game)
    record_at_start: int = 0  # high score when this run started
    new_record_shown: bool = False  # "NEW RECORD!" already shown in this run
    floating_texts: list = field(default_factory=list)  # each is {"text", "x", "y", "time_left", "duration", "big", "color"}
    upgrades: dict = field(default_factory=dict)  # upgrade id -> level (missing means 0)
    upgrade_choices: list = field(default_factory=list)  # upgrade ids offered on the UPGRADE screen
    upgrades_pending: int = 0  # upgrade screens still to show (earned by leveling up)
    event_phase: str = cfg.EVENT_PHASE_IDLE
    event_kind: str = ""  # event being warned about or happening ("" means none)
    event_timer: float = field(default_factory=lambda: random_event_interval())  # seconds until the next warning
    event_time_left: float = 0  # seconds left in the current warning, event or breather
    wind_x: float = 0  # storm wind velocity (pixels per second) pushing the rover
    wind_y: float = 0
    # Impact effects (visual only)
    particles: list = field(default_factory=list)  # each is {"kind", "x", "y", "vx", "vy", "time_left", "duration",
    #                                                "size", "color", "drag", "gravity", "angle", "spin", "shape"}
    dust_to_spawn: float = 0  # wheel dust puffs owed (fractions add up between frames)
    shake_time_left: float = 0
    shake_duration: float = cfg.SCREEN_SHAKE_DURATION
    shake_intensity: float = 0  # largest offset (pixels) of the current shake
    shake_x: float = 0  # current world offset (pixels) caused by the shake
    shake_y: float = 0
    hit_stop_time_left: float = 0  # seconds the game stays frozen after a hit
    rover_flash_time_left: float = 0  # seconds the rover still flashes white
    rover_destroyed: bool = False  # the last life was lost: the rover exploded and the game over screen is coming
    game_over_delay_left: float = 0  # seconds until the game over screen
    # Player settings (kept by reset_game)
    difficulty: str = DEFAULT_DIFFICULTY  # "easy", "medium" or "hard" (see difficulty.py)
    player_color: int = cfg.DEFAULT_PLAYER_COLOR  # key of PLAYER_COLORS



# ---------------------------------------------------------------------------
# Input and movement
# ---------------------------------------------------------------------------
def movement_command(directions):
    """Turn the set of held directions ("UP", "LEFT"...) into a movement command like a ROS Twist:
    linear_x and linear_y in -1..1 (replaces the original direct keyboard reading)."""
    linear_x = 0.0
    linear_y = 0.0
    for direction in directions:
        dx, dy = cfg.DIRECTION_VECTORS[direction]
        linear_x += dx
        linear_y += dy
    return {"linear_x": linear_x, "linear_y": linear_y}


def apply_command(state, command, dt):
    """Accelerate the rover toward the commanded velocity (or brake with friction when there is
    no command) and move it for dt seconds. Diagonals are normalized and the rover stays on screen."""
    vx = command["linear_x"]
    vy = command["linear_y"]
    length = (vx * vx + vy * vy) ** 0.5
    if length > 1:
        vx /= length
        vy /= length

    speed = cfg.ROVER_SPEED + upgrade_level(state, cfg.UPGRADE_ENGINES) * cfg.ENGINES_SPEED_PER_LEVEL
    if cfg.POWERUP_TURBO in state.active_powerups:
        speed *= cfg.TURBO_SPEED_MULTIPLIER
    target_vx = vx * speed
    target_vy = vy * speed

    # Change the velocity toward the target, at most rate * dt in this frame
    rate = cfg.ROVER_ACCELERATION if length > 0 else cfg.ROVER_FRICTION
    dvx = target_vx - state.rover_vx
    dvy = target_vy - state.rover_vy
    velocity_gap = (dvx * dvx + dvy * dvy) ** 0.5
    max_change = rate * dt
    if velocity_gap <= max_change:
        state.rover_vx = target_vx
        state.rover_vy = target_vy
    else:
        state.rover_vx += dvx / velocity_gap * max_change
        state.rover_vy += dvy / velocity_gap * max_change

    state.rover_x += state.rover_vx * dt
    state.rover_y += state.rover_vy * dt
    keep_rover_in_playfield(state)


def update_rover_heading(state, dt):
    """Turn the rover drawing toward the direction of its real velocity, at most ROVER_TURN_SPEED
    degrees per second (the shortest way round). When it is almost stopped, it keeps its heading."""
    speed = math.hypot(state.rover_vx, state.rover_vy)
    if speed < cfg.ROVER_TURN_MIN_SPEED:
        return
    target = math.degrees(math.atan2(state.rover_vy, state.rover_vx))
    difference = (target - state.rover_heading + 180) % 360 - 180  # in -180..180
    step = cfg.ROVER_TURN_SPEED * dt
    if abs(difference) <= step:
        state.rover_heading = target
    else:
        state.rover_heading += math.copysign(step, difference)
    state.rover_heading = (state.rover_heading + 180) % 360 - 180


def apply_wind(state, dt):
    """Push the rover with the storm wind (zero when there is no storm)."""
    state.rover_x += state.wind_x * dt
    state.rover_y += state.wind_y * dt
    keep_rover_in_playfield(state)


def keep_rover_in_playfield(state):
    """Keep the whole rover inside PLAYFIELD_RECT (rover_x, rover_y is its center).
    Hitting an edge stops the velocity on that axis, so the rover does not stick to the wall."""
    half_w = cfg.ROVER_WIDTH / 2
    half_h = cfg.ROVER_HEIGHT / 2
    clamped_x = max(cfg.PLAYFIELD_RECT.left + half_w, min(cfg.PLAYFIELD_RECT.right - half_w, state.rover_x))
    clamped_y = max(cfg.PLAYFIELD_RECT.top + half_h, min(cfg.PLAYFIELD_RECT.bottom - half_h, state.rover_y))
    if clamped_x != state.rover_x:
        state.rover_vx = 0
    if clamped_y != state.rover_y:
        state.rover_vy = 0
    state.rover_x = clamped_x
    state.rover_y = clamped_y


# ---------------------------------------------------------------------------
# Collisions
# ---------------------------------------------------------------------------
def circles_collide(x1, y1, r1, x2, y2, r2):
    """Return True if two circles overlap."""
    dx = x1 - x2
    dy = y1 - y2
    radius_sum = r1 + r2
    return dx * dx + dy * dy < radius_sum * radius_sum


def rover_touches(state, x, y, radius):
    """Return True if the rover hitbox overlaps a circle at (x, y) with the given radius."""
    return circles_collide(state.rover_x, state.rover_y, cfg.ROVER_HITBOX_RADIUS, x, y, radius)


# ---------------------------------------------------------------------------
# High score file
# ---------------------------------------------------------------------------
def high_score_path():
    """Full path of the high score file, in the ROS home folder (ROS_HOME or ~/.ros)."""
    folder = os.environ.get(cfg.HIGH_SCORE_DIR_ENV) or os.path.expanduser(cfg.HIGH_SCORE_DEFAULT_DIR)
    return os.path.join(folder, cfg.HIGH_SCORE_FILE)


def load_high_score():
    """Read the high score from the file. A missing or corrupt file means 0."""
    try:
        with open(high_score_path()) as file:
            return max(0, int(file.read().strip()))
    except (OSError, ValueError):
        return 0


def save_high_score(score):
    """Write the high score to the file (if it cannot be written, the game goes on)."""
    try:
        os.makedirs(os.path.dirname(high_score_path()), exist_ok=True)
        with open(high_score_path(), "w") as file:
            file.write(str(score))
    except OSError:
        pass


# ---------------------------------------------------------------------------
# Score percentage
# ---------------------------------------------------------------------------
def score_percentage(user_best, high_score):
    """Best score of a user as a percentage (0-100) of the all-time high score (100 if it is the record)."""
    if high_score <= 0 or user_best >= high_score:
        return cfg.PERCENT_FULL
    return int(round(cfg.PERCENT_FULL * user_best / high_score))


# ---------------------------------------------------------------------------
# Score, levels and floating texts
# ---------------------------------------------------------------------------
def add_floating_text(state, text, x, y, seconds, big, color):
    """Show a short text at (x, y) that rises and disappears after the given seconds."""
    state.floating_texts.append({"text": text, "x": x, "y": y, "time_left": seconds, "duration": seconds,
                                 "big": big, "color": color})


def update_floating_texts(state, dt):
    """Move floating texts up and remove the ones whose time is over."""
    for text in state.floating_texts:
        text["y"] -= cfg.FLOATING_TEXT_RISE_SPEED * dt
        text["time_left"] -= dt
    state.floating_texts = [text for text in state.floating_texts if text["time_left"] > 0]


# ---------------------------------------------------------------------------
# Impact effects (visual only: particles, screen shake, hit-stop, rover flash)
# ---------------------------------------------------------------------------
def add_particle(state, kind, x, y, vx, vy, seconds, size, color, drag=0, gravity=0, spin=0):
    """Add one particle. Beyond MAX_PARTICLES the oldest one is removed. Debris gets its own jagged shape."""
    if len(state.particles) >= cfg.MAX_PARTICLES:
        state.particles.pop(0)
    shape = []
    if kind == cfg.PARTICLE_DEBRIS:
        shape = [(2 * math.pi * i / cfg.DEBRIS_SHAPE_POINTS, random.uniform(1 - cfg.DEBRIS_SHAPE_JAGGEDNESS, 1))
                 for i in range(cfg.DEBRIS_SHAPE_POINTS)]
    state.particles.append({"kind": kind, "x": x, "y": y, "vx": vx, "vy": vy, "time_left": seconds,
                            "duration": seconds, "size": size, "color": color, "drag": drag, "gravity": gravity,
                            "angle": random.uniform(0, 360), "spin": spin, "shape": shape})


def spawn_burst(state, kind, x, y, burst, colors, size_scale=1):
    """Throw burst["count"] particles of one kind from (x, y) in random directions (see the burst constants)."""
    for _ in range(burst["count"]):
        direction = random.uniform(0, 2 * math.pi)
        speed = random.uniform(*burst["speed"])
        add_particle(state, kind, x, y, math.cos(direction) * speed, math.sin(direction) * speed - burst["lift"],
                     random.uniform(*burst["seconds"]), random.uniform(*burst["size"]) * size_scale,
                     random.choice(colors), burst["drag"], burst["gravity"],
                     random.uniform(-burst["spin"], burst["spin"]))


def break_rock(state, rock):
    """The rock (or meteor) breaks into spinning fragments of its colors; a meteor also throws embers."""
    x, y, radius = rock["x"], rock["y"], rock["radius"]
    if rock["meteor"]:
        spawn_burst(state, cfg.PARTICLE_DEBRIS, x, y, cfg.METEOR_DEBRIS, [cfg.COLOR_METEOR, cfg.COLOR_METEOR_DARK], radius)
        spawn_burst(state, cfg.PARTICLE_BLAST, x, y, cfg.METEOR_EMBERS, cfg.FIRE_COLORS)
    else:
        spawn_burst(state, cfg.PARTICLE_DEBRIS, x, y, cfg.ROCK_DEBRIS, [cfg.COLOR_ROCK, cfg.COLOR_ROCK_DARK], radius)


def explode_drone(state, drone):
    """A drone explodes: fire balls and metal fragments."""
    spawn_burst(state, cfg.PARTICLE_BLAST, drone["x"], drone["y"], cfg.DRONE_FIRE, cfg.FIRE_COLORS)
    spawn_burst(state, cfg.PARTICLE_DEBRIS, drone["x"], drone["y"], cfg.DRONE_DEBRIS, cfg.DRONE_DEBRIS_COLORS)


def explode_rover(state):
    """The rover explodes (last life lost): big fire balls, purple fragments and sparks."""
    x, y = state.rover_x, state.rover_y
    spawn_burst(state, cfg.PARTICLE_BLAST, x, y, cfg.ROVER_FIRE, cfg.FIRE_COLORS)
    light, dark = cfg.PLAYER_COLORS[state.player_color]
    spawn_burst(state, cfg.PARTICLE_DEBRIS, x, y, cfg.ROVER_DEBRIS, [light, dark] + cfg.ROVER_DEBRIS_COLORS[2:])
    spawn_burst(state, cfg.PARTICLE_SPARK, x, y, cfg.ROVER_SPARKS, cfg.ROVER_SPARK_COLORS)


def spawn_wheel_dust(state, dt):
    """Throw dust puffs from behind the rear wheels: DUST_PER_SECOND at ROVER_SPEED, more or less
    in proportion to the real speed, none below DUST_MIN_SPEED."""
    speed = math.hypot(state.rover_vx, state.rover_vy)
    if speed < cfg.DUST_MIN_SPEED:
        state.dust_to_spawn = 0
        return
    state.dust_to_spawn += cfg.DUST_PER_SECOND * speed / cfg.ROVER_SPEED * dt
    angle = math.radians(state.rover_heading)
    while state.dust_to_spawn >= 1:
        state.dust_to_spawn -= 1
        side = random.choice((-1, 1))
        x, y = rotate_point(state.rover_x, state.rover_y, -cfg.ROVER_ART_WHEEL_X - cfg.ROVER_ART_WHEEL_HALF_LENGTH,
                            side * cfg.ROVER_ART_WHEEL_Y, angle)
        vx = -state.rover_vx * cfg.DUST_BACK_SPEED_FRACTION + random.uniform(-cfg.DUST_SPREAD_SPEED, cfg.DUST_SPREAD_SPEED)
        vy = -state.rover_vy * cfg.DUST_BACK_SPEED_FRACTION + random.uniform(-cfg.DUST_SPREAD_SPEED, cfg.DUST_SPREAD_SPEED)
        add_particle(state, cfg.PARTICLE_DUST, x, y, vx, vy, random.uniform(*cfg.DUST_SECONDS), random.uniform(*cfg.DUST_SIZE),
                     random.choice(cfg.DUST_COLORS), cfg.DUST_DRAG)


def update_particles(state, dt):
    """Move, slow down, pull down and spin every particle, and remove the ones whose time is over."""
    for particle in state.particles:
        slowdown = max(0, 1 - particle["drag"] * dt)
        particle["vx"] *= slowdown
        particle["vy"] = particle["vy"] * slowdown + particle["gravity"] * dt
        particle["x"] += particle["vx"] * dt
        particle["y"] += particle["vy"] * dt
        particle["angle"] += particle["spin"] * dt
        particle["time_left"] -= dt
    state.particles = [particle for particle in state.particles if particle["time_left"] > 0]


def start_shake(state, intensity, duration):
    """Start a screen shake (a stronger one already running is not replaced by a weaker one)."""
    if intensity >= state.shake_intensity * state.shake_time_left / state.shake_duration:
        state.shake_intensity = intensity
        state.shake_duration = duration
        state.shake_time_left = duration


def start_hit_effects(state):
    """Feedback of a hit on the rover: hit-stop, white flash and screen shake. If it was the last life,
    the rover explodes and the shake is stronger."""
    state.hit_stop_time_left = cfg.HIT_STOP_DURATION
    state.rover_flash_time_left = cfg.ROVER_FLASH_DURATION
    if state.rover_destroyed:
        start_shake(state, cfg.DEATH_SHAKE_INTENSITY, cfg.DEATH_SHAKE_DURATION)
        explode_rover(state)
    else:
        start_shake(state, cfg.SCREEN_SHAKE_INTENSITY, cfg.SCREEN_SHAKE_DURATION)


def update_screen_effects(state, dt):
    """Count down the rover flash and the shake, and pick this frame's random shake offset.
    The offset shrinks quickly as the shake runs out (SCREEN_SHAKE_DAMPING)."""
    state.rover_flash_time_left = max(0, state.rover_flash_time_left - dt)
    state.shake_time_left = max(0, state.shake_time_left - dt)
    strength = state.shake_intensity * (state.shake_time_left / state.shake_duration) ** cfg.SCREEN_SHAKE_DAMPING
    state.shake_x = random.uniform(-strength, strength)
    state.shake_y = random.uniform(-strength, strength)


def update_hit_stop(state, dt):
    """Count down the hit-stop freeze."""
    state.hit_stop_time_left = max(0, state.hit_stop_time_left - dt)


def update_game_over_delay(state, dt):
    """After the rover exploded, wait GAME_OVER_DELAY seconds and then show the game over screen."""
    state.game_over_delay_left -= dt
    if state.game_over_delay_left <= 0:
        state.screen = cfg.GAME_OVER


def add_points(state, points):
    """Add points and update the high score."""
    state.score += points
    if state.score > state.high_score:
        state.high_score = state.score
        if not state.new_record_shown:
            state.new_record_shown = True
            add_floating_text(state, "NEW RECORD!", cfg.SCREEN_WIDTH / 2, cfg.SCREEN_HEIGHT / 2 - cfg.RECORD_MESSAGE_OFFSET_Y,
                              cfg.RECORD_MESSAGE_SECONDS, True, cfg.COLOR_RECORD)


def count_collected_sample(state):
    """Count one collected sample (normal or golden) and go up one level every SAMPLES_PER_LEVEL
    samples (with its bonus). Each sample adds one, so levels are never skipped.
    The new "LEVEL X" message replaces the old one. Every UPGRADE_EVERY_N_LEVELS levels an
    upgrade is earned (the UPGRADE screen opens at the end of the frame)."""
    state.samples_collected += 1
    if state.samples_collected >= state.level * cfg.SAMPLES_PER_LEVEL:
        state.level += 1
        state.level_message_time_left = cfg.LEVEL_MESSAGE_SECONDS
        add_points(state, cfg.LEVEL_BONUS_POINTS)
        if (state.level - 1) % cfg.UPGRADE_EVERY_N_LEVELS == 0:
            state.upgrades_pending += 1


def update_level_message(state, dt):
    """Count down the time the "LEVEL X" message is still shown."""
    state.level_message_time_left = max(0, state.level_message_time_left - dt)


def update_world_look(state, dt):
    """Advance the animation clock and move the sunset smoothly (at most SUNSET_CHANGE_SPEED per
    second) toward its target for the current level (0 at level 1, 1 at SUNSET_FULL_LEVEL)."""
    state.anim_time += dt
    target = min(1, (state.level - 1) / (cfg.SUNSET_FULL_LEVEL - 1))
    step = cfg.SUNSET_CHANGE_SPEED * dt
    state.sunset += max(-step, min(step, target - state.sunset))


def combo_timeout(state):
    """Seconds to collect the next sample and keep the combo (longer with the Focus upgrade)."""
    return cfg.COMBO_TIMEOUT + upgrade_level(state, cfg.UPGRADE_FOCUS) * cfg.FOCUS_SECONDS_PER_LEVEL


def update_combo(state, dt):
    """Count down the combo time. When it runs out, the multiplier goes back to 1."""
    if state.combo_time_left > 0:
        state.combo_time_left -= dt
        if state.combo_time_left <= 0:
            state.combo_time_left = 0
            state.combo = 1


def break_combo(state):
    """Lose the combo (after a hit)."""
    state.combo = 1
    state.combo_time_left = 0


# ---------------------------------------------------------------------------
# Near misses
# ---------------------------------------------------------------------------
def award_near_miss(state, obstacle):
    """Give the near-miss points once for this obstacle and show "CLOSE!" above the rover."""
    obstacle["near_miss"] = cfg.NEAR_MISS_DONE
    add_points(state, cfg.NEAR_MISS_POINTS)
    add_floating_text(state, "CLOSE!", state.rover_x, state.rover_y - cfg.NEAR_MISS_TEXT_OFFSET_Y,
                      cfg.NEAR_MISS_TEXT_SECONDS, False, cfg.COLOR_NEAR_MISS)


def update_near_misses(state):
    """A rock or drone that comes within NEAR_MISS_DISTANCE of the rover and then moves away
    without touching it gives NEAR_MISS_POINTS. Touching it (even with shield) cancels the bonus."""
    for rock in state.rocks:
        update_near_miss(state, rock, rock["radius"])
    for drone in state.drones:
        update_near_miss(state, drone, cfg.DRONE_RADIUS)


def update_near_miss(state, obstacle, radius):
    """Update the near-miss status of one obstacle with the given radius."""
    if obstacle["near_miss"] == cfg.NEAR_MISS_DONE:
        return
    if rover_touches(state, obstacle["x"], obstacle["y"], radius):
        obstacle["near_miss"] = cfg.NEAR_MISS_DONE
    elif rover_touches(state, obstacle["x"], obstacle["y"], radius + cfg.NEAR_MISS_DISTANCE):
        obstacle["near_miss"] = cfg.NEAR_MISS_CLOSE
    elif obstacle["near_miss"] == cfg.NEAR_MISS_CLOSE:
        award_near_miss(state, obstacle)


# ---------------------------------------------------------------------------
# Samples
# ---------------------------------------------------------------------------
def random_position_away_from_rover(state, radius):
    """Return a random (x, y) inside the playfield for a circle of the given radius (plus
    PLAYFIELD_SPAWN_MARGIN from the edges), at least SAMPLE_MIN_DISTANCE from the rover."""
    margin = radius + cfg.PLAYFIELD_SPAWN_MARGIN
    while True:
        x = random.randint(cfg.PLAYFIELD_RECT.left + margin, cfg.PLAYFIELD_RECT.right - margin)
        y = random.randint(cfg.PLAYFIELD_RECT.top + margin, cfg.PLAYFIELD_RECT.bottom - margin)
        distance = ((x - state.rover_x) ** 2 + (y - state.rover_y) ** 2) ** 0.5
        if distance >= cfg.SAMPLE_MIN_DISTANCE:
            return x, y


def spawn_sample(state):
    """Add a new sample at a random position, not too close to the rover.
    With GOLDEN_SAMPLE_CHANCE it is golden and only lasts GOLDEN_SAMPLE_LIFETIME seconds."""
    x, y = random_position_away_from_rover(state, cfg.SAMPLE_RADIUS)
    chance = cfg.GOLDEN_SAMPLE_CHANCE + upgrade_level(state, cfg.UPGRADE_SCANNER) * cfg.SCANNER_GOLDEN_CHANCE_PER_LEVEL
    golden = random.random() < chance
    state.samples.append({"x": x, "y": y, "golden": golden, "time_left": cfg.GOLDEN_SAMPLE_LIFETIME})


def update_samples(state, dt):
    """Spawn a sample every SAMPLE_SPAWN_INTERVAL seconds while there are fewer than
    SAMPLES_MAX_COUNT, and remove golden samples whose time is over."""
    for sample in state.samples:
        if sample["golden"]:
            sample["time_left"] -= dt
    state.samples = [s for s in state.samples if not s["golden"] or s["time_left"] > 0]

    if len(state.samples) < cfg.SAMPLES_MAX_COUNT:
        state.sample_spawn_timer -= dt
        if state.sample_spawn_timer <= 0:
            spawn_sample(state)
            state.sample_spawn_timer = cfg.SAMPLE_SPAWN_INTERVAL


def update_magnet(state, dt):
    """With the Magnet upgrade, samples inside its radius move toward the rover."""
    radius = upgrade_level(state, cfg.UPGRADE_MAGNET) * cfg.MAGNET_RADIUS_PER_LEVEL
    if radius == 0:
        return
    for sample in state.samples:
        dx = state.rover_x - sample["x"]
        dy = state.rover_y - sample["y"]
        distance = (dx * dx + dy * dy) ** 0.5
        if 0 < distance < radius:
            step = min(distance, cfg.MAGNET_PULL_SPEED * dt)  # never move past the rover
            sample["x"] += dx / distance * step
            sample["y"] += dy / distance * step


def check_sample_collection(state):
    """For every sample the rover touches: raise the combo (if it was still running), add the
    multiplied points (normal or golden) and remove the sample with sparks and a "+points" text."""
    for sample in list(state.samples):
        if rover_touches(state, sample["x"], sample["y"], cfg.SAMPLE_RADIUS):
            if state.combo_time_left > 0:
                state.combo = min(state.combo + 1, cfg.COMBO_MAX)
            state.combo_time_left = combo_timeout(state)
            points = (cfg.GOLDEN_SAMPLE_POINTS if sample["golden"] else cfg.SAMPLE_POINTS) * state.combo
            add_points(state, points)
            label = f"+{points} x{state.combo}" if state.combo > 1 else f"+{points}"
            if sample["golden"]:
                color, sparks, spark_colors = cfg.COLOR_GOLDEN_SAMPLE, cfg.GOLDEN_SPARKS, cfg.GOLDEN_SPARK_COLORS
            else:
                color, sparks, spark_colors = cfg.COLOR_SAMPLE, cfg.SAMPLE_SPARKS, cfg.SAMPLE_SPARK_COLORS
            spawn_burst(state, cfg.PARTICLE_SPARK, sample["x"], sample["y"], sparks, spark_colors)
            add_floating_text(state, label, sample["x"], sample["y"] - cfg.SCORE_TEXT_OFFSET_Y, cfg.SCORE_TEXT_SECONDS,
                              False, color)
            state.samples.remove(sample)
            count_collected_sample(state)


# ---------------------------------------------------------------------------
# Rocks
# ---------------------------------------------------------------------------
def rock_speed(level):
    """Rock falling speed (pixels per second) for the given level (never above the maximum)."""
    return min(cfg.ROCK_SPEED_MAX, cfg.ROCK_SPEED + (level - 1) * cfg.ROCK_SPEED_PER_LEVEL)


def rock_spawn_interval(level):
    """Seconds between new rocks for the given level (never below the minimum)."""
    interval = cfg.ROCK_SPAWN_INTERVAL - (level - 1) * cfg.ROCK_SPAWN_INTERVAL_DECREASE_PER_LEVEL
    return max(cfg.ROCK_MIN_SPAWN_INTERVAL, interval)


def rocks_max_count(level):
    """How many rocks (falling + warned) may exist at the same time at the given level."""
    return min(cfg.ROCKS_MAX_COUNT, cfg.ROCKS_MAX_COUNT_START + (level - 1) * cfg.ROCKS_MAX_COUNT_PER_LEVEL)


def meteor_has_room(state, x, radius):
    """Return True if a meteor at x leaves at least METEOR_MIN_SPACING (edge to edge) to every
    warning and to every rock still in the top METEOR_SPACING_ZONE_HEIGHT pixels of the playfield."""
    zone_bottom = cfg.PLAYFIELD_RECT.top + cfg.METEOR_SPACING_ZONE_HEIGHT
    nearby = list(state.rock_warnings) + [rock for rock in state.rocks if rock["y"] < zone_bottom]
    for other in nearby:
        if abs(other["x"] - x) - other["radius"] - radius < cfg.METEOR_MIN_SPACING:
            return False
    return True


def meteor_position(state, radius):
    """Return a random x for a new meteor with enough room around it, or None if none was found."""
    for _ in range(cfg.METEOR_SPAWN_ATTEMPTS):
        x = random.randint(cfg.PLAYFIELD_RECT.left + radius, cfg.PLAYFIELD_RECT.right - radius)
        if meteor_has_room(state, x, radius):
            return x
    return None


def update_rock_warnings(state, dt):
    """Create a warning (random size and x) every spawn interval, unless there are already too many
    rocks. When a warning's time is over, its rock enters from the top at the same x and size.
    During a meteor shower only small, fast meteors appear (longer warning, never too close to each
    other); during a breather rocks appear less often."""
    meteor_shower = event_is_active(state, cfg.EVENT_METEOR_SHOWER)
    if meteor_shower:
        interval, max_count = cfg.METEOR_SPAWN_INTERVAL / difficulty_multiplier(state.difficulty), cfg.METEORS_MAX_COUNT
        radius_min, radius_max, speed_multiplier = cfg.METEOR_RADIUS_MIN, cfg.METEOR_RADIUS_MAX, cfg.METEOR_SPEED_MULTIPLIER
        warning_time = cfg.METEOR_WARNING_TIME
    else:
        interval = rock_spawn_interval(state.level) / difficulty_multiplier(state.difficulty)
        max_count = rocks_max_count(state.level)
        radius_min, radius_max, speed_multiplier = cfg.ROCK_RADIUS_MIN, cfg.ROCK_RADIUS_MAX, 1
        warning_time = cfg.ROCK_WARNING_TIME
        if state.event_phase == cfg.EVENT_PHASE_BREATHER:
            interval *= cfg.BREATHER_ROCK_INTERVAL_MULTIPLIER

    state.rock_spawn_timer -= dt
    room_for_rock = len(state.rocks) + len(state.rock_warnings) < max_count
    if state.rock_spawn_timer <= 0 and room_for_rock:
        state.rock_spawn_timer = interval
        radius = random.randint(radius_min, radius_max)
        if meteor_shower:
            x = meteor_position(state, radius)
        else:
            x = random.randint(cfg.PLAYFIELD_RECT.left + radius, cfg.PLAYFIELD_RECT.right - radius)
        if x is not None:
            speed_factor = random.uniform(1 - cfg.ROCK_SPEED_VARIATION, 1 + cfg.ROCK_SPEED_VARIATION) * speed_multiplier
            state.rock_warnings.append({"x": x, "radius": radius, "speed_factor": speed_factor,
                                        "time_left": warning_time, "meteor": meteor_shower})

    waiting = []
    for warning in state.rock_warnings:
        warning["time_left"] -= dt
        if warning["time_left"] > 0:
            waiting.append(warning)
        else:
            state.rocks.append({"x": warning["x"], "y": cfg.PLAYFIELD_RECT.top - warning["radius"],
                                "radius": warning["radius"], "speed_factor": warning["speed_factor"],
                                "near_miss": cfg.NEAR_MISS_FAR, "meteor": warning["meteor"]})
    state.rock_warnings = waiting


def update_rocks(state, dt):
    """Handle rock warnings, move the rocks down and remove those that leave the playfield."""
    update_rock_warnings(state, dt)

    speed = rock_speed(state.level) * difficulty_multiplier(state.difficulty)
    for rock in state.rocks:
        rock["y"] += speed * rock["speed_factor"] * dt
    in_playfield = []
    for rock in state.rocks:
        if rock["y"] - rock["radius"] < cfg.PLAYFIELD_RECT.bottom:
            in_playfield.append(rock)
        elif rock["near_miss"] == cfg.NEAR_MISS_CLOSE:
            award_near_miss(state, rock)  # it left the playfield right after passing next to the rover
    state.rocks = in_playfield


# ---------------------------------------------------------------------------
# Drones
# ---------------------------------------------------------------------------
def drone_speed(level):
    """Drone speed (pixels per second) for the given level (never above the maximum)."""
    return min(cfg.DRONE_SPEED_MAX, cfg.DRONE_SPEED + (level - cfg.DRONE_START_LEVEL) * cfg.DRONE_SPEED_PER_LEVEL)


def drones_max_count(level):
    """How many drones may exist at the same time at the given level (one more every few levels)."""
    extra = (level - cfg.DRONE_START_LEVEL) // cfg.DRONE_LEVELS_PER_EXTRA_DRONE
    return min(cfg.DRONE_MAX_COUNT, cfg.DRONES_MAX_COUNT_START + extra)


def spawn_drone(state):
    """Place a new drone just outside a random point on one of the four playfield edges."""
    field_rect = cfg.PLAYFIELD_RECT
    edge = random.choice(("top", "bottom", "left", "right"))
    if edge == "top":
        x, y = random.randint(field_rect.left, field_rect.right), field_rect.top - cfg.DRONE_RADIUS
    elif edge == "bottom":
        x, y = random.randint(field_rect.left, field_rect.right), field_rect.bottom + cfg.DRONE_RADIUS
    elif edge == "left":
        x, y = field_rect.left - cfg.DRONE_RADIUS, random.randint(field_rect.top, field_rect.bottom)
    else:
        x, y = field_rect.right + cfg.DRONE_RADIUS, random.randint(field_rect.top, field_rect.bottom)
    speed_factor = random.uniform(1 - cfg.DRONE_SPEED_VARIATION, 1 + cfg.DRONE_SPEED_VARIATION)
    state.drones.append({"x": x, "y": y, "speed_factor": speed_factor, "near_miss": cfg.NEAR_MISS_FAR})


def drone_direction(state, drone):
    """Return the drone's move direction: toward the rover plus a push away from nearby drones.
    Closer drones push harder. The result is a unit vector, or (0, 0) if both cancel out."""
    dx = state.rover_x - drone["x"]
    dy = state.rover_y - drone["y"]
    distance = (dx * dx + dy * dy) ** 0.5
    if distance == 0:
        return 0, 0
    dir_x = dx / distance
    dir_y = dy / distance

    for other in state.drones:
        if other is drone:
            continue
        away_x = drone["x"] - other["x"]
        away_y = drone["y"] - other["y"]
        gap = (away_x * away_x + away_y * away_y) ** 0.5
        if 0 < gap < cfg.DRONE_SEPARATION_DISTANCE:
            push = cfg.DRONE_SEPARATION_STRENGTH * (1 - gap / cfg.DRONE_SEPARATION_DISTANCE)
            dir_x += away_x / gap * push
            dir_y += away_y / gap * push

    length = (dir_x * dir_x + dir_y * dir_y) ** 0.5
    if length == 0:
        return 0, 0
    return dir_x / length, dir_y / length


def nearest_edge_direction(x, y):
    """Unit direction (dx, dy) from (x, y) toward the closest playfield edge."""
    distances = {(-1, 0): x - cfg.PLAYFIELD_RECT.left, (1, 0): cfg.PLAYFIELD_RECT.right - x,
                 (0, -1): y - cfg.PLAYFIELD_RECT.top, (0, 1): cfg.PLAYFIELD_RECT.bottom - y}
    return min(distances, key=distances.get)


def retreat_drones(state, dt):
    """Move every drone straight to its closest playfield edge and remove it once it is fully outside."""
    remaining = []
    for drone in state.drones:
        dir_x, dir_y = nearest_edge_direction(drone["x"], drone["y"])
        drone["x"] += dir_x * cfg.DRONE_RETREAT_SPEED * dt
        drone["y"] += dir_y * cfg.DRONE_RETREAT_SPEED * dt
        off_screen = (drone["x"] < cfg.PLAYFIELD_RECT.left - cfg.DRONE_RADIUS
                      or drone["x"] > cfg.PLAYFIELD_RECT.right + cfg.DRONE_RADIUS
                      or drone["y"] < cfg.PLAYFIELD_RECT.top - cfg.DRONE_RADIUS
                      or drone["y"] > cfg.PLAYFIELD_RECT.bottom + cfg.DRONE_RADIUS)
        if not off_screen:
            remaining.append(drone)
        elif drone["near_miss"] == cfg.NEAR_MISS_CLOSE:
            award_near_miss(state, drone)  # it left right after passing next to the rover
    state.drones = remaining


def update_drones(state, dt):
    """From DRONE_START_LEVEL on, spawn drones and move each one toward the rover, keeping apart from each other.
    During an event and its breather, drones retreat instead and no new ones appear."""
    if state.level < cfg.DRONE_START_LEVEL:
        return
    if state.event_phase in (cfg.EVENT_PHASE_ACTIVE, cfg.EVENT_PHASE_BREATHER):
        retreat_drones(state, dt)
        return

    state.drone_spawn_timer -= dt
    if state.drone_spawn_timer <= 0 and len(state.drones) < drones_max_count(state.level):
        spawn_drone(state)
        state.drone_spawn_timer = cfg.DRONE_SPAWN_INTERVAL / difficulty_multiplier(state.difficulty)

    # Compute every direction first, so the result does not depend on the order the drones move in
    directions = [drone_direction(state, drone) for drone in state.drones]
    speed = drone_speed(state.level) * difficulty_multiplier(state.difficulty)
    for drone, (dir_x, dir_y) in zip(state.drones, directions):
        drone["x"] += dir_x * speed * drone["speed_factor"] * dt
        drone["y"] += dir_y * speed * drone["speed_factor"] * dt


# ---------------------------------------------------------------------------
# Power-ups
# ---------------------------------------------------------------------------
def update_powerups(state, dt):
    """Count down active power-ups, spawn a new one from time to time and pick it up on contact."""
    for kind in list(state.active_powerups):
        state.active_powerups[kind] -= dt
        if state.active_powerups[kind] <= 0:
            del state.active_powerups[kind]

    if state.powerup_kind == "":
        state.powerup_spawn_timer -= dt
        if state.powerup_spawn_timer <= 0:
            state.powerup_kind = random.choice((cfg.POWERUP_SHIELD, cfg.POWERUP_TURBO))
            state.powerup_x, state.powerup_y = random_position_away_from_rover(state, cfg.POWERUP_RADIUS)
            state.powerup_spawn_timer = cfg.POWERUP_SPAWN_INTERVAL
    elif rover_touches(state, state.powerup_x, state.powerup_y, cfg.POWERUP_RADIUS):
        light, dark, _ = cfg.POWERUP_ART[state.powerup_kind]
        spawn_burst(state, cfg.PARTICLE_SPARK, state.powerup_x, state.powerup_y, cfg.POWERUP_SPARKS,
                    [light, dark, cfg.COLOR_TOKEN_ICON])
        activate_powerup(state, state.powerup_kind)
        state.powerup_kind = ""


# ---------------------------------------------------------------------------
# Special events
# ---------------------------------------------------------------------------
def random_event_interval():
    """Random wait (seconds) before the next event's warning."""
    return random.uniform(cfg.EVENT_MIN_INTERVAL, cfg.EVENT_MAX_INTERVAL)


def event_is_active(state, kind):
    """Return True if the given event is happening right now (not just warned)."""
    return state.event_phase == cfg.EVENT_PHASE_ACTIVE and state.event_kind == kind


def start_event(state):
    """Start the warned event. A storm picks a random wind direction. A meteor shower cancels
    the pending normal rock warnings, so only meteors appear (rocks already falling go on)."""
    state.event_phase = cfg.EVENT_PHASE_ACTIVE
    if state.event_kind == cfg.EVENT_STORM:
        state.event_time_left = cfg.STORM_DURATION
        angle = random.uniform(0, 2 * math.pi)
        state.wind_x = math.cos(angle) * cfg.STORM_WIND_FORCE
        state.wind_y = math.sin(angle) * cfg.STORM_WIND_FORCE
    else:
        state.event_time_left = cfg.METEOR_SHOWER_DURATION
        state.rock_warnings = []
        state.rock_spawn_timer = 0  # the first meteor warning appears right away


def update_events(state, dt):
    """From EVENT_START_LEVEL on, run the event cycle (only one event at a time):
    wait a random interval -> warning (EVENT_WARNING_TIME) -> event -> breather -> wait again."""
    if state.event_phase == cfg.EVENT_PHASE_IDLE:
        if state.level < cfg.EVENT_START_LEVEL:
            return
        state.event_timer -= dt
        if state.event_timer <= 0:
            state.event_kind = random.choice(list(cfg.EVENT_NAMES))
            state.event_phase = cfg.EVENT_PHASE_WARNING
            state.event_time_left = cfg.EVENT_WARNING_TIME
        return

    state.event_time_left -= dt
    if state.event_time_left > 0:
        return
    if state.event_phase == cfg.EVENT_PHASE_WARNING:
        start_event(state)
    elif state.event_phase == cfg.EVENT_PHASE_ACTIVE:
        state.event_phase = cfg.EVENT_PHASE_BREATHER
        state.event_kind = ""
        state.event_time_left = cfg.BREATHER_DURATION
        state.wind_x = 0
        state.wind_y = 0
    else:  # breather over
        state.event_phase = cfg.EVENT_PHASE_IDLE
        state.event_timer = random_event_interval()


# ---------------------------------------------------------------------------
# Collisions and lives
# ---------------------------------------------------------------------------
def lose_life(state):
    """Take one life, break the combo and start invulnerability. With 0 lives the rover is destroyed
    (the high score is saved if it was beaten) and the game over screen comes after GAME_OVER_DELAY."""
    state.lives -= 1
    state.invulnerable_time = cfg.INVULNERABILITY_SECONDS
    break_combo(state)
    if state.lives <= 0:
        state.rover_destroyed = True
        state.game_over_delay_left = cfg.GAME_OVER_DELAY
        if state.high_score > state.record_at_start:
            save_high_score(state.high_score)


def check_collisions(state, dt):
    """If a rock or a drone touches the rover (and it is not invulnerable), it breaks or explodes.
    Without shield a life is lost and the hit effects start; with shield the rover takes no damage."""
    if state.invulnerable_time > 0:
        state.invulnerable_time = max(0, state.invulnerable_time - dt)
        return
    shielded = cfg.POWERUP_SHIELD in state.active_powerups

    for rock in list(state.rocks):
        if rover_touches(state, rock["x"], rock["y"], rock["radius"]):
            state.rocks.remove(rock)
            break_rock(state, rock)
            if not shielded:
                lose_life(state)
                start_hit_effects(state)
                return
    for drone in list(state.drones):
        if rover_touches(state, drone["x"], drone["y"], cfg.DRONE_RADIUS):
            state.drones.remove(drone)
            explode_drone(state, drone)
            if not shielded:
                lose_life(state)
                start_hit_effects(state)
                return


# ---------------------------------------------------------------------------
# Upgrades
# ---------------------------------------------------------------------------
def upgrade_level(state, upgrade_id):
    """Current level of an upgrade (0 if it was never chosen)."""
    return state.upgrades.get(upgrade_id, 0)


def available_upgrades(state):
    """Upgrades that can still be chosen: not at their max level (Repair also needs lives below MAX_LIVES)."""
    available = []
    for upgrade_id, info in cfg.UPGRADES.items():
        if upgrade_level(state, upgrade_id) >= info["max_level"]:
            continue
        if upgrade_id == cfg.UPGRADE_REPAIR and state.lives >= cfg.MAX_LIVES:
            continue
        available.append(upgrade_id)
    return available


def open_upgrade_screen(state):
    """If an upgrade is pending, freeze the game on the UPGRADE screen with up to
    UPGRADE_CHOICES_COUNT different random upgrades. With nothing left to offer, it is skipped."""
    while state.upgrades_pending > 0 and state.screen == cfg.PLAYING:
        state.upgrades_pending -= 1
        available = available_upgrades(state)
        if available:
            state.upgrade_choices = random.sample(available, min(cfg.UPGRADE_CHOICES_COUNT, len(available)))
            state.screen = cfg.UPGRADE


# ---------------------------------------------------------------------------
# Discrete actions (driven by the ROS commands)
# ---------------------------------------------------------------------------
def reset_game(state):
    """Reset every field of the game state to its default and start playing. The high score and the
    player settings (difficulty and rover color) are kept."""
    fresh = GameState(screen=cfg.PLAYING, high_score=state.high_score, record_at_start=state.high_score,
                      difficulty=state.difficulty, player_color=state.player_color)
    for f in fields(GameState):
        setattr(state, f.name, getattr(fresh, f.name))
    spawn_sample(state)


def toggle_pause(state):
    """Switch between PLAYING and PAUSED."""
    if state.screen == cfg.PLAYING:
        state.screen = cfg.PAUSED
    elif state.screen == cfg.PAUSED:
        state.screen = cfg.PLAYING


def powerup_duration(state):
    """Seconds a power-up lasts (POWERUP_DURATION_SECONDS, longer with the Batteries upgrade)."""
    return cfg.POWERUP_DURATION_SECONDS + upgrade_level(state, cfg.UPGRADE_BATTERIES) * cfg.BATTERIES_SECONDS_PER_LEVEL


def activate_powerup(state, kind):
    """Activate a power-up (POWERUP_SHIELD or POWERUP_TURBO) for powerup_duration() seconds."""
    state.active_powerups[kind] = powerup_duration(state)


def select_upgrade(state, upgrade_id):
    """Apply one of the offered upgrades (it raises its level by one; Repair also gives a life).
    Then show the next pending upgrade screen, or go back to playing.
    Returns False (and does nothing) if that upgrade is not being offered right now."""
    if state.screen != cfg.UPGRADE or upgrade_id not in state.upgrade_choices:
        return False
    state.upgrades[upgrade_id] = upgrade_level(state, upgrade_id) + 1
    if upgrade_id == cfg.UPGRADE_REPAIR:
        state.lives = min(cfg.MAX_LIVES, state.lives + 1)
    state.upgrade_choices = []
    state.screen = cfg.PLAYING
    open_upgrade_screen(state)
    return True



# ---------------------------------------------------------------------------
# Geometry
# ---------------------------------------------------------------------------
def rotate_point(cx, cy, local_x, local_y, angle):
    """Screen position of a point given in an object's own frame (x forward, y to its right),
    for an object centered at (cx, cy) and turned by angle (radians)."""
    cos_a, sin_a = math.cos(angle), math.sin(angle)
    return cx + local_x * cos_a - local_y * sin_a, cy + local_x * sin_a + local_y * cos_a
