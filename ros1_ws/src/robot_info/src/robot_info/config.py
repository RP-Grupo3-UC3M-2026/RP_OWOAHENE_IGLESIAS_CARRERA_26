"""Every constant of the Mars Rover game (formerly the top of game.py).

Pure Python (no pygame, no ROS), so the game logic can be imported and tested anywhere.
Only UPPERCASE constants live here: no game state.
"""

import collections
import math


class Box(collections.namedtuple("Box", "left top width height")):
    """Immutable axis-aligned rectangle (a 4-tuple, so pygame.Rect(box) and set_clip(box) accept it)."""

    __slots__ = ()

    @property
    def right(self):
        return self.left + self.width

    @property
    def bottom(self):
        return self.top + self.height

    @property
    def centerx(self):
        return self.left + self.width // 2

    @property
    def centery(self):
        return self.top + self.height // 2


# ---------------------------------------------------------------------------
# ---------------------------------------------------------------------------
# Configuration constants
# ---------------------------------------------------------------------------
SCREEN_WIDTH = 800
SCREEN_HEIGHT = 600
FPS = 60
MAX_DT = 0.05  # longest time step (seconds) allowed in one frame
MS_PER_SECOND = 1000
WINDOW_TITLE = "Mars Rover"

STARTING_LIVES = 3

# Playfield: the terrain "diorama" inside the window. Every limit, spawn and exit uses PLAYFIELD_RECT.
PLAYFIELD_MARGIN_TOP = 64  # bigger than the others: room for the HUD
PLAYFIELD_MARGIN_SIDE = 16
PLAYFIELD_MARGIN_BOTTOM = 28  # room for the terrain's bottom thickness
PLAYFIELD_RECT = Box(PLAYFIELD_MARGIN_SIDE, PLAYFIELD_MARGIN_TOP,
                     SCREEN_WIDTH - 2 * PLAYFIELD_MARGIN_SIDE,
                     SCREEN_HEIGHT - PLAYFIELD_MARGIN_TOP - PLAYFIELD_MARGIN_BOTTOM)
PLAYFIELD_CORNER_RADIUS = 26
PLAYFIELD_EDGE_THICKNESS = 14  # height of the "cliff" under the terrain's bottom border
PLAYFIELD_SPAWN_MARGIN = 10  # extra gap from the edges for samples and power-ups (keeps them off the round corners)

# Rover
ROVER_WIDTH = 40
ROVER_HEIGHT = 30
ROVER_SPEED = 300  # pixels per second
ROVER_ACCELERATION = 2400  # pixels per second^2 while a key is pressed (top speed in ~0.13 s)
ROVER_FRICTION = 1800  # pixels per second^2 of braking when no key is pressed (stops in ~0.17 s)
ROVER_HITBOX_RADIUS = 13  # slightly smaller than the drawing, so near misses are forgiven
ROVER_TURN_SPEED = 540  # degrees per second the drawing turns toward the direction of its velocity
ROVER_TURN_MIN_SPEED = 30  # below this speed (pixels per second) the rover keeps its heading
ROVER_START_HEADING = -90  # degrees (0 = right, -90 = up)

# Samples
SAMPLE_RADIUS = 10
SAMPLE_POINTS = 10
SAMPLE_MIN_DISTANCE = 80  # minimum distance from the rover when a sample or power-up appears
SAMPLES_MAX_COUNT = 3  # maximum samples on screen at the same time
SAMPLE_SPAWN_INTERVAL = 1.5  # seconds between new samples while there are fewer than the maximum

# Golden samples
GOLDEN_SAMPLE_CHANCE = 0.15  # probability that a new sample is golden
GOLDEN_SAMPLE_POINTS = 50  # also multiplied by the combo
GOLDEN_SAMPLE_LIFETIME = 5.0  # seconds before a golden sample disappears
GOLDEN_SAMPLE_BLINK_TIME = 1.5  # the golden sample blinks during its last N seconds
GOLDEN_SAMPLE_BLINK_INTERVAL = 0.1  # it toggles visible/hidden every N seconds

# Rocks
ROCK_RADIUS_MIN = 10
ROCK_RADIUS_MAX = 24
ROCK_SPEED_VARIATION = 0.15  # each rock gets a random speed factor in 1 +/- this value
ROCK_WARNING_TIME = 0.6  # seconds the warning mark is shown at the top before its rock enters
ROCK_WARNING_HEIGHT = 12  # height (pixels) of the warning triangle at the top edge

# Difficulty curve (level = samples collected; each value grows per level up to its limit)
SAMPLES_PER_LEVEL = 5  # samples collected per level (a golden sample counts as one)
LEVEL_BONUS_POINTS = 25  # points added on each level up
LEVEL_MESSAGE_SECONDS = 1.5  # how long "LEVEL X" stays in the center
ROCK_SPEED = 240  # rock speed at level 1 (pixels per second)
ROCK_SPEED_PER_LEVEL = 20  # extra rock speed (pixels per second) per level
ROCK_SPEED_MAX = 420  # rocks never fall faster than this (pixels per second)
ROCK_SPAWN_INTERVAL = 0.75  # seconds between new rocks at level 1
ROCK_SPAWN_INTERVAL_DECREASE_PER_LEVEL = 0.04  # fewer seconds between rocks per level
ROCK_MIN_SPAWN_INTERVAL = 0.35  # rocks never appear more often than this (seconds)
ROCKS_MAX_COUNT_START = 5  # rocks (falling + warned) allowed at the same time at level 1
ROCKS_MAX_COUNT_PER_LEVEL = 1  # extra simultaneous rocks per level
ROCKS_MAX_COUNT = 7  # never more simultaneous rocks than this
DRONE_START_LEVEL = 3  # drones appear from this level on
DRONE_SPEED = 90  # drone speed at DRONE_START_LEVEL (pixels per second)
DRONE_SPEED_PER_LEVEL = 10  # extra drone speed (pixels per second) per level above DRONE_START_LEVEL
DRONE_SPEED_MAX = 160  # drones never move faster than this (pixels per second)
DRONES_MAX_COUNT_START = 1  # drones allowed at the same time at DRONE_START_LEVEL
DRONE_LEVELS_PER_EXTRA_DRONE = 2  # one more simultaneous drone every N levels
DRONE_MAX_COUNT = 3  # never more simultaneous drones than this

# Combo
COMBO_TIMEOUT = 3.0  # seconds after a sample to collect the next one and raise the multiplier
COMBO_MAX = 5  # highest multiplier

# Near misses
NEAR_MISS_DISTANCE = 25  # gap (pixels) between hitboxes that counts as a near miss
NEAR_MISS_POINTS = 5
NEAR_MISS_TEXT_SECONDS = 0.8
NEAR_MISS_TEXT_OFFSET_Y = 30  # "CLOSE!" appears this many pixels above the rover
# Near-miss status stored in every rock and drone
NEAR_MISS_FAR = "far"
NEAR_MISS_CLOSE = "close"
NEAR_MISS_DONE = "done"  # already awarded, or it touched the rover

# High score
HIGH_SCORE_FILE = "mars_rover_highscore.txt"  # stored in the ROS home folder
HIGH_SCORE_DIR_ENV = "ROS_HOME"  # environment variable with the ROS home folder
HIGH_SCORE_DEFAULT_DIR = "~/.ros"  # ROS home folder when ROS_HOME is not set
RECORD_MESSAGE_SECONDS = 2.0
RECORD_MESSAGE_OFFSET_Y = 80  # "NEW RECORD!" appears this many pixels above the center

# Floating texts
FLOATING_TEXT_RISE_SPEED = 40  # pixels per second

# Drones (chase the rover)
DRONE_RADIUS = 14
DRONE_SPAWN_INTERVAL = 5  # seconds between new drones
DRONE_SPEED_VARIATION = 0.15  # each drone gets a random speed factor in 1 +/- this value
DRONE_SEPARATION_DISTANCE = 60  # drones closer than this push away from each other
DRONE_SEPARATION_STRENGTH = 1.5  # weight of the push-away direction compared to the chase direction

# Power-ups
POWERUP_SHIELD = "shield"
POWERUP_TURBO = "turbo"
POWERUP_RADIUS = 12
POWERUP_SPAWN_INTERVAL = 8  # seconds without a power-up on screen before a new one appears
POWERUP_DURATION_SECONDS = 5
TURBO_SPEED_MULTIPLIER = 1.5
SHIELD_RING_RADIUS = 32  # circle drawn around the rover while the shield is active
SHIELD_RING_WIDTH = 3

# Upgrades (chosen when leveling up; they stack and are lost on restart)
UPGRADE_EVERY_N_LEVELS = 1  # an upgrade is offered every N levels
UPGRADE_CHOICES_COUNT = 3  # how many different upgrades are offered at once
UPGRADE_KEY_LABELS = ["1", "2", "3"]  # control pad key that picks each offered upgrade, in order
UPGRADE_ENGINES = "engines"
UPGRADE_MAGNET = "magnet"
UPGRADE_REPAIR = "repair"
UPGRADE_BATTERIES = "batteries"
UPGRADE_FOCUS = "focus"
UPGRADE_SCANNER = "scanner"
# id -> name shown on the upgrade screen, description and highest level
UPGRADES = {
    UPGRADE_ENGINES: {"name": "Engines", "description": "+rover speed", "max_level": 3},
    UPGRADE_MAGNET: {"name": "Magnet", "description": "pulls nearby samples", "max_level": 3},
    UPGRADE_REPAIR: {"name": "Repair", "description": "+1 life", "max_level": 3},
    UPGRADE_BATTERIES: {"name": "Batteries", "description": "longer power-ups", "max_level": 3},
    UPGRADE_FOCUS: {"name": "Focus", "description": "more time to keep the combo", "max_level": 3},
    UPGRADE_SCANNER: {"name": "Scanner", "description": "more golden samples", "max_level": 3},
}
ENGINES_SPEED_PER_LEVEL = 30  # extra rover speed (pixels per second) per Engines level
MAGNET_RADIUS_PER_LEVEL = 60  # attraction radius (pixels) per Magnet level
MAGNET_PULL_SPEED = 250  # speed (pixels per second) of samples pulled by the magnet
MAX_LIVES = 5  # Repair never raises the lives above this
BATTERIES_SECONDS_PER_LEVEL = 2  # extra power-up seconds per Batteries level
FOCUS_SECONDS_PER_LEVEL = 1  # extra combo seconds per Focus level
SCANNER_GOLDEN_CHANCE_PER_LEVEL = 0.08  # extra golden sample probability per Scanner level

# Special events (one at a time: warning -> active -> breather -> wait for the next one)
EVENT_START_LEVEL = 4  # events happen from this level on
EVENT_MIN_INTERVAL = 25  # shortest wait (seconds) before the next event's warning
EVENT_MAX_INTERVAL = 40  # longest wait (seconds) before the next event's warning
EVENT_WARNING_TIME = 3.0  # seconds the warning is shown before the event starts
EVENT_WARNING_Y = 132  # height of the center of the warning band
EVENT_STORM = "storm"
EVENT_METEOR_SHOWER = "meteor_shower"
EVENT_NAMES = {EVENT_STORM: "DUST STORM", EVENT_METEOR_SHOWER: "METEOR SHOWER"}  # shown in the warning
# Event phases
EVENT_PHASE_IDLE = "idle"  # waiting for the next event
EVENT_PHASE_WARNING = "warning"
EVENT_PHASE_ACTIVE = "active"
EVENT_PHASE_BREATHER = "breather"
STORM_DURATION = 10  # seconds
STORM_VISIBILITY_RADIUS = 150  # clear circle (pixels) around the rover during the storm
STORM_DUST_ALPHA = 210  # opacity of the dust layer (0 = invisible, 255 = solid)
STORM_WIND_FORCE = 40  # wind drift (pixels per second) on the rover; 0 means no wind
METEOR_SHOWER_DURATION = 8  # seconds
METEOR_SPAWN_INTERVAL = 0.22  # seconds between new meteors (they replace normal rocks during the shower)
METEORS_MAX_COUNT = 10  # meteors (falling + warned) allowed at the same time
METEOR_RADIUS_MIN = 5
METEOR_RADIUS_MAX = 9
METEOR_SPEED_MULTIPLIER = 1.6  # meteors fall this many times faster than normal rocks
METEOR_WARNING_TIME = 0.9  # seconds the warning mark is shown before its meteor enters
METEOR_MIN_SPACING = 60  # minimum horizontal gap (pixels, edge to edge) between a new meteor and nearby ones
METEOR_SPACING_ZONE_HEIGHT = 200  # only rocks in this top band (plus all warnings) are checked for spacing
METEOR_SPAWN_ATTEMPTS = 10  # random positions tried for a meteor; if none has room, it is skipped
DRONE_RETREAT_SPEED = 200  # speed (pixels per second) of drones leaving the screen during an event
BREATHER_DURATION = 6  # seconds of calm after an event
BREATHER_ROCK_INTERVAL_MULTIPLIER = 2.0  # rocks appear this many times less often during the breather

# Invulnerability after a hit
INVULNERABILITY_SECONDS = 2
BLINK_INTERVAL_SECONDS = 0.1  # the rover toggles visible/hidden every N seconds

# Cartoon style (light always comes from the top-left)
OUTLINE_WIDTH = 3  # thick dark outline around every object
OUTLINE_COLOR = (28, 14, 52)  # very dark indigo
DETAIL_OUTLINE_WIDTH = 2  # thinner outline for small details (icons, panels, pebbles)
SHADE_FRACTION = 0.25  # thickness of the dark tone (bottom-right side) as a fraction of the object size
HIGHLIGHT_SIZE = 0.5  # width of the small light shine as a fraction of the object size
HIGHLIGHT_POSITION = 0.42  # distance of the shine from the center (toward the top-left), as a fraction of the size
SHADOW_COLOR = (40, 12, 60, 95)  # (R, G, B, alpha) ellipse under every object
SHADOW_OFFSET_X = 4  # shadows fall toward the bottom-right
SHADOW_OFFSET_Y = 7
SHADOW_SQUASH = 0.5  # shadow height / width
FLYING_SHADOW_LIFT = 10  # extra shadow offset (pixels) for things in the air (drones, meteors)

# Palette (R, G, B): warm saturated Mars tones with purple/indigo shadows and neon accents
COLOR_BACKGROUND = (48, 26, 92)  # indigo-purple behind the terrain
COLOR_BACKGROUND_DOT = (60, 34, 110)  # subtle dot pattern on the background
COLOR_TERRAIN = (250, 160, 100)  # peach-orange ground
COLOR_TERRAIN_LIGHT = (255, 208, 152)  # cream (lit dune crests, crater rims)
COLOR_TERRAIN_SHADOW = (226, 114, 86)  # rust (dune shadows, crater bowls)
COLOR_TERRAIN_DEEP = (182, 74, 98)  # purple-red (deepest shadows)
COLOR_TERRAIN_EDGE = (204, 80, 64)  # rust-red "cliff" under the bottom border
COLOR_TERRAIN_EDGE_DARK = (142, 46, 84)  # purple strata on the cliff
COLOR_PEBBLE = (240, 132, 92)
COLOR_PEBBLE_DARK = (204, 88, 82)
COLOR_HIGHLIGHT = (255, 250, 232)  # small light shine on objects
COLOR_TEXT = (255, 255, 255)
COLOR_TITLE = (230, 110, 60)
COLOR_ROVER = (186, 92, 255)  # light, very saturated purple (body, lit side)
COLOR_ROVER_DARK = (122, 46, 214)
COLOR_ROVER_STRIPE = (255, 236, 190)  # cream
COLOR_ROVER_STRIPE_DARK = (255, 168, 96)
COLOR_ROVER_ACCENT = (255, 140, 40)  # orange front stripe
COLOR_ROVER_PANEL = (78, 86, 214)
COLOR_ROVER_PANEL_DARK = (50, 50, 156)
COLOR_ROVER_PANEL_LINE = (140, 160, 255)
COLOR_ROVER_WHEEL = (100, 74, 146)
COLOR_ROVER_WHEEL_DARK = (62, 40, 98)
COLOR_ROVER_HEADLIGHT = (255, 238, 120)
COLOR_ROVER_LENS = (60, 230, 255)  # neon camera lens
COLOR_SAMPLE = (96, 244, 255)  # neon cyan
COLOR_SAMPLE_DARK = (20, 160, 228)
COLOR_SAMPLE_GLOW = (96, 244, 255, 60)  # (R, G, B, alpha)
COLOR_GOLDEN_SAMPLE = (255, 218, 60)
COLOR_GOLDEN_SAMPLE_DARK = (240, 136, 20)
COLOR_GOLDEN_SAMPLE_GLOW = (255, 218, 60, 70)  # (R, G, B, alpha)
COLOR_SPARKLE = (255, 252, 214)
COLOR_ROCK = (200, 106, 92)
COLOR_ROCK_DARK = (130, 58, 88)
COLOR_METEOR = (120, 74, 100)
COLOR_METEOR_DARK = (74, 40, 76)
COLOR_FIRE_OUTER = (255, 72, 44)
COLOR_FIRE_MID = (255, 152, 32)
COLOR_FIRE_INNER = (255, 238, 130)
COLOR_ROCK_WARNING = (255, 120, 40)
COLOR_DRONE = (178, 186, 236)
COLOR_DRONE_DARK = (104, 106, 172)
COLOR_DRONE_ROTOR = (92, 84, 140)
COLOR_DRONE_ROTOR_DARK = (60, 50, 100)
COLOR_DRONE_LIGHT = (255, 40, 64)
COLOR_DRONE_LIGHT_OFF = (110, 30, 56)
COLOR_DRONE_LIGHT_GLOW = (255, 40, 64, 80)  # (R, G, B, alpha)
COLOR_SHIELD = (80, 170, 255)
COLOR_SHIELD_DARK = (40, 92, 220)
COLOR_TURBO = (255, 214, 50)
COLOR_TURBO_DARK = (240, 136, 20)
COLOR_TOKEN_ICON = (255, 246, 222)  # cream ring and icon on power-up tokens
COLOR_COMBO = (255, 80, 200)
COLOR_NEAR_MISS = (255, 255, 255)
COLOR_LEVEL_MESSAGE = (255, 230, 120)
COLOR_RECORD = (80, 255, 140)
COLOR_STORM_DUST = (228, 142, 102)
STORM_PUFF_COLORS = [(255, 204, 156), (204, 100, 86), (162, 84, 124)]  # moving dust puffs
COLOR_EVENT_WARNING = (255, 120, 40)

# Terrain (drawn once on a surface at startup)
TERRAIN_SEED = 7  # same terrain every time
TERRAIN_BACKGROUND_DOT_SPACING = 24
TERRAIN_BACKGROUND_DOT_RADIUS = 2
TERRAIN_DUNE_COUNT = 7
TERRAIN_DUNE_LENGTH_MIN = 180
TERRAIN_DUNE_LENGTH_MAX = 380
TERRAIN_DUNE_THICKNESS_MIN = 10
TERRAIN_DUNE_THICKNESS_MAX = 22
TERRAIN_DUNE_AMPLITUDE = 9  # height of the dune waves (pixels)
TERRAIN_DUNE_WAVES = 1.5  # waves along one dune
TERRAIN_DUNE_STEPS = 24  # points per dune side
TERRAIN_DUNE_SHADOW_OFFSET = 4
TERRAIN_CRATER_COUNT = 6
TERRAIN_CRATER_RADIUS_MIN = 14
TERRAIN_CRATER_RADIUS_MAX = 34
TERRAIN_CRATER_SQUASH = 0.75  # crater height / width
TERRAIN_CRATER_RIM = 4  # width of the lit rim (pixels)
TERRAIN_PEBBLE_COUNT = 24
TERRAIN_PEBBLE_RADIUS_MIN = 3
TERRAIN_PEBBLE_RADIUS_MAX = 6
TERRAIN_PEBBLE_OUTLINE_WIDTH = 1  # pebbles are tiny, a thick outline would turn them into holes
TERRAIN_SPECK_COUNT = 160  # tiny dots that give the ground some grain

# Sunset: the terrain slowly turns bluish as the level goes up
SUNSET_TINT = (172, 156, 240)  # color the terrain is multiplied by at full sunset
SUNSET_FULL_LEVEL = 12  # level where the sunset is complete
SUNSET_CHANGE_SPEED = 0.15  # sunset fraction (0..1) that can change per second

# Object art (drawing only: collisions keep their own radius)
ROVER_ART_HALF_LENGTH = 22
ROVER_ART_HALF_WIDTH = 14
ROVER_ART_CORNER = 8
ROVER_ART_WHEEL_HALF_LENGTH = 9
ROVER_ART_WHEEL_HALF_WIDTH = 6
ROVER_ART_WHEEL_CORNER = 5
ROVER_ART_WHEEL_X = 13  # wheel centers, forward/back from the rover center
ROVER_ART_WHEEL_Y = 16  # wheel centers, to the sides of the rover center
ROVER_ART_TREAD_SPACING = 5
ROVER_ART_TREAD_LENGTH = 0.6  # tread lines cover this fraction of the wheel's half width
ROVER_ART_PANEL_X = -8  # solar panel center (negative = toward the back)
ROVER_ART_PANEL_HALF_LENGTH = 7
ROVER_ART_PANEL_HALF_WIDTH = 5.5
ROVER_ART_PANEL_CORNER = 3
ROVER_ART_STRIPE_Y = 10  # cream stripes along both sides
ROVER_ART_STRIPE_HALF_LENGTH = 14
ROVER_ART_STRIPE_HALF_WIDTH = 1.5
ROVER_ART_FRONT_STRIPE_X = 15  # orange stripe across the front
ROVER_ART_FRONT_STRIPE_HALF_WIDTH = 10
ROVER_ART_HEAD_X = 9  # camera head
ROVER_ART_HEAD_RADIUS = 5
ROVER_ART_LENS_OFFSET = 2  # camera lens, forward from the head center
ROVER_ART_LENS_RADIUS = 2
ROVER_ART_HEADLIGHT_X = 20
ROVER_ART_HEADLIGHT_Y = 8
ROVER_ART_HEADLIGHT_RADIUS = 3.5
ROVER_ART_SHADOW_WIDTH = 54
ROUNDED_CORNER_STEPS = 4  # points per rounded corner
SAMPLE_ART_SIZE = 10  # crystal size (its height is about 2.5 times this)
SAMPLE_PULSE_AMOUNT = 0.1  # crystals grow and shrink by this fraction
SAMPLE_PULSE_FREQUENCY = 1.2  # pulses per second
SAMPLE_GLOW_RADIUS = 22
GOLDEN_SAMPLE_ART_SCALE = 1.4  # golden crystals are this much bigger
GOLDEN_SPARKLE_COUNT = 3
GOLDEN_SPARKLE_DISTANCE = 26  # pixels from the crystal center
GOLDEN_SPARKLE_SIZE = 7
GOLDEN_SPARKLE_SPIN_SPEED = 90  # degrees per second
GOLDEN_SPARKLE_TWINKLE_FREQUENCY = 2.0  # twinkles per second
ROCK_ART_POINTS = 16  # points on a rock outline
ROCK_LUMPINESS = 0.08  # how far a rock's outline goes in and out (fraction of its radius)
ROCK_LUMPS = 3  # bumps around a rock
ROCK_SPOTS = [(0.3, 0.15, 0.2), (-0.25, 0.4, 0.13), (0.05, -0.35, 0.1)]  # dents: (x, y, radius) in rock radii
METEOR_TRAIL_LENGTH = 4.0  # fire trail length as a multiple of the meteor radius
METEOR_TRAIL_WIDTH = 1.3  # fire trail width as a multiple of the meteor radius
METEOR_FLICKER_FREQUENCY = 10  # flickers per second
METEOR_FLICKER_AMOUNT = 0.15  # the trail length changes by this fraction
METEOR_FIRE_LAYERS = [(COLOR_FIRE_OUTER, 1.0), (COLOR_FIRE_MID, 0.7), (COLOR_FIRE_INNER, 0.45)]  # (color, size)
FLAME_STEPS = 8  # points on the round end of a flame
DRONE_ROTOR_COUNT = 4
DRONE_ROTOR_DISTANCE = 17  # rotor centers, from the drone center
DRONE_ROTOR_RADIUS = 6
DRONE_ROTOR_SPIN_SPEED = 900  # degrees per second
DRONE_ARM_WIDTH = 4
DRONE_EYE_RADIUS = 5
DRONE_EYE_OFFSET = 5  # the eye moves this many pixels toward the rover
DRONE_EYE_GLOW_SCALE = 2.2  # glow radius as a multiple of the eye radius
DRONE_LIGHT_BLINK_INTERVAL = 0.25  # the red light toggles on/off every N seconds
POWERUP_ART_EXTRA = 3  # tokens are drawn this many pixels bigger than POWERUP_RADIUS
POWERUP_RING_SIZE = 0.75  # inner cream ring, as a fraction of the token radius
POWERUP_ICON_SIZE = 0.5  # icon size, as a fraction of the token radius
POWERUP_BOB_AMOUNT = 3  # pixels up and down
POWERUP_BOB_FREQUENCY = 1.5  # bobs per second
STORM_TEXTURE_SIZE = 256  # side of the tileable dust texture
STORM_PUFF_COUNT = 45
STORM_PUFF_RADIUS_MIN = 8
STORM_PUFF_RADIUS_MAX = 30
STORM_PUFF_ALPHA = 110  # opacity at a puff's center
STORM_PUFF_RINGS = 5  # steps from a puff's faint edge to its dense center
STORM_TEXTURE_SPEEDS = [3.0, 5.0]  # each dust layer moves this many times faster than the wind
STORM_EDGE_SOFTNESS = 40  # pixels over which the clear circle fades into the dust
OPAQUE_ALPHA = 255
MASK_OPAQUE = (255, 255, 255, OPAQUE_ALPHA)  # keeps what it is multiplied with
MASK_CLEAR = (255, 255, 255, 0)  # erases what it is multiplied with

# Shapes, in units of their size (x to the right, y down)
CRYSTAL_SHAPE = [(0, -1.3), (0.75, -0.5), (0.75, 0.6), (0, 1.2), (-0.75, 0.6), (-0.75, -0.5)]
CRYSTAL_SHINE = [(-0.5, -0.45), (-0.25, -0.75), (-0.25, 0.25), (-0.5, 0.45)]
CRYSTAL_SIDE_CRYSTALS = [(-0.85, 0.5, 0.55), (0.85, 0.6, 0.5)]  # small crystals: (x, y, scale)
SPARKLE_SHAPE = [(0, -1), (0.25, -0.25), (1, 0), (0.25, 0.25), (0, 1), (-0.25, 0.25), (-1, 0), (-0.25, -0.25)]
SHIELD_ICON = [(0, -1), (0.85, -0.6), (0.75, 0.3), (0, 1), (-0.75, 0.3), (-0.85, -0.6)]
BOLT_ICON = [(0.25, -1), (-0.55, 0.15), (-0.05, 0.15), (-0.25, 1), (0.55, -0.15), (0.05, -0.15)]
CHEVRON_ICON = [(-0.45, -0.8), (0.05, -0.8), (0.55, 0), (0.05, 0.8), (-0.45, 0.8), (0.05, 0)]
MAGNET_ICON = [(-0.8, -0.8), (-0.35, -0.8), (-0.35, 0.15), (-0.2, 0.4), (0, 0.45), (0.2, 0.4), (0.35, 0.15),
               (0.35, -0.8), (0.8, -0.8), (0.8, 0.2), (0.6, 0.65), (0.3, 0.85), (0, 0.9), (-0.3, 0.85),
               (-0.6, 0.65), (-0.8, 0.2)]
PLUS_ICON = [(-0.3, -0.9), (0.3, -0.9), (0.3, -0.3), (0.9, -0.3), (0.9, 0.3), (0.3, 0.3), (0.3, 0.9), (-0.3, 0.9),
             (-0.3, 0.3), (-0.9, 0.3), (-0.9, -0.3), (-0.3, -0.3)]
BATTERY_ICON = [(-0.5, -0.7), (-0.2, -0.7), (-0.2, -0.95), (0.2, -0.95), (0.2, -0.7), (0.5, -0.7), (0.5, 0.95),
                (-0.5, 0.95)]
HOURGLASS_ICON = [(-0.65, -0.9), (0.65, -0.9), (0.65, -0.65), (0.15, 0), (0.65, 0.65), (0.65, 0.9), (-0.65, 0.9),
                  (-0.65, 0.65), (-0.15, 0), (-0.65, -0.65)]
STAR_POINTS = 5
STAR_INNER_RADIUS = 0.45  # inner corners of a star, as a fraction of its size
STAR_SHAPE = [((1 if i % 2 == 0 else STAR_INNER_RADIUS) * math.cos(math.pi * i / STAR_POINTS - math.pi / 2),
               (1 if i % 2 == 0 else STAR_INNER_RADIUS) * math.sin(math.pi * i / STAR_POINTS - math.pi / 2))
              for i in range(STAR_POINTS * 2)]
HEART_STEPS = 28  # points on a heart outline
HEART_CURVE_SIZE = 16  # half width of the classic heart curve the hearts are built from
HEART_CURVE_CENTER_Y = -2.5  # moves the heart curve so it is centered vertically

# Upgrade icons: (light, dark) colors and the cream glyph polygons drawn on top (in units of the glyph size)
UPGRADE_COLORS = {
    UPGRADE_ENGINES: ((255, 140, 40), (200, 70, 30)),
    UPGRADE_MAGNET: ((255, 80, 200), (180, 36, 150)),
    UPGRADE_REPAIR: ((90, 230, 120), (30, 150, 90)),
    UPGRADE_BATTERIES: ((96, 244, 255), (20, 160, 228)),
    UPGRADE_FOCUS: ((186, 92, 255), (122, 46, 214)),
    UPGRADE_SCANNER: ((255, 218, 60), (240, 136, 20)),
}
UPGRADE_ICONS = {
    UPGRADE_ENGINES: [[(x - 0.45, y) for x, y in CHEVRON_ICON], [(x + 0.35, y) for x, y in CHEVRON_ICON]],
    UPGRADE_MAGNET: [MAGNET_ICON],
    UPGRADE_REPAIR: [PLUS_ICON],
    UPGRADE_BATTERIES: [BATTERY_ICON],
    UPGRADE_FOCUS: [HOURGLASS_ICON],
    UPGRADE_SCANNER: [[(x * 0.7, y * 0.7) for x, y in CRYSTAL_SHAPE]],
}
UPGRADE_ICON_SIZE = 0.55  # glyph size, as a fraction of the icon radius

# ---------------------------------------------------------------------------
# Interface (cartoon arcade style: fat outlined text, rounded outlined panels)
# ---------------------------------------------------------------------------
FONT_NAMES = ["arialblack", "impact", "segoeuiblack", "verdanabold", "arialbold"]  # thick fonts, tried in order
FONT_FALLBACK_SCALE = 1.35  # pygame's default font looks smaller, so it is made bigger
FONT_SIZES = {"huge": 72, "title": 52, "big": 28, "medium": 19, "small": 13, "tiny": 10}
TEXT_OUTLINE_FRACTION = 0.07  # text outline thickness, as a fraction of the font height
TEXT_OUTLINE_MIN = 2
TEXT_SHADOW_FRACTION = 0.7  # extra outline below the text (cartoon depth), as a fraction of the outline
TEXT_CACHE_MAX = 300  # rendered texts kept in memory before the cache is emptied

PANEL_CORNER_RADIUS = 14
PANEL_DEPTH = 5  # height of the dark "thickness" under every panel, like the terrain's cliff
PANEL_SHINE_HEIGHT = 3  # thin lit band along the top of a panel
PANEL_SHINE_INSET = 4
PANEL_SHINE_MIX = 0.3  # the lit band is the panel color mixed this much with white
KEYCAP_HEIGHT = 26
KEYCAP_PADDING = 8  # pixels between a key's label and its sides
KEYCAP_CORNER = 7
KEYCAP_DEPTH = 4
KEYCAP_GAP = 6  # pixels between keys in a row
KEY_COLUMN_GAP = 16  # pixels between a row's keys and its action text
OVERLAY_ALPHA = 165  # how much the frozen game is darkened behind menus

# Animations
POP_SECONDS = 0.35  # time to bounce in
POP_OVERSHOOT = 1.70158  # "back" easing strength (grows about 10% too big before settling)
FADE_SECONDS = 0.4  # messages fade out during their last N seconds
PULSE_FREQUENCY = 1.6  # pulses per second of blinking prompts
PULSE_AMOUNT = 0.07  # pulsing texts grow and shrink by this fraction
TIMER_RING_STEPS = 36  # points on a full timer ring

# HUD (top margin, outside the terrain)
HUD_RECT = Box(PLAYFIELD_MARGIN_SIDE, 6, SCREEN_WIDTH - 2 * PLAYFIELD_MARGIN_SIDE, 44)
HUD_LEVEL_X = 44  # level badge center
HUD_LEVEL_RADIUS = 21
HUD_LEVEL_LABEL_OFFSET = 9  # "LV" above, number below the badge center
LEVEL_BADGE_POINTS = 40
LEVEL_BADGE_SCALLOPS = 10  # bumps around the badge
LEVEL_BADGE_SCALLOP_DEPTH = 0.08  # fraction of the radius
HUD_SCORE_X = 76
HUD_BEST_X = 190
HUD_BEST_LABEL_OFFSET = 9  # "BEST" above, value below the HUD center line
HUD_LIVES_X = 264  # first heart center
HUD_LIFE_SPACING = 24
HUD_HEART_SIZE = 9
HUD_COMBO_X = 380  # left of the multiplier
HUD_COMBO_BAR_X = 436
COMBO_BAR_WIDTH = 76
COMBO_BAR_HEIGHT = 14
COMBO_LOW_FRACTION = 0.3  # the bar changes color when less than this fraction of the time is left
COMBO_LOW_BLINK_INTERVAL = 0.15  # seconds
HUD_POWERUP_X = 548  # first power-up center
HUD_POWERUP_SPACING = 40
HUD_POWERUP_RADIUS = 10
HUD_POWERUP_RING_RADIUS = 16  # the timer ring around the power-up icon
HUD_UPGRADE_X = 624  # first upgrade icon center
HUD_UPGRADE_SPACING = 28
HUD_UPGRADE_RADIUS = 10
HUD_UPGRADE_LEVEL_OFFSET = 9  # the level number sits this many pixels right and down from the icon center

# Messages in the playfield
LEVEL_MESSAGE_Y = SCREEN_HEIGHT // 2
EVENT_BAND_HEIGHT = 78
EVENT_STRIPE_HEIGHT = 11
EVENT_STRIPE_WIDTH = 14  # width of each warning stripe
EVENT_STRIPE_SCROLL_SPEED = 40  # pixels per second
EVENT_BAND_ALPHA = 225
EVENT_TITLE_OFFSET_Y = -8  # title and subtitle positions from the band center
EVENT_SUBTITLE_OFFSET_Y = 20
EVENT_SIGN_OFFSET_X = 230  # warning signs, left and right of the band center
EVENT_SIGN_SIZE = 20

# Upgrade screen
LEVEL_UP_TITLE_Y = 96
LEVEL_UP_SUBTITLE_Y = 146
CARD_WIDTH = 200
CARD_HEIGHT = 250
CARD_GAP = 34
CARD_TOP = 184
CARD_STAGGER_SECONDS = 0.09  # each card bounces in this much later than the previous one
CARD_KEY_Y = 34  # positions inside a card, from its top
CARD_KEYCAP_HEIGHT = 40
CARD_ICON_Y = 102
CARD_ICON_RADIUS = 30
CARD_NAME_Y = 156
CARD_DESCRIPTION_Y = 183
CARD_LINE_SPACING = 17
CARD_TEXT_MARGIN = 14
CARD_STARS_Y = 226
CARD_STAR_SIZE = 11
CARD_STAR_SPACING = 28
UPGRADE_HINT_Y = 520

# Welcome screen (phase 1; it replaces the original start screen)
START_TITLE_Y = 88
START_TITLE_BOB_AMOUNT = 5  # pixels up and down
START_TITLE_BOB_FREQUENCY = 0.6
START_TITLE_WORD_GAP = 20
START_SUBTITLE_Y = 144
START_ROVER_Y = 236
START_ROVER_CANVAS = 80  # side of the small surface the rover is drawn on before scaling it up
START_ROVER_SCALE = 2.4
START_ROVER_WOBBLE = 10  # degrees left and right
START_ROVER_WOBBLE_FREQUENCY = 0.5
START_CRYSTAL_OFFSET_X = 150
START_CRYSTAL_SCALE = 1.7
START_CONTROLS_RECT = Box(170, 318, 460, 150)
START_CONTROLS_FIRST_ROW = 28  # from the panel top
START_CONTROLS_ROW_SPACING = 42
START_CONTROLS_COLUMN_X = 380  # keys end left of this x, actions start right of it
START_PROMPT_Y = 528

# Pause and game over
PAUSE_PANEL_SIZE = (380, 220)
PAUSE_TITLE_Y = 52  # positions inside the panel, from its top
PAUSE_FIRST_ROW_Y = 124
PAUSE_ROW_SPACING = 44
GAME_OVER_TITLE_Y = 112
GAME_OVER_PANEL_SIZE = (460, 356)
GAME_OVER_PANEL_CENTER_Y = 360
GAME_OVER_PANEL_DELAY = 0.15  # the panel bounces in this long after the title
GAME_OVER_PLAYER_Y = 26  # positions inside the panel, from its top
GAME_OVER_SCORE_LABEL_Y = 56
GAME_OVER_SCORE_Y = 98
GAME_OVER_BEST_Y = 146
GAME_OVER_RECORD_Y = 180
GAME_OVER_PERCENT_Y = 214
GAME_OVER_PUBLISHED_Y = 236
GAME_OVER_BUTTON_SIZE = (190, 76)
GAME_OVER_BUTTON_TOP = 260
GAME_OVER_BUTTON_GAP = 24
BUTTON_KEYS_Y = 22  # positions inside a button, from its top
BUTTON_LABEL_Y = 54

# Interface colors
COLOR_TEXT_SOFT = (255, 236, 200)  # cream
COLOR_PANEL = (92, 52, 160)
COLOR_PANEL_DARK = (58, 30, 108)
COLOR_SLOT = (46, 22, 84)  # empty hearts, empty timer bars and rings
COLOR_SLOT_DARK = (34, 16, 64)
COLOR_KEYCAP = (255, 232, 130)
COLOR_KEYCAP_DARK = (232, 150, 60)
COLOR_CARD = (255, 242, 220)
COLOR_CARD_DARK = (226, 176, 150)
COLOR_STAR_EMPTY = (226, 196, 176)
COLOR_OVERLAY = (20, 8, 40)
COLOR_HEART = (255, 84, 120)
COLOR_HEART_DARK = (196, 40, 96)
COLOR_LEVEL_BADGE = (255, 214, 50)
COLOR_LEVEL_BADGE_DARK = (240, 136, 20)
COLOR_COMBO_LOW = (255, 96, 48)
COLOR_HAZARD = (255, 214, 50)
COLOR_EVENT_BAND = (40, 16, 60)
COLOR_BUTTON_PLAY = (90, 220, 120)
COLOR_BUTTON_PLAY_DARK = (30, 150, 90)
COLOR_BUTTON_EXIT = (255, 92, 92)
COLOR_BUTTON_EXIT_DARK = (190, 40, 70)
POWERUP_ART = {POWERUP_SHIELD: (COLOR_SHIELD, COLOR_SHIELD_DARK, SHIELD_ICON),
               POWERUP_TURBO: (COLOR_TURBO, COLOR_TURBO_DARK, BOLT_ICON)}  # kind -> (light, dark, icon)

# ---------------------------------------------------------------------------
# Impact effects (visual only: they never change positions, collisions or score)
# ---------------------------------------------------------------------------
MAX_PARTICLES = 300  # beyond this the oldest particles are removed, so the frame rate never drops
SCREEN_SHAKE_INTENSITY = 7  # largest world offset (pixels) right after a hit
SCREEN_SHAKE_DURATION = 0.3  # seconds
SCREEN_SHAKE_DAMPING = 2  # the shake shrinks with (time left / duration) to this power: higher = dies down faster
DEATH_SHAKE_INTENSITY = 12  # stronger, longer shake when the rover explodes
DEATH_SHAKE_DURATION = 0.6
HIT_STOP_DURATION = 0.1  # seconds the whole game freezes on a hit
ROVER_FLASH_DURATION = 0.2  # seconds the rover flashes white after a hit (it fades out)
ROVER_FLASH_CANVAS = 80  # side of the small surface the flashing rover is drawn on
COLOR_ROVER_FLASH = (255, 255, 255)
GAME_OVER_DELAY = 1.0  # seconds between the rover exploding and the game over screen
SCORE_TEXT_SECONDS = 0.8  # "+10", "+30 x3" over a collected sample
SCORE_TEXT_OFFSET_Y = 18  # pixels above the sample
FLOATING_TEXT_GROWTH = 0.3  # floating texts grow this fraction while they rise

# Particle kinds
PARTICLE_DEBRIS = "debris"  # outlined chunk: thrown up, spins, falls and fades
PARTICLE_SPARK = "spark"  # outlined star sparkle that spins and shrinks
PARTICLE_BLAST = "blast"  # outlined fire ball that shrinks
PARTICLE_DUST = "dust"  # soft puff that grows and fades (drawn on the ground, under the objects)
DEBRIS_SHAPE_POINTS = 5  # corners of a fragment
DEBRIS_SHAPE_JAGGEDNESS = 0.4  # each corner lies between (1 - this) and 1 times the fragment size
DEBRIS_FADE_FRACTION = 0.4  # fragments fade out during this last fraction of their life
FIRE_COLORS = [COLOR_FIRE_OUTER, COLOR_FIRE_MID, COLOR_FIRE_INNER]

# Bursts: particle count and (min, max) ranges for speed (pixels/s), life (s) and size (pixels; for rock
# fragments, in rock radii). drag = speed lost per second (fraction), gravity = downward pull (pixels/s^2),
# spin = max rotation (degrees/s), lift = extra upward launch speed (pixels/s, the "toss" into the air).
ROCK_DEBRIS = {"count": 7, "speed": (80, 200), "seconds": (0.6, 0.9), "size": (0.3, 0.5),
               "drag": 1.0, "gravity": 600, "spin": 540, "lift": 150}
METEOR_DEBRIS = {"count": 5, "speed": (100, 220), "seconds": (0.5, 0.8), "size": (0.5, 0.8),
                 "drag": 1.0, "gravity": 600, "spin": 720, "lift": 150}
METEOR_EMBERS = {"count": 6, "speed": (60, 160), "seconds": (0.25, 0.45), "size": (3, 5),
                 "drag": 3.0, "gravity": 0, "spin": 0, "lift": 0}
SAMPLE_SPARKS = {"count": 8, "speed": (90, 200), "seconds": (0.35, 0.6), "size": (5, 9),
                 "drag": 4.0, "gravity": 0, "spin": 360, "lift": 0}
GOLDEN_SPARKS = {"count": 14, "speed": (110, 260), "seconds": (0.45, 0.8), "size": (6, 11),
                 "drag": 4.0, "gravity": 0, "spin": 360, "lift": 0}
POWERUP_SPARKS = {"count": 12, "speed": (120, 260), "seconds": (0.3, 0.55), "size": (4, 8),
                  "drag": 5.0, "gravity": 0, "spin": 540, "lift": 0}
DRONE_FIRE = {"count": 12, "speed": (40, 180), "seconds": (0.3, 0.55), "size": (5, 10),
              "drag": 4.0, "gravity": 0, "spin": 0, "lift": 0}
DRONE_DEBRIS = {"count": 6, "speed": (100, 240), "seconds": (0.6, 0.9), "size": (4, 7),
                "drag": 1.0, "gravity": 600, "spin": 720, "lift": 150}
ROVER_FIRE = {"count": 24, "speed": (60, 280), "seconds": (0.45, 0.8), "size": (7, 14),
              "drag": 3.0, "gravity": 0, "spin": 0, "lift": 0}
ROVER_DEBRIS = {"count": 12, "speed": (120, 320), "seconds": (0.8, 1.1), "size": (4, 9),
                "drag": 1.0, "gravity": 700, "spin": 720, "lift": 220}
ROVER_SPARKS = {"count": 14, "speed": (150, 350), "seconds": (0.4, 0.8), "size": (5, 9),
                "drag": 3.0, "gravity": 0, "spin": 540, "lift": 0}
SAMPLE_SPARK_COLORS = [COLOR_SAMPLE, COLOR_SAMPLE_DARK]
GOLDEN_SPARK_COLORS = [COLOR_GOLDEN_SAMPLE, COLOR_GOLDEN_SAMPLE_DARK, COLOR_SPARKLE]
DRONE_DEBRIS_COLORS = [COLOR_DRONE, COLOR_DRONE_DARK, COLOR_DRONE_ROTOR]
ROVER_DEBRIS_COLORS = [COLOR_ROVER, COLOR_ROVER_DARK, COLOR_ROVER_WHEEL, COLOR_ROVER_PANEL]
ROVER_SPARK_COLORS = [COLOR_SPARKLE, COLOR_FIRE_INNER]

# Wheel dust (more dust the faster the rover goes)
DUST_PER_SECOND = 30  # puffs per second at ROVER_SPEED (more with turbo)
DUST_MIN_SPEED = 60  # no dust below this rover speed (pixels per second)
DUST_SECONDS = (0.35, 0.6)
DUST_SIZE = (3, 6)  # starting radius (pixels)
DUST_GROWTH = 1.5  # a puff grows to (1 + this) times its starting radius
DUST_ALPHA = 150  # opacity when a puff appears
DUST_SPREAD_SPEED = 25  # random speed (pixels per second) of each puff
DUST_BACK_SPEED_FRACTION = 0.15  # puffs also move backward at this fraction of the rover speed
DUST_DRAG = 3.0
DUST_COLORS = [COLOR_TERRAIN_LIGHT, COLOR_PEBBLE]

# Game screens (START is shown during the welcome phase, GAME_OVER during the final phase)
START = "START"
PLAYING = "PLAYING"
PAUSED = "PAUSED"
UPGRADE = "UPGRADE"
GAME_OVER = "GAME_OVER"


# ---------------------------------------------------------------------------
# ROS interface (topic names and the commands sent on /keyboard_control)
# ---------------------------------------------------------------------------
TOPIC_USER_INFORMATION = "/user_information"
TOPIC_KEYBOARD_CONTROL = "/keyboard_control"
TOPIC_RESULT_INFORMATION = "/result_information"
SERVICE_DIFFICULTY = "/difficulty"  # robotinfo_msgs/SetGameDifficulty, server: game_node
SERVICE_USER_SCORE = "/user_score"  # robotinfo_msgs/GetUserScore, server: game_node

# Private parameters of game_node (they appear as /game_node/<name> in rosparam list)
PARAM_USER_NAME = "~user_name"
PARAM_PLAYER_COLOR = "~change_player_color"
PARAM_SCREEN = "~screen_param"
PARAM_REFRESH_SECONDS = 1.0  # change_player_color is re-read this often, so it can be changed live
SERVICE_WAIT_SECONDS = 15.0  # clients wait this long for a service before giving up
SERVICE_ANSWER_SECONDS = 2.0  # a service callback waits this long for the game loop to answer it

COMMAND_UP = "UP"
COMMAND_DOWN = "DOWN"
COMMAND_LEFT = "LEFT"
COMMAND_RIGHT = "RIGHT"
COMMAND_START = "START"
COMMAND_PAUSE = "PAUSE"
COMMAND_UPGRADE_1 = "UPGRADE_1"
COMMAND_UPGRADE_2 = "UPGRADE_2"
COMMAND_UPGRADE_3 = "UPGRADE_3"
COMMAND_RESTART = "RESTART"
COMMAND_QUIT = "QUIT"
DIRECTION_COMMANDS = (COMMAND_UP, COMMAND_DOWN, COMMAND_LEFT, COMMAND_RIGHT)
UPGRADE_COMMANDS = (COMMAND_UPGRADE_1, COMMAND_UPGRADE_2, COMMAND_UPGRADE_3)  # in the order of the cards
ONE_SHOT_COMMANDS = (COMMAND_START, COMMAND_PAUSE) + UPGRADE_COMMANDS + (COMMAND_RESTART, COMMAND_QUIT)
VALID_COMMANDS = DIRECTION_COMMANDS + ONE_SHOT_COMMANDS
# direction -> (linear_x, linear_y) contribution (x to the right, y down)
DIRECTION_VECTORS = {COMMAND_UP: (0, -1), COMMAND_DOWN: (0, 1), COMMAND_LEFT: (-1, 0), COMMAND_RIGHT: (1, 0)}
DIRECTION_HOLD_SECONDS = 0.12  # a direction stays "pressed" this long after its last message

# Game phases (also the values of the screen_param parameter)
PHASE_WELCOME = "phase1"
PHASE_GAME = "phase2"
PHASE_FINAL = "phase3"

# Player colors (change_player_color parameter): id -> (light, dark) body colors of the rover
PLAYER_COLOR_RED = 1
PLAYER_COLOR_PURPLE = 2
PLAYER_COLOR_BLUE = 3
DEFAULT_PLAYER_COLOR = PLAYER_COLOR_PURPLE  # the original rover
PLAYER_COLORS = {
    PLAYER_COLOR_RED: ((255, 96, 96), (196, 40, 72)),
    PLAYER_COLOR_PURPLE: (COLOR_ROVER, COLOR_ROVER_DARK),
    PLAYER_COLOR_BLUE: ((90, 176, 255), (40, 96, 224)),
}
PLAYER_COLOR_NAMES = {PLAYER_COLOR_RED: "red", PLAYER_COLOR_PURPLE: "purple", PLAYER_COLOR_BLUE: "blue"}

# Score percentage (best score of a user relative to the all-time high score)
PERCENT_FULL = 100
PERCENT_UNKNOWN = -1  # unknown user or no finished game yet

# Welcome screen texts and layout
WELCOME_WAITING_Y = 372  # positions on the screen
WELCOME_HINT_Y = 420
WELCOME_HELLO_Y = 350
WELCOME_DETAILS_Y = 398
WELCOME_DIFFICULTY_Y = 436
WELCOME_CONTROLS_Y = 574
WAITING_DOTS_PER_SECOND = 2  # the "..." of the waiting message grows this fast
WAITING_DOTS_MAX = 3

# Info strip (phase, player and difficulty) under the terrain during the game
INFO_STRIP_Y = SCREEN_HEIGHT - 8

# ---------------------------------------------------------------------------
# Nodes
# ---------------------------------------------------------------------------
GAME_WINDOW_TITLE = "Mars Rover - game_node"
QUEUE_SIZE = 10  # ROS publisher queue size

# info_user_node: validation of the player data
USER_AGE_MIN = 1
USER_AGE_MAX = 120

# control_node: the small "Rover Control Pad" window that captures the keyboard
CONTROL_WINDOW_TITLE = "Rover Control Pad"
CONTROL_WINDOW_SIZE = (320, 240)
CONTROL_DEFAULT_RATE = 30  # Hz at which held directions are published (private parameter ~rate)
CONTROL_TITLE_Y = 18
CONTROL_FOCUS_HINT_Y = 38
CONTROL_PAD_CENTER = (160, 108)  # center of the arrow cross
CONTROL_ARROW_OFFSET = 40  # distance from the cross center to each arrow center
CONTROL_ARROW_SIZE = 17  # half size of an arrow key
CONTROL_ARROW_CORNER = 6
CONTROL_LAST_COMMAND_Y = 180
CONTROL_HINT_FIRST_Y = 206
CONTROL_HINT_LINE_SPACING = 16
CONTROL_FONT_SIZES = {"title": 22, "normal": 20, "small": 16}
CONTROL_HINTS = ["ENTER/SPACE start   P pause   1 2 3 upgrade", "R restart   ESC/Q quit"]
COLOR_PAD_KEY_IDLE = COLOR_PANEL
COLOR_PAD_KEY_IDLE_DARK = COLOR_PANEL_DARK
COLOR_PAD_KEY_ACTIVE = COLOR_KEYCAP
COLOR_PAD_KEY_ACTIVE_DARK = COLOR_KEYCAP_DARK

# result_game_node: width (characters) inside the final result box
RESULT_BOX_WIDTH = 44
