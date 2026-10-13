"""Mars Rover Game - Layer 13: impact effects (debris, screen shake, hit-stop, particles, floating texts)
on top of the cartoon arcade interface."""

import math
import os
import random
import sys
from dataclasses import dataclass, field, fields

import pygame

# ---------------------------------------------------------------------------
# Configuration constants (will become ROS parameters)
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
PLAYFIELD_RECT = pygame.Rect(PLAYFIELD_MARGIN_SIDE, PLAYFIELD_MARGIN_TOP,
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
HIGH_SCORE_FILE = "highscore.txt"  # stored next to game.py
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
UPGRADE_KEYS = [pygame.K_1, pygame.K_2, pygame.K_3]  # key that picks each offered upgrade, in order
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
HUD_RECT = pygame.Rect(PLAYFIELD_MARGIN_SIDE, 6, SCREEN_WIDTH - 2 * PLAYFIELD_MARGIN_SIDE, 44)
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

# Start screen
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
START_CONTROLS_RECT = pygame.Rect(200, 318, 400, 140)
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
GAME_OVER_PANEL_SIZE = (460, 300)
GAME_OVER_PANEL_CENTER_Y = 352
GAME_OVER_PANEL_DELAY = 0.15  # the panel bounces in this long after the title
GAME_OVER_SCORE_LABEL_Y = 28  # positions inside the panel, from its top
GAME_OVER_SCORE_Y = 74
GAME_OVER_BEST_Y = 126
GAME_OVER_RECORD_Y = 164
GAME_OVER_BUTTON_SIZE = (190, 76)
GAME_OVER_BUTTON_TOP = 198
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

# Game states
START = "START"
PLAYING = "PLAYING"
PAUSED = "PAUSED"
UPGRADE = "UPGRADE"
GAME_OVER = "GAME_OVER"


# ---------------------------------------------------------------------------
# Game state (will become a ROS message)
# ---------------------------------------------------------------------------
@dataclass
class GameState:
    screen: str = START
    rover_x: float = PLAYFIELD_RECT.centerx
    rover_y: float = PLAYFIELD_RECT.centery
    rover_vx: float = 0  # rover velocity (pixels per second)
    rover_vy: float = 0
    rover_heading: float = ROVER_START_HEADING  # degrees the rover drawing points to (0 = right)
    anim_time: float = 0  # seconds played in this run (drives pulses, blinks and moving dust)
    sunset: float = 0  # 0 = day, 1 = full bluish sunset (follows the level smoothly)
    samples: list = field(default_factory=list)  # each sample is {"x", "y", "golden": bool, "time_left": float}
    sample_spawn_timer: float = SAMPLE_SPAWN_INTERVAL  # seconds until the next sample appears
    score: int = 0
    lives: int = STARTING_LIVES
    level: int = 1
    samples_collected: int = 0  # samples collected in this run (sets the level)
    level_message_time_left: float = 0  # seconds the "LEVEL X" message is still shown
    active_powerups: dict = field(default_factory=dict)  # kind -> seconds left
    powerup_kind: str = ""  # power-up waiting on screen ("" means none)
    powerup_x: float = 0
    powerup_y: float = 0
    powerup_spawn_timer: float = POWERUP_SPAWN_INTERVAL  # seconds until the next power-up appears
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
    event_phase: str = EVENT_PHASE_IDLE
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
    shake_duration: float = SCREEN_SHAKE_DURATION
    shake_intensity: float = 0  # largest offset (pixels) of the current shake
    shake_x: float = 0  # current world offset (pixels) caused by the shake
    shake_y: float = 0
    hit_stop_time_left: float = 0  # seconds the game stays frozen after a hit
    rover_flash_time_left: float = 0  # seconds the rover still flashes white
    rover_destroyed: bool = False  # the last life was lost: the rover exploded and the game over screen is coming
    game_over_delay_left: float = 0  # seconds until the game over screen


# ---------------------------------------------------------------------------
# Input and movement
# ---------------------------------------------------------------------------
def read_keyboard_command():
    """Read the arrow keys or WASD and return a movement command like a ROS Twist: linear_x and linear_y in -1..1."""
    keys = pygame.key.get_pressed()
    right = keys[pygame.K_RIGHT] or keys[pygame.K_d]
    left = keys[pygame.K_LEFT] or keys[pygame.K_a]
    down = keys[pygame.K_DOWN] or keys[pygame.K_s]
    up = keys[pygame.K_UP] or keys[pygame.K_w]
    return {
        "linear_x": float(right - left),
        "linear_y": float(down - up),
    }


def apply_command(state, command, dt):
    """Accelerate the rover toward the commanded velocity (or brake with friction when there is
    no command) and move it for dt seconds. Diagonals are normalized and the rover stays on screen."""
    vx = command["linear_x"]
    vy = command["linear_y"]
    length = (vx * vx + vy * vy) ** 0.5
    if length > 1:
        vx /= length
        vy /= length

    speed = ROVER_SPEED + upgrade_level(state, UPGRADE_ENGINES) * ENGINES_SPEED_PER_LEVEL
    if POWERUP_TURBO in state.active_powerups:
        speed *= TURBO_SPEED_MULTIPLIER
    target_vx = vx * speed
    target_vy = vy * speed

    # Change the velocity toward the target, at most rate * dt in this frame
    rate = ROVER_ACCELERATION if length > 0 else ROVER_FRICTION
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
    if speed < ROVER_TURN_MIN_SPEED:
        return
    target = math.degrees(math.atan2(state.rover_vy, state.rover_vx))
    difference = (target - state.rover_heading + 180) % 360 - 180  # in -180..180
    step = ROVER_TURN_SPEED * dt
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
    half_w = ROVER_WIDTH / 2
    half_h = ROVER_HEIGHT / 2
    clamped_x = max(PLAYFIELD_RECT.left + half_w, min(PLAYFIELD_RECT.right - half_w, state.rover_x))
    clamped_y = max(PLAYFIELD_RECT.top + half_h, min(PLAYFIELD_RECT.bottom - half_h, state.rover_y))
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
    return circles_collide(state.rover_x, state.rover_y, ROVER_HITBOX_RADIUS, x, y, radius)


# ---------------------------------------------------------------------------
# High score file
# ---------------------------------------------------------------------------
def high_score_path():
    """Full path of the high score file, next to game.py."""
    return os.path.join(os.path.dirname(os.path.abspath(__file__)), HIGH_SCORE_FILE)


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
        with open(high_score_path(), "w") as file:
            file.write(str(score))
    except OSError:
        pass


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
        text["y"] -= FLOATING_TEXT_RISE_SPEED * dt
        text["time_left"] -= dt
    state.floating_texts = [text for text in state.floating_texts if text["time_left"] > 0]


# ---------------------------------------------------------------------------
# Impact effects (visual only: particles, screen shake, hit-stop, rover flash)
# ---------------------------------------------------------------------------
def add_particle(state, kind, x, y, vx, vy, seconds, size, color, drag=0, gravity=0, spin=0):
    """Add one particle. Beyond MAX_PARTICLES the oldest one is removed. Debris gets its own jagged shape."""
    if len(state.particles) >= MAX_PARTICLES:
        state.particles.pop(0)
    shape = []
    if kind == PARTICLE_DEBRIS:
        shape = [(2 * math.pi * i / DEBRIS_SHAPE_POINTS, random.uniform(1 - DEBRIS_SHAPE_JAGGEDNESS, 1))
                 for i in range(DEBRIS_SHAPE_POINTS)]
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
        spawn_burst(state, PARTICLE_DEBRIS, x, y, METEOR_DEBRIS, [COLOR_METEOR, COLOR_METEOR_DARK], radius)
        spawn_burst(state, PARTICLE_BLAST, x, y, METEOR_EMBERS, FIRE_COLORS)
    else:
        spawn_burst(state, PARTICLE_DEBRIS, x, y, ROCK_DEBRIS, [COLOR_ROCK, COLOR_ROCK_DARK], radius)


def explode_drone(state, drone):
    """A drone explodes: fire balls and metal fragments."""
    spawn_burst(state, PARTICLE_BLAST, drone["x"], drone["y"], DRONE_FIRE, FIRE_COLORS)
    spawn_burst(state, PARTICLE_DEBRIS, drone["x"], drone["y"], DRONE_DEBRIS, DRONE_DEBRIS_COLORS)


def explode_rover(state):
    """The rover explodes (last life lost): big fire balls, purple fragments and sparks."""
    x, y = state.rover_x, state.rover_y
    spawn_burst(state, PARTICLE_BLAST, x, y, ROVER_FIRE, FIRE_COLORS)
    spawn_burst(state, PARTICLE_DEBRIS, x, y, ROVER_DEBRIS, ROVER_DEBRIS_COLORS)
    spawn_burst(state, PARTICLE_SPARK, x, y, ROVER_SPARKS, ROVER_SPARK_COLORS)


def spawn_wheel_dust(state, dt):
    """Throw dust puffs from behind the rear wheels: DUST_PER_SECOND at ROVER_SPEED, more or less
    in proportion to the real speed, none below DUST_MIN_SPEED."""
    speed = math.hypot(state.rover_vx, state.rover_vy)
    if speed < DUST_MIN_SPEED:
        state.dust_to_spawn = 0
        return
    state.dust_to_spawn += DUST_PER_SECOND * speed / ROVER_SPEED * dt
    angle = math.radians(state.rover_heading)
    while state.dust_to_spawn >= 1:
        state.dust_to_spawn -= 1
        side = random.choice((-1, 1))
        x, y = rotate_point(state.rover_x, state.rover_y, -ROVER_ART_WHEEL_X - ROVER_ART_WHEEL_HALF_LENGTH,
                            side * ROVER_ART_WHEEL_Y, angle)
        vx = -state.rover_vx * DUST_BACK_SPEED_FRACTION + random.uniform(-DUST_SPREAD_SPEED, DUST_SPREAD_SPEED)
        vy = -state.rover_vy * DUST_BACK_SPEED_FRACTION + random.uniform(-DUST_SPREAD_SPEED, DUST_SPREAD_SPEED)
        add_particle(state, PARTICLE_DUST, x, y, vx, vy, random.uniform(*DUST_SECONDS), random.uniform(*DUST_SIZE),
                     random.choice(DUST_COLORS), DUST_DRAG)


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
    state.hit_stop_time_left = HIT_STOP_DURATION
    state.rover_flash_time_left = ROVER_FLASH_DURATION
    if state.rover_destroyed:
        start_shake(state, DEATH_SHAKE_INTENSITY, DEATH_SHAKE_DURATION)
        explode_rover(state)
    else:
        start_shake(state, SCREEN_SHAKE_INTENSITY, SCREEN_SHAKE_DURATION)


def update_screen_effects(state, dt):
    """Count down the rover flash and the shake, and pick this frame's random shake offset.
    The offset shrinks quickly as the shake runs out (SCREEN_SHAKE_DAMPING)."""
    state.rover_flash_time_left = max(0, state.rover_flash_time_left - dt)
    state.shake_time_left = max(0, state.shake_time_left - dt)
    strength = state.shake_intensity * (state.shake_time_left / state.shake_duration) ** SCREEN_SHAKE_DAMPING
    state.shake_x = random.uniform(-strength, strength)
    state.shake_y = random.uniform(-strength, strength)


def update_hit_stop(state, dt):
    """Count down the hit-stop freeze."""
    state.hit_stop_time_left = max(0, state.hit_stop_time_left - dt)


def update_game_over_delay(state, dt):
    """After the rover exploded, wait GAME_OVER_DELAY seconds and then show the game over screen."""
    state.game_over_delay_left -= dt
    if state.game_over_delay_left <= 0:
        state.screen = GAME_OVER


def add_points(state, points):
    """Add points and update the high score."""
    state.score += points
    if state.score > state.high_score:
        state.high_score = state.score
        if not state.new_record_shown:
            state.new_record_shown = True
            add_floating_text(state, "NEW RECORD!", SCREEN_WIDTH / 2, SCREEN_HEIGHT / 2 - RECORD_MESSAGE_OFFSET_Y,
                              RECORD_MESSAGE_SECONDS, True, COLOR_RECORD)


def count_collected_sample(state):
    """Count one collected sample (normal or golden) and go up one level every SAMPLES_PER_LEVEL
    samples (with its bonus). Each sample adds one, so levels are never skipped.
    The new "LEVEL X" message replaces the old one. Every UPGRADE_EVERY_N_LEVELS levels an
    upgrade is earned (the UPGRADE screen opens at the end of the frame)."""
    state.samples_collected += 1
    if state.samples_collected >= state.level * SAMPLES_PER_LEVEL:
        state.level += 1
        state.level_message_time_left = LEVEL_MESSAGE_SECONDS
        add_points(state, LEVEL_BONUS_POINTS)
        if (state.level - 1) % UPGRADE_EVERY_N_LEVELS == 0:
            state.upgrades_pending += 1


def update_level_message(state, dt):
    """Count down the time the "LEVEL X" message is still shown."""
    state.level_message_time_left = max(0, state.level_message_time_left - dt)


def update_world_look(state, dt):
    """Advance the animation clock and move the sunset smoothly (at most SUNSET_CHANGE_SPEED per
    second) toward its target for the current level (0 at level 1, 1 at SUNSET_FULL_LEVEL)."""
    state.anim_time += dt
    target = min(1, (state.level - 1) / (SUNSET_FULL_LEVEL - 1))
    step = SUNSET_CHANGE_SPEED * dt
    state.sunset += max(-step, min(step, target - state.sunset))


def combo_timeout(state):
    """Seconds to collect the next sample and keep the combo (longer with the Focus upgrade)."""
    return COMBO_TIMEOUT + upgrade_level(state, UPGRADE_FOCUS) * FOCUS_SECONDS_PER_LEVEL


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
    obstacle["near_miss"] = NEAR_MISS_DONE
    add_points(state, NEAR_MISS_POINTS)
    add_floating_text(state, "CLOSE!", state.rover_x, state.rover_y - NEAR_MISS_TEXT_OFFSET_Y,
                      NEAR_MISS_TEXT_SECONDS, False, COLOR_NEAR_MISS)


def update_near_misses(state):
    """A rock or drone that comes within NEAR_MISS_DISTANCE of the rover and then moves away
    without touching it gives NEAR_MISS_POINTS. Touching it (even with shield) cancels the bonus."""
    for rock in state.rocks:
        update_near_miss(state, rock, rock["radius"])
    for drone in state.drones:
        update_near_miss(state, drone, DRONE_RADIUS)


def update_near_miss(state, obstacle, radius):
    """Update the near-miss status of one obstacle with the given radius."""
    if obstacle["near_miss"] == NEAR_MISS_DONE:
        return
    if rover_touches(state, obstacle["x"], obstacle["y"], radius):
        obstacle["near_miss"] = NEAR_MISS_DONE
    elif rover_touches(state, obstacle["x"], obstacle["y"], radius + NEAR_MISS_DISTANCE):
        obstacle["near_miss"] = NEAR_MISS_CLOSE
    elif obstacle["near_miss"] == NEAR_MISS_CLOSE:
        award_near_miss(state, obstacle)


# ---------------------------------------------------------------------------
# Samples
# ---------------------------------------------------------------------------
def random_position_away_from_rover(state, radius):
    """Return a random (x, y) inside the playfield for a circle of the given radius (plus
    PLAYFIELD_SPAWN_MARGIN from the edges), at least SAMPLE_MIN_DISTANCE from the rover."""
    margin = radius + PLAYFIELD_SPAWN_MARGIN
    while True:
        x = random.randint(PLAYFIELD_RECT.left + margin, PLAYFIELD_RECT.right - margin)
        y = random.randint(PLAYFIELD_RECT.top + margin, PLAYFIELD_RECT.bottom - margin)
        distance = ((x - state.rover_x) ** 2 + (y - state.rover_y) ** 2) ** 0.5
        if distance >= SAMPLE_MIN_DISTANCE:
            return x, y


def spawn_sample(state):
    """Add a new sample at a random position, not too close to the rover.
    With GOLDEN_SAMPLE_CHANCE it is golden and only lasts GOLDEN_SAMPLE_LIFETIME seconds."""
    x, y = random_position_away_from_rover(state, SAMPLE_RADIUS)
    chance = GOLDEN_SAMPLE_CHANCE + upgrade_level(state, UPGRADE_SCANNER) * SCANNER_GOLDEN_CHANCE_PER_LEVEL
    golden = random.random() < chance
    state.samples.append({"x": x, "y": y, "golden": golden, "time_left": GOLDEN_SAMPLE_LIFETIME})


def update_samples(state, dt):
    """Spawn a sample every SAMPLE_SPAWN_INTERVAL seconds while there are fewer than
    SAMPLES_MAX_COUNT, and remove golden samples whose time is over."""
    for sample in state.samples:
        if sample["golden"]:
            sample["time_left"] -= dt
    state.samples = [s for s in state.samples if not s["golden"] or s["time_left"] > 0]

    if len(state.samples) < SAMPLES_MAX_COUNT:
        state.sample_spawn_timer -= dt
        if state.sample_spawn_timer <= 0:
            spawn_sample(state)
            state.sample_spawn_timer = SAMPLE_SPAWN_INTERVAL


def update_magnet(state, dt):
    """With the Magnet upgrade, samples inside its radius move toward the rover."""
    radius = upgrade_level(state, UPGRADE_MAGNET) * MAGNET_RADIUS_PER_LEVEL
    if radius == 0:
        return
    for sample in state.samples:
        dx = state.rover_x - sample["x"]
        dy = state.rover_y - sample["y"]
        distance = (dx * dx + dy * dy) ** 0.5
        if 0 < distance < radius:
            step = min(distance, MAGNET_PULL_SPEED * dt)  # never move past the rover
            sample["x"] += dx / distance * step
            sample["y"] += dy / distance * step


def check_sample_collection(state):
    """For every sample the rover touches: raise the combo (if it was still running), add the
    multiplied points (normal or golden) and remove the sample with sparks and a "+points" text."""
    for sample in list(state.samples):
        if rover_touches(state, sample["x"], sample["y"], SAMPLE_RADIUS):
            if state.combo_time_left > 0:
                state.combo = min(state.combo + 1, COMBO_MAX)
            state.combo_time_left = combo_timeout(state)
            points = (GOLDEN_SAMPLE_POINTS if sample["golden"] else SAMPLE_POINTS) * state.combo
            add_points(state, points)
            label = f"+{points} x{state.combo}" if state.combo > 1 else f"+{points}"
            if sample["golden"]:
                color, sparks, spark_colors = COLOR_GOLDEN_SAMPLE, GOLDEN_SPARKS, GOLDEN_SPARK_COLORS
            else:
                color, sparks, spark_colors = COLOR_SAMPLE, SAMPLE_SPARKS, SAMPLE_SPARK_COLORS
            spawn_burst(state, PARTICLE_SPARK, sample["x"], sample["y"], sparks, spark_colors)
            add_floating_text(state, label, sample["x"], sample["y"] - SCORE_TEXT_OFFSET_Y, SCORE_TEXT_SECONDS,
                              False, color)
            state.samples.remove(sample)
            count_collected_sample(state)


# ---------------------------------------------------------------------------
# Rocks
# ---------------------------------------------------------------------------
def rock_speed(level):
    """Rock falling speed (pixels per second) for the given level (never above the maximum)."""
    return min(ROCK_SPEED_MAX, ROCK_SPEED + (level - 1) * ROCK_SPEED_PER_LEVEL)


def rock_spawn_interval(level):
    """Seconds between new rocks for the given level (never below the minimum)."""
    interval = ROCK_SPAWN_INTERVAL - (level - 1) * ROCK_SPAWN_INTERVAL_DECREASE_PER_LEVEL
    return max(ROCK_MIN_SPAWN_INTERVAL, interval)


def rocks_max_count(level):
    """How many rocks (falling + warned) may exist at the same time at the given level."""
    return min(ROCKS_MAX_COUNT, ROCKS_MAX_COUNT_START + (level - 1) * ROCKS_MAX_COUNT_PER_LEVEL)


def meteor_has_room(state, x, radius):
    """Return True if a meteor at x leaves at least METEOR_MIN_SPACING (edge to edge) to every
    warning and to every rock still in the top METEOR_SPACING_ZONE_HEIGHT pixels of the playfield."""
    zone_bottom = PLAYFIELD_RECT.top + METEOR_SPACING_ZONE_HEIGHT
    nearby = list(state.rock_warnings) + [rock for rock in state.rocks if rock["y"] < zone_bottom]
    for other in nearby:
        if abs(other["x"] - x) - other["radius"] - radius < METEOR_MIN_SPACING:
            return False
    return True


def meteor_position(state, radius):
    """Return a random x for a new meteor with enough room around it, or None if none was found."""
    for _ in range(METEOR_SPAWN_ATTEMPTS):
        x = random.randint(PLAYFIELD_RECT.left + radius, PLAYFIELD_RECT.right - radius)
        if meteor_has_room(state, x, radius):
            return x
    return None


def update_rock_warnings(state, dt):
    """Create a warning (random size and x) every spawn interval, unless there are already too many
    rocks. When a warning's time is over, its rock enters from the top at the same x and size.
    During a meteor shower only small, fast meteors appear (longer warning, never too close to each
    other); during a breather rocks appear less often."""
    meteor_shower = event_is_active(state, EVENT_METEOR_SHOWER)
    if meteor_shower:
        interval, max_count = METEOR_SPAWN_INTERVAL, METEORS_MAX_COUNT
        radius_min, radius_max, speed_multiplier = METEOR_RADIUS_MIN, METEOR_RADIUS_MAX, METEOR_SPEED_MULTIPLIER
        warning_time = METEOR_WARNING_TIME
    else:
        interval, max_count = rock_spawn_interval(state.level), rocks_max_count(state.level)
        radius_min, radius_max, speed_multiplier = ROCK_RADIUS_MIN, ROCK_RADIUS_MAX, 1
        warning_time = ROCK_WARNING_TIME
        if state.event_phase == EVENT_PHASE_BREATHER:
            interval *= BREATHER_ROCK_INTERVAL_MULTIPLIER

    state.rock_spawn_timer -= dt
    room_for_rock = len(state.rocks) + len(state.rock_warnings) < max_count
    if state.rock_spawn_timer <= 0 and room_for_rock:
        state.rock_spawn_timer = interval
        radius = random.randint(radius_min, radius_max)
        if meteor_shower:
            x = meteor_position(state, radius)
        else:
            x = random.randint(PLAYFIELD_RECT.left + radius, PLAYFIELD_RECT.right - radius)
        if x is not None:
            speed_factor = random.uniform(1 - ROCK_SPEED_VARIATION, 1 + ROCK_SPEED_VARIATION) * speed_multiplier
            state.rock_warnings.append({"x": x, "radius": radius, "speed_factor": speed_factor,
                                        "time_left": warning_time, "meteor": meteor_shower})

    waiting = []
    for warning in state.rock_warnings:
        warning["time_left"] -= dt
        if warning["time_left"] > 0:
            waiting.append(warning)
        else:
            state.rocks.append({"x": warning["x"], "y": PLAYFIELD_RECT.top - warning["radius"],
                                "radius": warning["radius"], "speed_factor": warning["speed_factor"],
                                "near_miss": NEAR_MISS_FAR, "meteor": warning["meteor"]})
    state.rock_warnings = waiting


def update_rocks(state, dt):
    """Handle rock warnings, move the rocks down and remove those that leave the playfield."""
    update_rock_warnings(state, dt)

    speed = rock_speed(state.level)
    for rock in state.rocks:
        rock["y"] += speed * rock["speed_factor"] * dt
    in_playfield = []
    for rock in state.rocks:
        if rock["y"] - rock["radius"] < PLAYFIELD_RECT.bottom:
            in_playfield.append(rock)
        elif rock["near_miss"] == NEAR_MISS_CLOSE:
            award_near_miss(state, rock)  # it left the playfield right after passing next to the rover
    state.rocks = in_playfield


# ---------------------------------------------------------------------------
# Drones
# ---------------------------------------------------------------------------
def drone_speed(level):
    """Drone speed (pixels per second) for the given level (never above the maximum)."""
    return min(DRONE_SPEED_MAX, DRONE_SPEED + (level - DRONE_START_LEVEL) * DRONE_SPEED_PER_LEVEL)


def drones_max_count(level):
    """How many drones may exist at the same time at the given level (one more every few levels)."""
    extra = (level - DRONE_START_LEVEL) // DRONE_LEVELS_PER_EXTRA_DRONE
    return min(DRONE_MAX_COUNT, DRONES_MAX_COUNT_START + extra)


def spawn_drone(state):
    """Place a new drone just outside a random point on one of the four playfield edges."""
    field_rect = PLAYFIELD_RECT
    edge = random.choice(("top", "bottom", "left", "right"))
    if edge == "top":
        x, y = random.randint(field_rect.left, field_rect.right), field_rect.top - DRONE_RADIUS
    elif edge == "bottom":
        x, y = random.randint(field_rect.left, field_rect.right), field_rect.bottom + DRONE_RADIUS
    elif edge == "left":
        x, y = field_rect.left - DRONE_RADIUS, random.randint(field_rect.top, field_rect.bottom)
    else:
        x, y = field_rect.right + DRONE_RADIUS, random.randint(field_rect.top, field_rect.bottom)
    speed_factor = random.uniform(1 - DRONE_SPEED_VARIATION, 1 + DRONE_SPEED_VARIATION)
    state.drones.append({"x": x, "y": y, "speed_factor": speed_factor, "near_miss": NEAR_MISS_FAR})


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
        if 0 < gap < DRONE_SEPARATION_DISTANCE:
            push = DRONE_SEPARATION_STRENGTH * (1 - gap / DRONE_SEPARATION_DISTANCE)
            dir_x += away_x / gap * push
            dir_y += away_y / gap * push

    length = (dir_x * dir_x + dir_y * dir_y) ** 0.5
    if length == 0:
        return 0, 0
    return dir_x / length, dir_y / length


def nearest_edge_direction(x, y):
    """Unit direction (dx, dy) from (x, y) toward the closest playfield edge."""
    distances = {(-1, 0): x - PLAYFIELD_RECT.left, (1, 0): PLAYFIELD_RECT.right - x,
                 (0, -1): y - PLAYFIELD_RECT.top, (0, 1): PLAYFIELD_RECT.bottom - y}
    return min(distances, key=distances.get)


def retreat_drones(state, dt):
    """Move every drone straight to its closest playfield edge and remove it once it is fully outside."""
    remaining = []
    for drone in state.drones:
        dir_x, dir_y = nearest_edge_direction(drone["x"], drone["y"])
        drone["x"] += dir_x * DRONE_RETREAT_SPEED * dt
        drone["y"] += dir_y * DRONE_RETREAT_SPEED * dt
        off_screen = (drone["x"] < PLAYFIELD_RECT.left - DRONE_RADIUS
                      or drone["x"] > PLAYFIELD_RECT.right + DRONE_RADIUS
                      or drone["y"] < PLAYFIELD_RECT.top - DRONE_RADIUS
                      or drone["y"] > PLAYFIELD_RECT.bottom + DRONE_RADIUS)
        if not off_screen:
            remaining.append(drone)
        elif drone["near_miss"] == NEAR_MISS_CLOSE:
            award_near_miss(state, drone)  # it left right after passing next to the rover
    state.drones = remaining


def update_drones(state, dt):
    """From DRONE_START_LEVEL on, spawn drones and move each one toward the rover, keeping apart from each other.
    During an event and its breather, drones retreat instead and no new ones appear."""
    if state.level < DRONE_START_LEVEL:
        return
    if state.event_phase in (EVENT_PHASE_ACTIVE, EVENT_PHASE_BREATHER):
        retreat_drones(state, dt)
        return

    state.drone_spawn_timer -= dt
    if state.drone_spawn_timer <= 0 and len(state.drones) < drones_max_count(state.level):
        spawn_drone(state)
        state.drone_spawn_timer = DRONE_SPAWN_INTERVAL

    # Compute every direction first, so the result does not depend on the order the drones move in
    directions = [drone_direction(state, drone) for drone in state.drones]
    speed = drone_speed(state.level)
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
            state.powerup_kind = random.choice((POWERUP_SHIELD, POWERUP_TURBO))
            state.powerup_x, state.powerup_y = random_position_away_from_rover(state, POWERUP_RADIUS)
            state.powerup_spawn_timer = POWERUP_SPAWN_INTERVAL
    elif rover_touches(state, state.powerup_x, state.powerup_y, POWERUP_RADIUS):
        light, dark, _ = POWERUP_ART[state.powerup_kind]
        spawn_burst(state, PARTICLE_SPARK, state.powerup_x, state.powerup_y, POWERUP_SPARKS,
                    [light, dark, COLOR_TOKEN_ICON])
        activate_powerup(state, state.powerup_kind)
        state.powerup_kind = ""


# ---------------------------------------------------------------------------
# Special events
# ---------------------------------------------------------------------------
def random_event_interval():
    """Random wait (seconds) before the next event's warning."""
    return random.uniform(EVENT_MIN_INTERVAL, EVENT_MAX_INTERVAL)


def event_is_active(state, kind):
    """Return True if the given event is happening right now (not just warned)."""
    return state.event_phase == EVENT_PHASE_ACTIVE and state.event_kind == kind


def start_event(state):
    """Start the warned event. A storm picks a random wind direction. A meteor shower cancels
    the pending normal rock warnings, so only meteors appear (rocks already falling go on)."""
    state.event_phase = EVENT_PHASE_ACTIVE
    if state.event_kind == EVENT_STORM:
        state.event_time_left = STORM_DURATION
        angle = random.uniform(0, 2 * math.pi)
        state.wind_x = math.cos(angle) * STORM_WIND_FORCE
        state.wind_y = math.sin(angle) * STORM_WIND_FORCE
    else:
        state.event_time_left = METEOR_SHOWER_DURATION
        state.rock_warnings = []
        state.rock_spawn_timer = 0  # the first meteor warning appears right away


def update_events(state, dt):
    """From EVENT_START_LEVEL on, run the event cycle (only one event at a time):
    wait a random interval -> warning (EVENT_WARNING_TIME) -> event -> breather -> wait again."""
    if state.event_phase == EVENT_PHASE_IDLE:
        if state.level < EVENT_START_LEVEL:
            return
        state.event_timer -= dt
        if state.event_timer <= 0:
            state.event_kind = random.choice(list(EVENT_NAMES))
            state.event_phase = EVENT_PHASE_WARNING
            state.event_time_left = EVENT_WARNING_TIME
        return

    state.event_time_left -= dt
    if state.event_time_left > 0:
        return
    if state.event_phase == EVENT_PHASE_WARNING:
        start_event(state)
    elif state.event_phase == EVENT_PHASE_ACTIVE:
        state.event_phase = EVENT_PHASE_BREATHER
        state.event_kind = ""
        state.event_time_left = BREATHER_DURATION
        state.wind_x = 0
        state.wind_y = 0
    else:  # breather over
        state.event_phase = EVENT_PHASE_IDLE
        state.event_timer = random_event_interval()


# ---------------------------------------------------------------------------
# Collisions and lives
# ---------------------------------------------------------------------------
def lose_life(state):
    """Take one life, break the combo and start invulnerability. With 0 lives the rover is destroyed
    (the high score is saved if it was beaten) and the game over screen comes after GAME_OVER_DELAY."""
    state.lives -= 1
    state.invulnerable_time = INVULNERABILITY_SECONDS
    break_combo(state)
    if state.lives <= 0:
        state.rover_destroyed = True
        state.game_over_delay_left = GAME_OVER_DELAY
        if state.high_score > state.record_at_start:
            save_high_score(state.high_score)


def check_collisions(state, dt):
    """If a rock or a drone touches the rover (and it is not invulnerable), it breaks or explodes.
    Without shield a life is lost and the hit effects start; with shield the rover takes no damage."""
    if state.invulnerable_time > 0:
        state.invulnerable_time = max(0, state.invulnerable_time - dt)
        return
    shielded = POWERUP_SHIELD in state.active_powerups

    for rock in list(state.rocks):
        if rover_touches(state, rock["x"], rock["y"], rock["radius"]):
            state.rocks.remove(rock)
            break_rock(state, rock)
            if not shielded:
                lose_life(state)
                start_hit_effects(state)
                return
    for drone in list(state.drones):
        if rover_touches(state, drone["x"], drone["y"], DRONE_RADIUS):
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
    for upgrade_id, info in UPGRADES.items():
        if upgrade_level(state, upgrade_id) >= info["max_level"]:
            continue
        if upgrade_id == UPGRADE_REPAIR and state.lives >= MAX_LIVES:
            continue
        available.append(upgrade_id)
    return available


def open_upgrade_screen(state):
    """If an upgrade is pending, freeze the game on the UPGRADE screen with up to
    UPGRADE_CHOICES_COUNT different random upgrades. With nothing left to offer, it is skipped."""
    while state.upgrades_pending > 0 and state.screen == PLAYING:
        state.upgrades_pending -= 1
        available = available_upgrades(state)
        if available:
            state.upgrade_choices = random.sample(available, min(UPGRADE_CHOICES_COUNT, len(available)))
            state.screen = UPGRADE


# ---------------------------------------------------------------------------
# Discrete actions (will become ROS services)
# ---------------------------------------------------------------------------
def reset_game(state):
    """Reset every field of the game state to its default and start playing. The high score is kept."""
    fresh = GameState(screen=PLAYING, high_score=state.high_score, record_at_start=state.high_score)
    for f in fields(GameState):
        setattr(state, f.name, getattr(fresh, f.name))
    spawn_sample(state)


def toggle_pause(state):
    """Switch between PLAYING and PAUSED."""
    if state.screen == PLAYING:
        state.screen = PAUSED
    elif state.screen == PAUSED:
        state.screen = PLAYING


def powerup_duration(state):
    """Seconds a power-up lasts (POWERUP_DURATION_SECONDS, longer with the Batteries upgrade)."""
    return POWERUP_DURATION_SECONDS + upgrade_level(state, UPGRADE_BATTERIES) * BATTERIES_SECONDS_PER_LEVEL


def activate_powerup(state, kind):
    """Activate a power-up (POWERUP_SHIELD or POWERUP_TURBO) for powerup_duration() seconds."""
    state.active_powerups[kind] = powerup_duration(state)


def select_upgrade(state, upgrade_id):
    """Apply one of the offered upgrades (it raises its level by one; Repair also gives a life).
    Then show the next pending upgrade screen, or go back to playing.
    Returns False (and does nothing) if that upgrade is not being offered right now."""
    if state.screen != UPGRADE or upgrade_id not in state.upgrade_choices:
        return False
    state.upgrades[upgrade_id] = upgrade_level(state, upgrade_id) + 1
    if upgrade_id == UPGRADE_REPAIR:
        state.lives = min(MAX_LIVES, state.lives + 1)
    state.upgrade_choices = []
    state.screen = PLAYING
    open_upgrade_screen(state)
    return True


# ---------------------------------------------------------------------------
# Drawing
# ---------------------------------------------------------------------------
# --- Interface helpers: fonts, outlined text, panels and animations ---
text_image_cache = {}  # (text, font, color) -> rendered outlined text (a drawing resource, not game state)


def load_fonts():
    """One font per FONT_SIZES entry: the first thick system font found in FONT_NAMES or, if none
    exists, pygame's default font in bold (a bit bigger, because it looks smaller)."""
    found = pygame.font.match_font(FONT_NAMES) is not None
    scale = 1 if found else FONT_FALLBACK_SCALE
    return {name: pygame.font.SysFont(FONT_NAMES, int(size * scale), bold=not found)
            for name, size in FONT_SIZES.items()}


def outlined_text_image(text, font, color):
    """Text rendered fat and cartoony: a thick dark outline all around plus extra outline below
    (a small 3D depth). Results are cached, since the same texts are drawn every frame."""
    key = (text, id(font), color)
    image = text_image_cache.get(key)
    if image is not None:
        return image
    if len(text_image_cache) >= TEXT_CACHE_MAX:
        text_image_cache.clear()
    outline = max(TEXT_OUTLINE_MIN, round(font.get_height() * TEXT_OUTLINE_FRACTION))
    shadow = round(outline * TEXT_SHADOW_FRACTION)
    body = font.render(text, True, color)
    edge = font.render(text, True, OUTLINE_COLOR)
    ring = pygame.Surface((body.get_width() + 2 * outline, body.get_height() + 2 * outline), pygame.SRCALPHA)
    for dx in range(-outline, outline + 1):
        for dy in range(-outline, outline + 1):
            if dx * dx + dy * dy <= outline * outline:
                ring.blit(edge, (outline + dx, outline + dy))
    image = pygame.Surface((ring.get_width(), ring.get_height() + shadow), pygame.SRCALPHA)
    image.blit(ring, (0, shadow))
    image.blit(ring, (0, 0))
    image.blit(body, (outline, outline))
    text_image_cache[key] = image
    return image


def animated_image(image, scale, alpha):
    """Copy of an image scaled and faded, or None when it would not be seen."""
    if scale <= 0 or alpha <= 0:
        return None
    if scale != 1:
        size = (round(image.get_width() * scale), round(image.get_height() * scale))
        if size[0] <= 0 or size[1] <= 0:
            return None
        image = pygame.transform.smoothscale(image, size)
    if alpha < OPAQUE_ALPHA:
        image = image.copy()
        image.set_alpha(int(alpha))
    return image


def blit_animated(surface, image, position, anchor="center", scale=1, alpha=OPAQUE_ALPHA):
    """Draw an image scaled (around its anchor point) and faded. Returns its rectangle, or None if not drawn."""
    image = animated_image(image, scale, alpha)
    if image is None:
        return None
    rect = image.get_rect(**{anchor: (round(position[0]), round(position[1]))})
    surface.blit(image, rect)
    return rect


def draw_outlined_text(surface, text, font, color, position, anchor="center", scale=1, alpha=OPAQUE_ALPHA):
    """Draw fat outlined text placed by one of its rectangle's anchors ("center", "midleft"...).
    It can be scaled and faded for animations. Returns its rectangle (None if not drawn)."""
    return blit_animated(surface, outlined_text_image(text, font, color), position, anchor, scale, alpha)


def draw_plain_text(surface, text, font, color, center):
    """Draw text without an outline (for dark text on light panels), centered at a point."""
    rendered = font.render(text, True, color)
    surface.blit(rendered, rendered.get_rect(center=(round(center[0]), round(center[1]))))


def wrap_text(text, font, max_width):
    """Split a text into lines no wider than max_width pixels (words are never cut)."""
    lines, line = [], ""
    for word in text.split():
        candidate = f"{line} {word}".strip()
        if line and font.size(candidate)[0] > max_width:
            lines.append(line)
            line = word
        else:
            line = candidate
    if line:
        lines.append(line)
    return lines


def mix_color(color, other, amount):
    """Color moved toward another color by amount (0 = unchanged, 1 = the other color)."""
    return tuple(round(c + (o - c) * amount) for c, o in zip(color, other))


def pop_scale(elapsed):
    """Bounce-in scale: grows from 0, gets a bit too big (POP_OVERSHOOT) and settles at 1 after POP_SECONDS."""
    if elapsed <= 0:
        return 0
    if elapsed >= POP_SECONDS:
        return 1
    t = elapsed / POP_SECONDS - 1
    return 1 + (POP_OVERSHOOT + 1) * t ** 3 + POP_OVERSHOOT * t ** 2


def fade_alpha(time_left):
    """Opacity of a message that fades out during its last FADE_SECONDS."""
    return OPAQUE_ALPHA * max(0, min(1, time_left / FADE_SECONDS))


def pulse(seconds):
    """Scale of a softly pulsing text (1 +/- PULSE_AMOUNT, PULSE_FREQUENCY times per second)."""
    return 1 + PULSE_AMOUNT * math.sin(2 * math.pi * PULSE_FREQUENCY * seconds)


def draw_panel(surface, rect, color, dark, radius=PANEL_CORNER_RADIUS, depth=PANEL_DEPTH, outline_width=OUTLINE_WIDTH):
    """Rounded cartoon panel: thick outline, a dark "thickness" below it (like the terrain's cliff)
    and a thin lit band along its top."""
    base = rect.copy()
    base.height += depth
    pygame.draw.rect(surface, OUTLINE_COLOR, base.inflate(outline_width * 2, outline_width * 2),
                     border_radius=radius + outline_width)
    pygame.draw.rect(surface, dark, base, border_radius=radius)
    pygame.draw.rect(surface, color, rect, border_radius=radius)
    shine = pygame.Rect(rect.left + radius, rect.top + PANEL_SHINE_INSET, rect.width - 2 * radius, PANEL_SHINE_HEIGHT)
    if shine.width > 0:
        pygame.draw.rect(surface, mix_color(color, COLOR_HIGHLIGHT, PANEL_SHINE_MIX), shine,
                         border_radius=PANEL_SHINE_HEIGHT)


def new_panel_image(width, height, color=COLOR_PANEL, dark=COLOR_PANEL_DARK):
    """Transparent surface with a panel drawn on it (so the whole panel can bounce in).
    Returns the surface and the panel's rectangle inside it."""
    image = pygame.Surface((width + OUTLINE_WIDTH * 2, height + PANEL_DEPTH + OUTLINE_WIDTH * 2), pygame.SRCALPHA)
    rect = pygame.Rect(OUTLINE_WIDTH, OUTLINE_WIDTH, width, height)
    draw_panel(image, rect, color, dark)
    return image, rect


def draw_overlay(surface):
    """Darken everything already drawn (the frozen game behind a menu)."""
    overlay = pygame.Surface(surface.get_size(), pygame.SRCALPHA)
    overlay.fill((*COLOR_OVERLAY, OVERLAY_ALPHA))
    surface.blit(overlay, (0, 0))


def keycap_width(label, font, height):
    """Width of a keyboard key drawn with the given label."""
    return max(height, font.size(label)[0] + 2 * KEYCAP_PADDING)


def draw_keycap(surface, label, font, center, height=KEYCAP_HEIGHT):
    """Draw a chunky yellow keyboard key with a dark label. Returns its rectangle."""
    rect = pygame.Rect(0, 0, keycap_width(label, font, height), height)
    rect.center = (round(center[0]), round(center[1]))
    draw_panel(surface, rect, COLOR_KEYCAP, COLOR_KEYCAP_DARK, KEYCAP_CORNER, KEYCAP_DEPTH, DETAIL_OUTLINE_WIDTH)
    draw_plain_text(surface, label, font, OUTLINE_COLOR, rect.center)
    return rect


def keys_width(labels, font):
    """Width of a row of keys."""
    return sum(keycap_width(label, font, KEYCAP_HEIGHT) for label in labels) + KEYCAP_GAP * (len(labels) - 1)


def draw_keys(surface, labels, font, left, y):
    """Draw a row of keys starting at x = left, centered at height y."""
    x = left
    for label in labels:
        width = keycap_width(label, font, KEYCAP_HEIGHT)
        draw_keycap(surface, label, font, (x + width / 2, y))
        x += width + KEYCAP_GAP


def draw_control_row(surface, labels, action, fonts, column_x, y):
    """Draw one line of a controls table: keys ending left of column_x and the action to its right."""
    left = column_x - KEY_COLUMN_GAP / 2 - keys_width(labels, fonts["small"])
    draw_keys(surface, labels, fonts["small"], left, y)
    draw_outlined_text(surface, action, fonts["medium"], COLOR_TEXT, (column_x + KEY_COLUMN_GAP / 2, y), "midleft")


def upgrade_key_labels():
    """Labels of the keys that pick each offered upgrade ("1", "2", "3")."""
    return [pygame.key.name(key).upper() for key in UPGRADE_KEYS]


# --- Cartoon drawing helpers (thick outline, two tones, small shine; light from the top-left) ---
def rotate_point(cx, cy, local_x, local_y, angle):
    """Screen position of a point given in an object's own frame (x forward, y to its right),
    for an object centered at (cx, cy) and turned by angle (radians)."""
    cos_a, sin_a = math.cos(angle), math.sin(angle)
    return cx + local_x * cos_a - local_y * sin_a, cy + local_x * sin_a + local_y * cos_a


def rounded_box_points(cx, cy, half_length, half_width, corner, angle, grow=0):
    """Polygon of a rounded rectangle centered at (cx, cy) and turned by angle (radians; its length
    points along the angle), with every side moved outward by grow pixels (negative shrinks it)."""
    radius = max(0, corner + grow)
    inner_x = max(0, half_length + grow - radius)
    inner_y = max(0, half_width + grow - radius)
    points = []
    for corner_x, corner_y, start in ((inner_x, inner_y, 0), (-inner_x, inner_y, 90),
                                      (-inner_x, -inner_y, 180), (inner_x, -inner_y, 270)):
        for step in range(ROUNDED_CORNER_STEPS + 1):
            a = math.radians(start + 90 * step / ROUNDED_CORNER_STEPS)
            points.append(rotate_point(cx, cy, corner_x + radius * math.cos(a), corner_y + radius * math.sin(a), angle))
    return points


def draw_highlight(surface, x, y, size):
    """Draw the small light shine at the top-left of an object of the given size centered at (x, y)."""
    width = max(2, size * HIGHLIGHT_SIZE)
    shine = pygame.Rect(0, 0, width, width / 2)
    shine.center = (x - size * HIGHLIGHT_POSITION, y - size * HIGHLIGHT_POSITION)
    pygame.draw.ellipse(surface, COLOR_HIGHLIGHT, shine)


def draw_toon_circle(surface, x, y, radius, light, dark, shine=True, outline_width=OUTLINE_WIDTH):
    """Draw a cartoon circle: outline, dark tone, lit tone moved toward the top-left (so the dark tone
    stays as a crescent at the bottom-right) and an optional shine."""
    pygame.draw.circle(surface, OUTLINE_COLOR, (x, y), radius + outline_width)
    pygame.draw.circle(surface, dark, (x, y), radius)
    shade = radius * SHADE_FRACTION
    pygame.draw.circle(surface, light, (x - shade / 2, y - shade / 2), radius - shade)
    if shine:
        draw_highlight(surface, x, y, radius)


def draw_toon_shape(surface, make_points, size, light, dark, outline_width=OUTLINE_WIDTH):
    """Draw any cartoon shape like draw_toon_circle (without the shine). make_points(grow) must return
    the shape's polygon grown outward by grow pixels; size is its half width."""
    pygame.draw.polygon(surface, OUTLINE_COLOR, make_points(outline_width))
    pygame.draw.polygon(surface, dark, make_points(0))
    shade = size * SHADE_FRACTION
    lit = [(px - shade / 2, py - shade / 2) for px, py in make_points(-shade)]
    pygame.draw.polygon(surface, light, lit)


def draw_outlined_polygon(surface, color, points, outline_width):
    """Fill a polygon and give it an even outline with round corners."""
    pygame.draw.polygon(surface, OUTLINE_COLOR, points, outline_width * 2)
    for point in points:
        pygame.draw.circle(surface, OUTLINE_COLOR, point, outline_width)
    pygame.draw.polygon(surface, color, points)


def scaled_shape(shape, x, y, size):
    """Points of a shape (given in units of its size) placed at (x, y)."""
    return [(x + px * size, y + py * size) for px, py in shape]


def draw_shadow(surface, x, y, width, lift=0):
    """Draw the semi-transparent shadow ellipse under an object of the given width centered at (x, y).
    Objects in the air (lift > 0) cast it further toward the bottom-right."""
    height = width * SHADOW_SQUASH
    shadow = pygame.Surface((int(width), int(height)), pygame.SRCALPHA)
    pygame.draw.ellipse(shadow, SHADOW_COLOR, shadow.get_rect())
    surface.blit(shadow, (x - width / 2 + SHADOW_OFFSET_X + lift, y + SHADOW_OFFSET_Y + lift))


def draw_glow(surface, x, y, radius, color):
    """Draw a soft neon glow (color includes alpha): a transparent disc with a stronger center."""
    radius = int(radius)
    glow = pygame.Surface((radius * 2, radius * 2), pygame.SRCALPHA)
    pygame.draw.circle(glow, color, (radius, radius), radius)
    stronger = (*color[:3], min(OPAQUE_ALPHA, color[3] * 2))
    pygame.draw.circle(glow, stronger, (radius, radius), radius * 2 // 3)
    surface.blit(glow, (x - radius, y - radius))


# --- Static art, prepared once at startup ---
def build_playfield_mask():
    """White rounded rectangle the size of the playfield, transparent outside the round corners.
    Multiplying a surface by it cuts that surface to the terrain's shape."""
    mask = pygame.Surface(PLAYFIELD_RECT.size, pygame.SRCALPHA)
    pygame.draw.rect(mask, MASK_OPAQUE, mask.get_rect(), border_radius=PLAYFIELD_CORNER_RADIUS)
    return mask


def draw_dune(ground, rng):
    """Draw one soft wavy dune: a cream band, thin at both ends, with a rust shadow just below it."""
    width, height = ground.get_size()
    length = rng.randint(TERRAIN_DUNE_LENGTH_MIN, TERRAIN_DUNE_LENGTH_MAX)
    start_x = rng.randint(-length // 2, width - length // 2)
    base_y = rng.randint(0, height)
    thickness = rng.randint(TERRAIN_DUNE_THICKNESS_MIN, TERRAIN_DUNE_THICKNESS_MAX)
    phase = rng.uniform(0, 2 * math.pi)
    top, bottom = [], []
    for step in range(TERRAIN_DUNE_STEPS + 1):
        t = step / TERRAIN_DUNE_STEPS
        x = start_x + t * length
        center_y = base_y + TERRAIN_DUNE_AMPLITUDE * math.sin(2 * math.pi * TERRAIN_DUNE_WAVES * t + phase)
        half = thickness / 2 * math.sin(math.pi * t)
        top.append((x, center_y - half))
        bottom.append((x, center_y + half))
    band = top + bottom[::-1]
    shadow = [(px + TERRAIN_DUNE_SHADOW_OFFSET / 2, py + TERRAIN_DUNE_SHADOW_OFFSET) for px, py in band]
    pygame.draw.polygon(ground, COLOR_TERRAIN_SHADOW, shadow)
    pygame.draw.polygon(ground, COLOR_TERRAIN_LIGHT, band)


def crater_oval(x, y, radius):
    """Rectangle of a squashed crater ellipse with the given radius, centered at (x, y)."""
    rect = pygame.Rect(0, 0, radius * 2, radius * 2 * TERRAIN_CRATER_SQUASH)
    rect.center = (x, y)
    return rect


def draw_crater(ground, rng):
    """Draw one crater: lit rim toward the top-left, deep bowl, inner wall lit at the bottom-right."""
    width, height = ground.get_size()
    radius = rng.randint(TERRAIN_CRATER_RADIUS_MIN, TERRAIN_CRATER_RADIUS_MAX)
    x = rng.randint(radius, width - radius)
    y = rng.randint(radius, height - radius)
    shade = radius * SHADE_FRACTION
    pygame.draw.ellipse(ground, COLOR_TERRAIN_LIGHT,
                        crater_oval(x - TERRAIN_CRATER_RIM / 2, y - TERRAIN_CRATER_RIM / 2, radius + TERRAIN_CRATER_RIM))
    pygame.draw.ellipse(ground, COLOR_TERRAIN_DEEP, crater_oval(x, y, radius))
    pygame.draw.ellipse(ground, COLOR_TERRAIN_SHADOW, crater_oval(x + shade / 2, y + shade / 2, radius - shade))


def build_terrain(playfield_mask):
    """Draw the whole static world once: indigo background with dots, the terrain block with its bottom
    thickness (rust cliff with a purple stratum) and the ground details: grain, dunes, craters, pebbles."""
    rng = random.Random(TERRAIN_SEED)
    world = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT))
    world.fill(COLOR_BACKGROUND)
    spacing = TERRAIN_BACKGROUND_DOT_SPACING
    for row, y in enumerate(range(0, SCREEN_HEIGHT, spacing)):
        for x in range(spacing // 2 * (row % 2), SCREEN_WIDTH, spacing):
            pygame.draw.circle(world, COLOR_BACKGROUND_DOT, (x, y), TERRAIN_BACKGROUND_DOT_RADIUS)

    block = PLAYFIELD_RECT.copy()
    block.height += PLAYFIELD_EDGE_THICKNESS
    pygame.draw.rect(world, OUTLINE_COLOR, block.inflate(OUTLINE_WIDTH * 2, OUTLINE_WIDTH * 2),
                     border_radius=PLAYFIELD_CORNER_RADIUS + OUTLINE_WIDTH)
    pygame.draw.rect(world, COLOR_TERRAIN_EDGE_DARK, block, border_radius=PLAYFIELD_CORNER_RADIUS)
    cliff = PLAYFIELD_RECT.copy()
    cliff.height += PLAYFIELD_EDGE_THICKNESS // 2
    pygame.draw.rect(world, COLOR_TERRAIN_EDGE, cliff, border_radius=PLAYFIELD_CORNER_RADIUS)
    pygame.draw.rect(world, OUTLINE_COLOR, PLAYFIELD_RECT.move(0, OUTLINE_WIDTH),
                     border_radius=PLAYFIELD_CORNER_RADIUS)  # dark seam between the top and the cliff

    ground = pygame.Surface(PLAYFIELD_RECT.size, pygame.SRCALPHA)
    ground.fill(COLOR_TERRAIN)
    width, height = ground.get_size()
    for _ in range(TERRAIN_SPECK_COUNT):
        color = rng.choice((COLOR_TERRAIN_LIGHT, COLOR_TERRAIN_SHADOW))
        pygame.draw.circle(ground, color, (rng.randrange(width), rng.randrange(height)), rng.randint(1, 2))
    for _ in range(TERRAIN_DUNE_COUNT):
        draw_dune(ground, rng)
    for _ in range(TERRAIN_CRATER_COUNT):
        draw_crater(ground, rng)
    for _ in range(TERRAIN_PEBBLE_COUNT):
        radius = rng.randint(TERRAIN_PEBBLE_RADIUS_MIN, TERRAIN_PEBBLE_RADIUS_MAX)
        x, y = rng.randrange(width), rng.randrange(height)
        pebble_shadow = pygame.Rect(0, 0, radius * 2 + TERRAIN_PEBBLE_OUTLINE_WIDTH * 2, radius)
        pebble_shadow.center = (x + radius / 2, y + radius)
        pygame.draw.ellipse(ground, COLOR_TERRAIN_SHADOW, pebble_shadow)
        draw_toon_circle(ground, x, y, radius, COLOR_PEBBLE, COLOR_PEBBLE_DARK, outline_width=TERRAIN_PEBBLE_OUTLINE_WIDTH)
    ground.blit(playfield_mask, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
    world.blit(ground, PLAYFIELD_RECT.topleft)
    return world


def build_storm_texture():
    """Tileable square of soft dust puffs in palette tones (each puff gets denser toward its center;
    puffs crossing an edge are also drawn on the opposite side, so the tiles join without seams)."""
    rng = random.Random(TERRAIN_SEED)
    size = STORM_TEXTURE_SIZE
    texture = pygame.Surface((size, size), pygame.SRCALPHA)
    for _ in range(STORM_PUFF_COUNT):
        color = rng.choice(STORM_PUFF_COLORS)
        radius = rng.randint(STORM_PUFF_RADIUS_MIN, STORM_PUFF_RADIUS_MAX)
        puff = pygame.Surface((radius * 2, radius * 2), pygame.SRCALPHA)
        for ring in range(STORM_PUFF_RINGS):
            alpha = STORM_PUFF_ALPHA * (ring + 1) // STORM_PUFF_RINGS
            pygame.draw.circle(puff, (*color, alpha), (radius, radius), radius * (STORM_PUFF_RINGS - ring) / STORM_PUFF_RINGS)
        x, y = rng.randrange(size), rng.randrange(size)
        for dx in (-size, 0, size):
            for dy in (-size, 0, size):
                texture.blit(puff, (x + dx - radius, y + dy - radius))
    return texture


def build_storm_clear_circle():
    """White square with a hole: fully clear inside STORM_VISIBILITY_RADIUS, fading back to opaque over
    STORM_EDGE_SOFTNESS pixels. Multiplying the dust by it opens the view around the rover."""
    outer = STORM_VISIBILITY_RADIUS + STORM_EDGE_SOFTNESS
    hole = pygame.Surface((outer * 2, outer * 2), pygame.SRCALPHA)
    hole.fill(MASK_OPAQUE)
    for radius in range(outer, STORM_VISIBILITY_RADIUS, -1):
        alpha = int(OPAQUE_ALPHA * (radius - STORM_VISIBILITY_RADIUS) / STORM_EDGE_SOFTNESS)
        pygame.draw.circle(hole, (*MASK_OPAQUE[:3], alpha), (outer, outer), radius)
    pygame.draw.circle(hole, MASK_CLEAR, (outer, outer), STORM_VISIBILITY_RADIUS)
    return hole


def build_art():
    """Prepare the static images once (they are drawing resources, not game state)."""
    playfield_mask = build_playfield_mask()
    return {
        "terrain": build_terrain(playfield_mask),
        "playfield_mask": playfield_mask,
        "storm_texture": build_storm_texture(),
        "storm_clear_circle": build_storm_clear_circle(),
        "world_layer": pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT)),  # the world is drawn here while it shakes
        "effects_layer": pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT), pygame.SRCALPHA),  # fading particles
    }


# --- World drawing ---
def draw_terrain(surface, state, art):
    """Draw the pre-built terrain, multiplied toward SUNSET_TINT as the sunset advances."""
    surface.blit(art["terrain"], (0, 0))
    if state.sunset > 0:
        tint = tuple(int(OPAQUE_ALPHA + (channel - OPAQUE_ALPHA) * state.sunset) for channel in SUNSET_TINT)
        surface.fill(tint, special_flags=pygame.BLEND_MULT)


def rover_hidden(state):
    """True once the rover has exploded, and while it blinks off during invulnerability."""
    if state.rover_destroyed:
        return True
    return state.invulnerable_time > 0 and int(state.invulnerable_time / BLINK_INTERVAL_SECONDS) % 2 == 1


def sample_visible(sample):
    """False while a golden sample blinks off during its last GOLDEN_SAMPLE_BLINK_TIME seconds."""
    return not (sample["golden"] and sample["time_left"] < GOLDEN_SAMPLE_BLINK_TIME
                and int(sample["time_left"] / GOLDEN_SAMPLE_BLINK_INTERVAL) % 2 == 1)


def draw_shadows(surface, state):
    """Draw every object's shadow first, so no shadow covers another object."""
    for sample in state.samples:
        if sample_visible(sample):
            scale = GOLDEN_SAMPLE_ART_SCALE if sample["golden"] else 1
            draw_shadow(surface, sample["x"], sample["y"], SAMPLE_ART_SIZE * 2 * scale)
    if state.powerup_kind != "":
        draw_shadow(surface, state.powerup_x, state.powerup_y, (POWERUP_RADIUS + POWERUP_ART_EXTRA) * 2)
    for rock in state.rocks:
        lift = FLYING_SHADOW_LIFT if rock["meteor"] else 0
        draw_shadow(surface, rock["x"], rock["y"], rock["radius"] * 2, lift)
    for drone in state.drones:
        draw_shadow(surface, drone["x"], drone["y"], (DRONE_ROTOR_DISTANCE + DRONE_ROTOR_RADIUS) * 2, FLYING_SHADOW_LIFT)
    if not rover_hidden(state):
        draw_shadow(surface, state.rover_x, state.rover_y, ROVER_ART_SHADOW_WIDTH)


def draw_rover(surface, state):
    """Draw the rover at its position and heading. It blinks while invulnerable and flashes after a hit."""
    if rover_hidden(state):
        return
    draw_rover_at(surface, state.rover_x, state.rover_y, state.rover_heading)
    if state.rover_flash_time_left > 0:
        draw_rover_flash(surface, state)


def draw_rover_flash(surface, state):
    """Draw a COLOR_ROVER_FLASH silhouette of the rover on top of it, fading out with the flash time."""
    canvas = pygame.Surface((ROVER_FLASH_CANVAS, ROVER_FLASH_CANVAS), pygame.SRCALPHA)
    middle = ROVER_FLASH_CANVAS / 2
    draw_rover_at(canvas, middle, middle, state.rover_heading)
    canvas.fill((0, 0, 0), special_flags=pygame.BLEND_RGB_MULT)  # every color to black, shape (alpha) kept
    canvas.fill(COLOR_ROVER_FLASH, special_flags=pygame.BLEND_RGB_ADD)
    blit_animated(surface, canvas, (state.rover_x, state.rover_y),
                  alpha=OPAQUE_ALPHA * state.rover_flash_time_left / ROVER_FLASH_DURATION)


def draw_rover_at(surface, x, y, heading):
    """Draw the cartoon rover seen from above, centered at (x, y) and turned to heading (degrees): four
    huge wheels, a purple body with a solar panel, cream side stripes, an orange front stripe, a camera
    head and headlights."""
    angle = math.radians(heading)

    def part(local_x, local_y):
        return rotate_point(x, y, local_x, local_y, angle)

    def box(local_x, local_y, half_length, half_width, corner):
        cx, cy = part(local_x, local_y)
        return lambda grow: rounded_box_points(cx, cy, half_length, half_width, corner, angle, grow)

    for wheel_x in (-ROVER_ART_WHEEL_X, ROVER_ART_WHEEL_X):
        for wheel_y in (-ROVER_ART_WHEEL_Y, ROVER_ART_WHEEL_Y):
            wheel = box(wheel_x, wheel_y, ROVER_ART_WHEEL_HALF_LENGTH, ROVER_ART_WHEEL_HALF_WIDTH,
                        ROVER_ART_WHEEL_CORNER)
            draw_toon_shape(surface, wheel, ROVER_ART_WHEEL_HALF_WIDTH, COLOR_ROVER_WHEEL, COLOR_ROVER_WHEEL_DARK)
            for tread in (-1, 0, 1):
                tread_x = wheel_x + tread * ROVER_ART_TREAD_SPACING
                start = part(tread_x, wheel_y - ROVER_ART_WHEEL_HALF_WIDTH * ROVER_ART_TREAD_LENGTH)
                end = part(tread_x, wheel_y + ROVER_ART_WHEEL_HALF_WIDTH * ROVER_ART_TREAD_LENGTH)
                pygame.draw.line(surface, OUTLINE_COLOR, start, end, DETAIL_OUTLINE_WIDTH)

    body = box(0, 0, ROVER_ART_HALF_LENGTH, ROVER_ART_HALF_WIDTH, ROVER_ART_CORNER)
    draw_toon_shape(surface, body, ROVER_ART_HALF_WIDTH, COLOR_ROVER, COLOR_ROVER_DARK)
    draw_highlight(surface, x, y, ROVER_ART_HALF_WIDTH)

    panel = box(ROVER_ART_PANEL_X, 0, ROVER_ART_PANEL_HALF_LENGTH, ROVER_ART_PANEL_HALF_WIDTH, ROVER_ART_PANEL_CORNER)
    draw_toon_shape(surface, panel, ROVER_ART_PANEL_HALF_WIDTH, COLOR_ROVER_PANEL, COLOR_ROVER_PANEL_DARK,
                    DETAIL_OUTLINE_WIDTH)
    for line_x in (-ROVER_ART_PANEL_HALF_LENGTH / 3, ROVER_ART_PANEL_HALF_LENGTH / 3):
        start = part(ROVER_ART_PANEL_X + line_x, -ROVER_ART_PANEL_HALF_WIDTH + DETAIL_OUTLINE_WIDTH)
        end = part(ROVER_ART_PANEL_X + line_x, ROVER_ART_PANEL_HALF_WIDTH - DETAIL_OUTLINE_WIDTH)
        pygame.draw.line(surface, COLOR_ROVER_PANEL_LINE, start, end)
    pygame.draw.line(surface, COLOR_ROVER_PANEL_LINE,
                     part(ROVER_ART_PANEL_X - ROVER_ART_PANEL_HALF_LENGTH + DETAIL_OUTLINE_WIDTH, 0),
                     part(ROVER_ART_PANEL_X + ROVER_ART_PANEL_HALF_LENGTH - DETAIL_OUTLINE_WIDTH, 0))

    for side in (-1, 1):
        stripe = box(0, side * ROVER_ART_STRIPE_Y, ROVER_ART_STRIPE_HALF_LENGTH, ROVER_ART_STRIPE_HALF_WIDTH,
                     ROVER_ART_STRIPE_HALF_WIDTH)
        pygame.draw.polygon(surface, COLOR_ROVER_STRIPE, stripe(0))
    front_stripe = box(ROVER_ART_FRONT_STRIPE_X, 0, ROVER_ART_STRIPE_HALF_WIDTH, ROVER_ART_FRONT_STRIPE_HALF_WIDTH,
                       ROVER_ART_STRIPE_HALF_WIDTH)
    pygame.draw.polygon(surface, COLOR_ROVER_ACCENT, front_stripe(0))

    head_x, head_y = part(ROVER_ART_HEAD_X, 0)
    draw_toon_circle(surface, head_x, head_y, ROVER_ART_HEAD_RADIUS, COLOR_ROVER_STRIPE, COLOR_ROVER_STRIPE_DARK,
                     outline_width=DETAIL_OUTLINE_WIDTH)
    pygame.draw.circle(surface, COLOR_ROVER_LENS, part(ROVER_ART_HEAD_X + ROVER_ART_LENS_OFFSET, 0),
                       ROVER_ART_LENS_RADIUS)

    for side in (-1, 1):
        light_x, light_y = part(ROVER_ART_HEADLIGHT_X, side * ROVER_ART_HEADLIGHT_Y)
        draw_toon_circle(surface, light_x, light_y, ROVER_ART_HEADLIGHT_RADIUS, COLOR_ROVER_HEADLIGHT,
                         COLOR_ROVER_ACCENT, outline_width=DETAIL_OUTLINE_WIDTH)


def draw_crystal(surface, x, y, size, light, dark, outline_width):
    """Draw one fat cartoon crystal centered at (x, y): lit left facet, dark right facet and a shine."""
    points = scaled_shape(CRYSTAL_SHAPE, x, y, size)
    top, upper_right, lower_right, bottom, lower_left, upper_left = points
    draw_outlined_polygon(surface, dark, points, outline_width)
    pygame.draw.polygon(surface, light, [top, bottom, lower_left, upper_left])
    pygame.draw.polygon(surface, COLOR_HIGHLIGHT, scaled_shape(CRYSTAL_SHINE, x, y, size))


def draw_sparkles(surface, x, y, anim_time):
    """Draw the golden sample's star sparkles, circling around it and twinkling."""
    for i in range(GOLDEN_SPARKLE_COUNT):
        turn = i / GOLDEN_SPARKLE_COUNT
        angle = math.radians(GOLDEN_SPARKLE_SPIN_SPEED * anim_time) + 2 * math.pi * turn
        twinkle = (1 + math.sin(2 * math.pi * (GOLDEN_SPARKLE_TWINKLE_FREQUENCY * anim_time + turn))) / 2
        sparkle_x = x + math.cos(angle) * GOLDEN_SPARKLE_DISTANCE
        sparkle_y = y + math.sin(angle) * GOLDEN_SPARKLE_DISTANCE
        pygame.draw.polygon(surface, COLOR_SPARKLE,
                            scaled_shape(SPARKLE_SHAPE, sparkle_x, sparkle_y, GOLDEN_SPARKLE_SIZE * twinkle))


def draw_samples(surface, state):
    """Draw every sample as a glowing cyan crystal cluster that pulses softly. Golden samples are
    bigger, golden and sparkle; they blink during their last GOLDEN_SAMPLE_BLINK_TIME seconds."""
    for sample in state.samples:
        if not sample_visible(sample):
            continue
        x, y = sample["x"], sample["y"]
        # The x position gives each sample its own pulse phase
        pulse = 1 + SAMPLE_PULSE_AMOUNT * math.sin(2 * math.pi * SAMPLE_PULSE_FREQUENCY * state.anim_time + x)
        if sample["golden"]:
            scale, light, dark, glow = GOLDEN_SAMPLE_ART_SCALE, COLOR_GOLDEN_SAMPLE, COLOR_GOLDEN_SAMPLE_DARK, \
                COLOR_GOLDEN_SAMPLE_GLOW
        else:
            scale, light, dark, glow = 1, COLOR_SAMPLE, COLOR_SAMPLE_DARK, COLOR_SAMPLE_GLOW
        size = SAMPLE_ART_SIZE * scale * pulse
        draw_glow(surface, x, y, SAMPLE_GLOW_RADIUS * scale * pulse, glow)
        for side_x, side_y, side_scale in CRYSTAL_SIDE_CRYSTALS:
            draw_crystal(surface, x + side_x * size, y + side_y * size, size * side_scale, light, dark,
                         DETAIL_OUTLINE_WIDTH)
        draw_crystal(surface, x, y, size, light, dark, OUTLINE_WIDTH)
        if sample["golden"]:
            draw_sparkles(surface, x, y, state.anim_time)


def draw_rock_warnings(surface, state):
    """Draw each rock warning as a triangle on the playfield's top edge, pointing down, as wide as its rock."""
    top = PLAYFIELD_RECT.top
    for warning in state.rock_warnings:
        x = warning["x"]
        r = warning["radius"]
        points = [(x - r, top), (x + r, top), (x, top + ROCK_WARNING_HEIGHT)]
        draw_outlined_polygon(surface, COLOR_ROCK_WARNING, points, DETAIL_OUTLINE_WIDTH)


def rock_points(x, y, radius, phase, grow):
    """Polygon of a fat, slightly lumpy rock centered at (x, y), grown outward by grow pixels."""
    points = []
    for i in range(ROCK_ART_POINTS):
        a = 2 * math.pi * i / ROCK_ART_POINTS
        r = radius * (1 + ROCK_LUMPINESS * math.sin(ROCK_LUMPS * a + phase)) + grow
        points.append((x + r * math.cos(a), y + r * math.sin(a)))
    return points


def draw_rock(surface, rock):
    """Draw a round cartoon rock with an outline, two tones, a few dents and a shine."""
    x, y, radius = rock["x"], rock["y"], rock["radius"]
    phase = x  # each rock column gets its own lumpy shape
    draw_toon_shape(surface, lambda grow: rock_points(x, y, radius, phase, grow), radius, COLOR_ROCK, COLOR_ROCK_DARK)
    for spot_x, spot_y, spot_radius in ROCK_SPOTS:
        pygame.draw.circle(surface, COLOR_ROCK_DARK, (x + spot_x * radius, y + spot_y * radius), spot_radius * radius)
    draw_highlight(surface, x, y, radius)


def flame_points(x, y, half_width, length):
    """Teardrop polygon: round bottom of half_width around (x, y) and a tip length pixels above."""
    points = [(x, y - length)]
    for step in range(FLAME_STEPS + 1):
        a = math.pi * step / FLAME_STEPS  # from the right side, around the bottom, to the left side
        points.append((x + half_width * math.cos(a), y + half_width * math.sin(a)))
    return points


def draw_meteor(surface, rock, anim_time):
    """Draw a meteor: a dark rock with a flickering fire trail above it (it falls downward)."""
    x, y, radius = rock["x"], rock["y"], rock["radius"]
    flicker = 1 + METEOR_FLICKER_AMOUNT * math.sin(2 * math.pi * METEOR_FLICKER_FREQUENCY * anim_time + x)
    length = radius * METEOR_TRAIL_LENGTH * flicker
    half_width = radius * METEOR_TRAIL_WIDTH
    pygame.draw.polygon(surface, OUTLINE_COLOR, flame_points(x, y, half_width + OUTLINE_WIDTH, length + OUTLINE_WIDTH))
    for color, scale in METEOR_FIRE_LAYERS:
        pygame.draw.polygon(surface, color, flame_points(x, y, half_width * scale, length * scale))
    draw_toon_circle(surface, x, y, radius, COLOR_METEOR, COLOR_METEOR_DARK)


def draw_rocks(surface, state):
    """Draw every rock (or meteor, during a meteor shower)."""
    for rock in state.rocks:
        if rock["meteor"]:
            draw_meteor(surface, rock, state.anim_time)
        else:
            draw_rock(surface, rock)


def draw_drone(surface, state, drone):
    """Draw a cartoon robot drone: four spinning rotors on struts, a round body and a red eye that
    looks at the rover and blinks."""
    x, y = drone["x"], drone["y"]
    spin = math.radians(DRONE_ROTOR_SPIN_SPEED * state.anim_time)
    for i in range(DRONE_ROTOR_COUNT):
        arm_angle = math.pi / DRONE_ROTOR_COUNT + 2 * math.pi * i / DRONE_ROTOR_COUNT  # diagonals
        rotor_x = x + math.cos(arm_angle) * DRONE_ROTOR_DISTANCE
        rotor_y = y + math.sin(arm_angle) * DRONE_ROTOR_DISTANCE
        pygame.draw.line(surface, OUTLINE_COLOR, (x, y), (rotor_x, rotor_y), DRONE_ARM_WIDTH)
        draw_toon_circle(surface, rotor_x, rotor_y, DRONE_ROTOR_RADIUS, COLOR_DRONE_ROTOR, COLOR_DRONE_ROTOR_DARK,
                         shine=False, outline_width=DETAIL_OUTLINE_WIDTH)
        blade_x = math.cos(spin + i) * DRONE_ROTOR_RADIUS
        blade_y = math.sin(spin + i) * DRONE_ROTOR_RADIUS
        pygame.draw.line(surface, COLOR_DRONE, (rotor_x - blade_x, rotor_y - blade_y),
                         (rotor_x + blade_x, rotor_y + blade_y), DETAIL_OUTLINE_WIDTH)
    draw_toon_circle(surface, x, y, DRONE_RADIUS, COLOR_DRONE, COLOR_DRONE_DARK)

    dx, dy = state.rover_x - x, state.rover_y - y
    distance = math.hypot(dx, dy)
    if distance > 0:
        dx, dy = dx / distance, dy / distance
    eye_x, eye_y = x + dx * DRONE_EYE_OFFSET, y + dy * DRONE_EYE_OFFSET
    light_on = int(state.anim_time / DRONE_LIGHT_BLINK_INTERVAL) % 2 == 0
    pygame.draw.circle(surface, OUTLINE_COLOR, (eye_x, eye_y), DRONE_EYE_RADIUS + DETAIL_OUTLINE_WIDTH)
    pygame.draw.circle(surface, COLOR_DRONE_LIGHT if light_on else COLOR_DRONE_LIGHT_OFF, (eye_x, eye_y),
                       DRONE_EYE_RADIUS)
    if light_on:
        draw_glow(surface, eye_x, eye_y, DRONE_EYE_RADIUS * DRONE_EYE_GLOW_SCALE, COLOR_DRONE_LIGHT_GLOW)
        draw_highlight(surface, eye_x, eye_y, DRONE_EYE_RADIUS)


def draw_drones(surface, state):
    """Draw every drone."""
    for drone in state.drones:
        draw_drone(surface, state, drone)


def draw_powerup(surface, state):
    """Draw the power-up waiting in the playfield as a round bobbing token with a clear icon:
    a shield (blue) or a lightning bolt (yellow, turbo)."""
    if state.powerup_kind == "":
        return
    bob = POWERUP_BOB_AMOUNT * math.sin(2 * math.pi * POWERUP_BOB_FREQUENCY * state.anim_time)
    draw_powerup_token(surface, state.powerup_kind, state.powerup_x, state.powerup_y + bob,
                       POWERUP_RADIUS + POWERUP_ART_EXTRA)


def draw_powerup_token(surface, kind, x, y, radius, outline_width=OUTLINE_WIDTH):
    """Draw a round power-up token with a cream ring and its icon (details get a thinner outline)."""
    light, dark, icon = POWERUP_ART[kind]
    detail_width = max(1, outline_width - 1)
    draw_toon_circle(surface, x, y, radius, light, dark, shine=False, outline_width=outline_width)
    pygame.draw.circle(surface, COLOR_TOKEN_ICON, (x, y), radius * POWERUP_RING_SIZE, detail_width)
    draw_outlined_polygon(surface, COLOR_TOKEN_ICON, scaled_shape(icon, x, y, radius * POWERUP_ICON_SIZE), detail_width)
    draw_highlight(surface, x, y, radius)


def draw_shield(surface, state):
    """Draw an outlined ring around the rover while the shield is active."""
    if POWERUP_SHIELD in state.active_powerups and not state.rover_destroyed:
        center = (state.rover_x, state.rover_y)
        pygame.draw.circle(surface, OUTLINE_COLOR, center, SHIELD_RING_RADIUS + OUTLINE_WIDTH,
                           SHIELD_RING_WIDTH + OUTLINE_WIDTH * 2)
        pygame.draw.circle(surface, COLOR_SHIELD, center, SHIELD_RING_RADIUS, SHIELD_RING_WIDTH)


# --- HUD (rover telemetry panel in the top margin) ---
def heart_points(x, y, size, grow=0):
    """Polygon of a heart centered at (x, y) with half width size, grown outward by about grow pixels."""
    scale = (size + grow) / HEART_CURVE_SIZE
    points = []
    for i in range(HEART_STEPS):
        t = 2 * math.pi * i / HEART_STEPS
        curve_x = HEART_CURVE_SIZE * math.sin(t) ** 3
        curve_y = -(13 * math.cos(t) - 5 * math.cos(2 * t) - 2 * math.cos(3 * t) - math.cos(4 * t))  # classic heart curve
        points.append((x + curve_x * scale, y + (curve_y + HEART_CURVE_CENTER_Y) * scale))
    return points


def badge_points(x, y, radius, grow=0):
    """Polygon of a round badge with a scalloped edge, grown outward by grow pixels."""
    points = []
    for i in range(LEVEL_BADGE_POINTS):
        a = 2 * math.pi * i / LEVEL_BADGE_POINTS
        r = radius * (1 + LEVEL_BADGE_SCALLOP_DEPTH * math.cos(LEVEL_BADGE_SCALLOPS * a)) + grow
        points.append((x + r * math.cos(a), y + r * math.sin(a)))
    return points


def draw_upgrade_icon(surface, upgrade_id, x, y, radius, outline_width):
    """Draw an upgrade's icon: a colored cartoon disc with its cream glyph."""
    light, dark = UPGRADE_COLORS[upgrade_id]
    draw_toon_circle(surface, x, y, radius, light, dark, shine=False, outline_width=outline_width)
    for shape in UPGRADE_ICONS[upgrade_id]:
        draw_outlined_polygon(surface, COLOR_TOKEN_ICON, scaled_shape(shape, x, y, radius * UPGRADE_ICON_SIZE),
                              max(1, outline_width - 1))


def draw_timer_bar(surface, rect, fraction, color):
    """Rounded bar that empties from right to left as fraction (0..1) goes down."""
    radius = rect.height // 2
    pygame.draw.rect(surface, OUTLINE_COLOR, rect.inflate(DETAIL_OUTLINE_WIDTH * 2, DETAIL_OUTLINE_WIDTH * 2),
                     border_radius=radius + DETAIL_OUTLINE_WIDTH)
    pygame.draw.rect(surface, COLOR_SLOT, rect, border_radius=radius)
    filled = rect.copy()
    filled.width = round(rect.width * max(0, min(1, fraction)))
    if filled.width > 0:
        pygame.draw.rect(surface, color, filled, border_radius=radius)
        shine = pygame.Rect(filled.left + radius, filled.top + DETAIL_OUTLINE_WIDTH, filled.width - 2 * radius,
                            DETAIL_OUTLINE_WIDTH)
        if shine.width > 0:
            pygame.draw.rect(surface, mix_color(color, COLOR_HIGHLIGHT, PANEL_SHINE_MIX * 2), shine)


def draw_timer_ring(surface, x, y, radius, fraction, color):
    """Round timer: a dark disc with a colored slice for the fraction (0..1) left, starting at the top.
    An icon drawn on top leaves only its outer ring visible."""
    pygame.draw.circle(surface, OUTLINE_COLOR, (x, y), radius + DETAIL_OUTLINE_WIDTH)
    pygame.draw.circle(surface, COLOR_SLOT, (x, y), radius)
    fraction = max(0, min(1, fraction))
    if fraction > 0:
        steps = max(2, math.ceil(TIMER_RING_STEPS * fraction))
        points = [(x, y)]
        for i in range(steps + 1):
            a = -math.pi / 2 + 2 * math.pi * fraction * i / steps
            points.append((x + radius * math.cos(a), y + radius * math.sin(a)))
        pygame.draw.polygon(surface, color, points)


def draw_level_badge(surface, level, fonts, x, y):
    """Yellow scalloped badge with "LV" and the level number."""
    draw_toon_shape(surface, lambda grow: badge_points(x, y, HUD_LEVEL_RADIUS, grow), HUD_LEVEL_RADIUS,
                    COLOR_LEVEL_BADGE, COLOR_LEVEL_BADGE_DARK, DETAIL_OUTLINE_WIDTH)
    draw_plain_text(surface, "LV", fonts["tiny"], OUTLINE_COLOR, (x, y - HUD_LEVEL_LABEL_OFFSET))
    draw_plain_text(surface, str(level), fonts["medium"], OUTLINE_COLOR, (x, y + HUD_LEVEL_LABEL_OFFSET / 2))


def draw_lives(surface, state, y):
    """One heart per life, plus empty hearts for the lives lost (out of STARTING_LIVES)."""
    for i in range(max(state.lives, STARTING_LIVES)):
        x = HUD_LIVES_X + i * HUD_LIFE_SPACING
        light, dark = (COLOR_HEART, COLOR_HEART_DARK) if i < state.lives else (COLOR_SLOT, COLOR_SLOT_DARK)
        draw_toon_shape(surface, lambda grow: heart_points(x, y, HUD_HEART_SIZE, grow), HUD_HEART_SIZE,
                        light, dark, DETAIL_OUTLINE_WIDTH)
        if i < state.lives:
            draw_highlight(surface, x, y, HUD_HEART_SIZE)


def draw_combo(surface, state, fonts, y):
    """While the combo is running: the big multiplier (x2, x3...) and a bar with the time left.
    With little time left, both turn orange-red and blink."""
    if state.combo_time_left <= 0:
        return
    fraction = state.combo_time_left / combo_timeout(state)
    color = COLOR_COMBO
    if fraction < COMBO_LOW_FRACTION:
        blink_on = int(state.anim_time / COMBO_LOW_BLINK_INTERVAL) % 2 == 0
        color = COLOR_COMBO_LOW if blink_on else COLOR_TEXT
    draw_outlined_text(surface, f"x{state.combo}", fonts["big"], color, (HUD_COMBO_X, y), "midleft")
    bar = pygame.Rect(HUD_COMBO_BAR_X, y - COMBO_BAR_HEIGHT // 2, COMBO_BAR_WIDTH, COMBO_BAR_HEIGHT)
    draw_timer_bar(surface, bar, fraction, color)


def draw_active_powerups(surface, state, y):
    """Each active power-up as its icon inside a ring that empties as its time runs out."""
    for i, (kind, seconds_left) in enumerate(state.active_powerups.items()):
        x = HUD_POWERUP_X + i * HUD_POWERUP_SPACING
        draw_timer_ring(surface, x, y, HUD_POWERUP_RING_RADIUS, seconds_left / powerup_duration(state),
                        POWERUP_ART[kind][0])
        draw_powerup_token(surface, kind, x, y, HUD_POWERUP_RADIUS, DETAIL_OUTLINE_WIDTH)


def draw_upgrade_icons(surface, state, fonts, y):
    """Each upgrade owned as a small icon with its level."""
    x = HUD_UPGRADE_X
    for upgrade_id in UPGRADES:
        level = upgrade_level(state, upgrade_id)
        if level == 0:
            continue
        draw_upgrade_icon(surface, upgrade_id, x, y, HUD_UPGRADE_RADIUS, DETAIL_OUTLINE_WIDTH)
        draw_outlined_text(surface, str(level), fonts["small"], COLOR_TEXT,
                           (x + HUD_UPGRADE_LEVEL_OFFSET, y + HUD_UPGRADE_LEVEL_OFFSET))
        x += HUD_UPGRADE_SPACING


def draw_hud(surface, state, fonts):
    """Telemetry panel in the top margin: level badge, score, best, lives, combo, power-ups and upgrades."""
    draw_panel(surface, HUD_RECT, COLOR_PANEL, COLOR_PANEL_DARK)
    y = HUD_RECT.centery
    draw_level_badge(surface, state.level, fonts, HUD_LEVEL_X, y)
    draw_outlined_text(surface, str(state.score), fonts["big"], COLOR_TEXT, (HUD_SCORE_X, y), "midleft")
    draw_outlined_text(surface, "BEST", fonts["tiny"], COLOR_TEXT_SOFT, (HUD_BEST_X, y - HUD_BEST_LABEL_OFFSET),
                       "midleft")
    draw_outlined_text(surface, str(state.high_score), fonts["small"], COLOR_TEXT_SOFT,
                       (HUD_BEST_X, y + HUD_BEST_LABEL_OFFSET / 2), "midleft")
    draw_lives(surface, state, y)
    draw_combo(surface, state, fonts, y)
    draw_active_powerups(surface, state, y)
    draw_upgrade_icons(surface, state, fonts, y)


# --- Animated messages ---
def draw_floating_texts(surface, state, fonts):
    """Draw every floating text at its position: it bounces in, grows a little while it rises
    (FLOATING_TEXT_GROWTH) and fades out at the end."""
    for text in state.floating_texts:
        font = fonts["title"] if text["big"] else fonts["medium"]
        elapsed = text["duration"] - text["time_left"]
        growth = 1 + FLOATING_TEXT_GROWTH * elapsed / text["duration"]
        draw_outlined_text(surface, text["text"], font, text["color"], (text["x"], text["y"]),
                           scale=pop_scale(elapsed) * growth, alpha=fade_alpha(text["time_left"]))


# --- Particles ---
def draw_particle(layer, particle):
    """Draw one particle on the transparent effects layer (colors with alpha are written as they are)."""
    x, y, size, color = particle["x"], particle["y"], particle["size"], particle["color"]
    life = particle["time_left"] / particle["duration"]  # 1 when it appears, 0 when it disappears
    angle = math.radians(particle["angle"])
    kind = particle["kind"]
    if kind == PARTICLE_DUST:
        radius = size * (1 + DUST_GROWTH * (1 - life))
        pygame.draw.circle(layer, (*color, int(DUST_ALPHA * life)), (x, y), radius)
    elif kind == PARTICLE_BLAST:
        radius = size * life
        pygame.draw.circle(layer, OUTLINE_COLOR, (x, y), radius + DETAIL_OUTLINE_WIDTH)
        pygame.draw.circle(layer, color, (x, y), radius)
    elif kind == PARTICLE_SPARK:
        points = [rotate_point(x, y, px * size * life, py * size * life, angle) for px, py in SPARKLE_SHAPE]
        pygame.draw.polygon(layer, OUTLINE_COLOR, points, DETAIL_OUTLINE_WIDTH)
        pygame.draw.polygon(layer, color, points)
    else:  # debris
        alpha = int(OPAQUE_ALPHA * min(1, life / DEBRIS_FADE_FRACTION))
        points = [(x + math.cos(corner + angle) * size * reach, y + math.sin(corner + angle) * size * reach)
                  for corner, reach in particle["shape"]]
        pygame.draw.polygon(layer, (*OUTLINE_COLOR, alpha), points, DETAIL_OUTLINE_WIDTH)
        pygame.draw.polygon(layer, (*color, alpha), points)


def draw_particles(surface, state, art, dust):
    """Draw the wheel dust (dust=True) or every other particle (dust=False) through the effects layer,
    so they can fade out."""
    selected = [p for p in state.particles if (p["kind"] == PARTICLE_DUST) == dust]
    if not selected:
        return
    layer = art["effects_layer"]
    layer.fill(MASK_CLEAR)
    for particle in selected:
        draw_particle(layer, particle)
    surface.blit(layer, (0, 0))


def draw_level_message(surface, state, fonts):
    """Draw the single "LEVEL X" message in the center: it bounces in, stays and fades out."""
    if state.level_message_time_left <= 0:
        return
    elapsed = LEVEL_MESSAGE_SECONDS - state.level_message_time_left
    draw_outlined_text(surface, f"LEVEL {state.level}", fonts["title"], COLOR_LEVEL_MESSAGE,
                       (PLAYFIELD_RECT.centerx, LEVEL_MESSAGE_Y),
                       scale=pop_scale(elapsed), alpha=fade_alpha(state.level_message_time_left))


def draw_storm(surface, state, art):
    """During a dust storm, cover the playfield with dust: a base color plus layers of puffs that drift
    with the wind at different speeds, and a soft clear circle around the rover."""
    if not event_is_active(state, EVENT_STORM):
        return
    dust = pygame.Surface(PLAYFIELD_RECT.size, pygame.SRCALPHA)
    dust.fill((*COLOR_STORM_DUST, STORM_DUST_ALPHA))
    texture = art["storm_texture"]
    size = STORM_TEXTURE_SIZE
    for layer, speed in enumerate(STORM_TEXTURE_SPEEDS):
        shift = layer * size // len(STORM_TEXTURE_SPEEDS)  # so the layers' puffs do not line up
        offset_x = int(state.wind_x * speed * state.anim_time + shift) % size
        offset_y = int(state.wind_y * speed * state.anim_time + shift) % size
        for x in range(offset_x - size, PLAYFIELD_RECT.width, size):
            for y in range(offset_y - size, PLAYFIELD_RECT.height, size):
                dust.blit(texture, (x, y))
    hole = art["storm_clear_circle"]
    hole_x = state.rover_x - PLAYFIELD_RECT.left - hole.get_width() / 2
    hole_y = state.rover_y - PLAYFIELD_RECT.top - hole.get_height() / 2
    dust.blit(hole, (hole_x, hole_y), special_flags=pygame.BLEND_RGBA_MULT)
    dust.blit(art["playfield_mask"], (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
    surface.blit(dust, PLAYFIELD_RECT.topleft)


def draw_hazard_stripes(surface, rect, offset):
    """Fill a rectangle with scrolling diagonal yellow and dark warning stripes."""
    surface.set_clip(rect)
    surface.fill(OUTLINE_COLOR, rect)
    period = EVENT_STRIPE_WIDTH * 2
    start = rect.left - rect.height - period + int(offset) % period
    for x in range(start, rect.right, period):
        pygame.draw.polygon(surface, COLOR_HAZARD, [(x, rect.bottom), (x + rect.height, rect.top),
                                                    (x + rect.height + EVENT_STRIPE_WIDTH, rect.top),
                                                    (x + EVENT_STRIPE_WIDTH, rect.bottom)])
    surface.set_clip(None)


def draw_warning_sign(surface, x, y, size, font):
    """Yellow outlined triangle with a "!"."""
    points = [(x, y - size), (x + size * 1.1, y + size * 0.8), (x - size * 1.1, y + size * 0.8)]
    draw_outlined_polygon(surface, COLOR_HAZARD, points, OUTLINE_WIDTH)
    draw_plain_text(surface, "!", font, OUTLINE_COLOR, (x, y + size * 0.2))


def draw_event_warning(surface, state, fonts):
    """While an event is being warned: a dark band with scrolling warning stripes, the event's name
    and the seconds left. It bounces in and fades out just before the event starts."""
    if state.event_phase != EVENT_PHASE_WARNING:
        return
    width = PLAYFIELD_RECT.width
    band = pygame.Surface((width, EVENT_BAND_HEIGHT), pygame.SRCALPHA)
    band.fill((*COLOR_EVENT_BAND, EVENT_BAND_ALPHA))
    offset = state.anim_time * EVENT_STRIPE_SCROLL_SPEED
    draw_hazard_stripes(band, pygame.Rect(0, 0, width, EVENT_STRIPE_HEIGHT), offset)
    draw_hazard_stripes(band, pygame.Rect(0, EVENT_BAND_HEIGHT - EVENT_STRIPE_HEIGHT, width, EVENT_STRIPE_HEIGHT),
                        -offset)
    center_x, center_y = width / 2, EVENT_BAND_HEIGHT / 2
    draw_outlined_text(band, EVENT_NAMES[state.event_kind], fonts["big"], COLOR_EVENT_WARNING,
                       (center_x, center_y + EVENT_TITLE_OFFSET_Y))
    draw_outlined_text(band, f"INCOMING IN {int(state.event_time_left) + 1}", fonts["small"], COLOR_TEXT_SOFT,
                       (center_x, center_y + EVENT_SUBTITLE_OFFSET_Y))
    for side in (-1, 1):
        draw_warning_sign(band, center_x + side * EVENT_SIGN_OFFSET_X, center_y, EVENT_SIGN_SIZE, fonts["medium"])

    elapsed = EVENT_WARNING_TIME - state.event_time_left
    surface.set_clip(PLAYFIELD_RECT)
    blit_animated(surface, band, (PLAYFIELD_RECT.centerx, EVENT_WARNING_Y),
                  scale=pop_scale(elapsed), alpha=fade_alpha(state.event_time_left))
    surface.set_clip(None)


def draw_world(surface, state, art, fonts):
    """Everything that shakes: terrain, objects, particles and floating texts."""
    draw_terrain(surface, state, art)
    surface.set_clip(PLAYFIELD_RECT)  # things entering or leaving appear and vanish at the playfield edges
    draw_shadows(surface, state)
    draw_samples(surface, state)
    draw_powerup(surface, state)
    draw_particles(surface, state, art, dust=True)  # wheel dust stays on the ground, under the objects
    draw_rocks(surface, state)
    draw_drones(surface, state)
    surface.set_clip(None)
    draw_rover(surface, state)  # not clipped: at a wall its big wheels may stick out a little
    draw_shield(surface, state)
    draw_particles(surface, state, art, dust=False)
    draw_storm(surface, state, art)
    surface.set_clip(PLAYFIELD_RECT)
    draw_rock_warnings(surface, state)  # above the dust, so rocks are always telegraphed
    surface.set_clip(None)
    draw_floating_texts(surface, state, fonts)


def draw_playing_screen(surface, state, art, fonts):
    """The world, moved by the screen shake, with the fixed messages and HUD on top."""
    offset = (round(state.shake_x), round(state.shake_y))
    if offset == (0, 0):
        draw_world(surface, state, art, fonts)
    else:
        world = art["world_layer"]
        draw_world(world, state, art, fonts)
        surface.fill(COLOR_BACKGROUND)
        surface.blit(world, offset)
    draw_level_message(surface, state, fonts)
    draw_event_warning(surface, state, fonts)
    draw_hud(surface, state, fonts)


# --- Menu screens (screen_time = seconds since the screen appeared, for the bounce-in animations) ---
def draw_big_rover(surface, x, y, heading):
    """Draw the rover (with its shadow) scaled up by START_ROVER_SCALE, centered at (x, y)."""
    canvas = pygame.Surface((START_ROVER_CANVAS, START_ROVER_CANVAS), pygame.SRCALPHA)
    middle = START_ROVER_CANVAS / 2
    draw_shadow(canvas, middle, middle, ROVER_ART_SHADOW_WIDTH)
    draw_rover_at(canvas, middle, middle, heading)
    blit_animated(surface, canvas, (x, y), scale=START_ROVER_SCALE)


def draw_start_screen(surface, art, fonts, screen_time):
    """Title with outline, the rover drawn big, a controls table and a pulsing "PRESS ANY KEY"."""
    surface.blit(art["terrain"], (0, 0))
    draw_overlay(surface)

    # Title: "MARS" in orange and "ROVER" in purple, bouncing in and bobbing softly
    mars = outlined_text_image("MARS", fonts["huge"], COLOR_ROVER_ACCENT)
    rover = outlined_text_image("ROVER", fonts["huge"], COLOR_ROVER)
    title = pygame.Surface((mars.get_width() + START_TITLE_WORD_GAP + rover.get_width(),
                            max(mars.get_height(), rover.get_height())), pygame.SRCALPHA)
    title.blit(mars, (0, 0))
    title.blit(rover, (mars.get_width() + START_TITLE_WORD_GAP, 0))
    bob = START_TITLE_BOB_AMOUNT * math.sin(2 * math.pi * START_TITLE_BOB_FREQUENCY * screen_time)
    blit_animated(surface, title, (SCREEN_WIDTH / 2, START_TITLE_Y + bob), scale=pop_scale(screen_time))
    draw_outlined_text(surface, "Collect crystals - dodge rocks and drones", fonts["medium"], COLOR_TEXT_SOFT,
                       (SCREEN_WIDTH / 2, START_SUBTITLE_Y))

    # The rover between a crystal and a golden crystal
    for side, light, dark, glow in ((-1, COLOR_SAMPLE, COLOR_SAMPLE_DARK, COLOR_SAMPLE_GLOW),
                                    (1, COLOR_GOLDEN_SAMPLE, COLOR_GOLDEN_SAMPLE_DARK, COLOR_GOLDEN_SAMPLE_GLOW)):
        x = SCREEN_WIDTH / 2 + side * START_CRYSTAL_OFFSET_X
        size = SAMPLE_ART_SIZE * START_CRYSTAL_SCALE * (1 + SAMPLE_PULSE_AMOUNT * math.sin(
            2 * math.pi * SAMPLE_PULSE_FREQUENCY * screen_time + side))
        draw_glow(surface, x, START_ROVER_Y, SAMPLE_GLOW_RADIUS * START_CRYSTAL_SCALE, glow)
        draw_crystal(surface, x, START_ROVER_Y, size, light, dark, OUTLINE_WIDTH)
    wobble = START_ROVER_WOBBLE * math.sin(2 * math.pi * START_ROVER_WOBBLE_FREQUENCY * screen_time)
    draw_big_rover(surface, SCREEN_WIDTH / 2, START_ROVER_Y, ROVER_START_HEADING + wobble)

    # Controls
    draw_panel(surface, START_CONTROLS_RECT, COLOR_PANEL, COLOR_PANEL_DARK)
    rows = [(["ARROWS", "WASD"], "DRIVE"), (["P", "ESC"], "PAUSE"), (upgrade_key_labels(), "PICK UPGRADE")]
    for i, (labels, action) in enumerate(rows):
        y = START_CONTROLS_RECT.top + START_CONTROLS_FIRST_ROW + i * START_CONTROLS_ROW_SPACING
        draw_control_row(surface, labels, action, fonts, START_CONTROLS_COLUMN_X, y)

    draw_outlined_text(surface, "PRESS ANY KEY", fonts["big"], COLOR_LEVEL_MESSAGE, (SCREEN_WIDTH / 2, START_PROMPT_Y),
                       scale=pulse(screen_time))


def draw_paused_screen(surface, state, art, fonts, screen_time):
    """The frozen game, darkened, with a central panel showing "PAUSED" and the controls."""
    draw_playing_screen(surface, state, art, fonts)
    draw_overlay(surface)
    image, panel = new_panel_image(*PAUSE_PANEL_SIZE)
    draw_outlined_text(image, "PAUSED", fonts["title"], COLOR_LEVEL_MESSAGE, (panel.centerx, panel.top + PAUSE_TITLE_Y))
    rows = [(["P", "ESC"], "RESUME"), (["ARROWS", "WASD"], "DRIVE")]
    for i, (labels, action) in enumerate(rows):
        draw_control_row(image, labels, action, fonts, panel.centerx,
                         panel.top + PAUSE_FIRST_ROW_Y + i * PAUSE_ROW_SPACING)
    blit_animated(surface, image, (SCREEN_WIDTH / 2, SCREEN_HEIGHT / 2), scale=pop_scale(screen_time))


def upgrade_card_image(state, upgrade_id, key_label, fonts, screen_time):
    """One rounded upgrade card: its key, icon, name, short description and level as stars
    (the star it would gain pulses)."""
    image, card = new_panel_image(CARD_WIDTH, CARD_HEIGHT, COLOR_CARD, COLOR_CARD_DARK)
    info = UPGRADES[upgrade_id]
    level = upgrade_level(state, upgrade_id)
    light, _ = UPGRADE_COLORS[upgrade_id]
    draw_keycap(image, key_label, fonts["big"], (card.centerx, card.top + CARD_KEY_Y), CARD_KEYCAP_HEIGHT)
    draw_upgrade_icon(image, upgrade_id, card.centerx, card.top + CARD_ICON_Y, CARD_ICON_RADIUS, OUTLINE_WIDTH)
    draw_outlined_text(image, info["name"].upper(), fonts["medium"], light, (card.centerx, card.top + CARD_NAME_Y))
    description = info["description"][0].upper() + info["description"][1:]
    for i, line in enumerate(wrap_text(description, fonts["small"], CARD_WIDTH - 2 * CARD_TEXT_MARGIN)):
        draw_plain_text(image, line, fonts["small"], OUTLINE_COLOR,
                        (card.centerx, card.top + CARD_DESCRIPTION_Y + i * CARD_LINE_SPACING))
    for star in range(info["max_level"]):
        x = card.centerx + (star - (info["max_level"] - 1) / 2) * CARD_STAR_SPACING
        size = CARD_STAR_SIZE
        if star < level:
            color = COLOR_LEVEL_BADGE
        elif star == level:
            color = COLOR_RECORD
            size *= pulse(screen_time)
        else:
            color = COLOR_STAR_EMPTY
        draw_outlined_polygon(image, color, scaled_shape(STAR_SHAPE, x, card.top + CARD_STARS_Y, size),
                              DETAIL_OUTLINE_WIDTH)
    return image


def draw_upgrade_screen(surface, state, art, fonts, screen_time):
    """The frozen game, darkened, with "LEVEL UP!" and one card per offered upgrade (keys 1, 2, 3).
    The cards bounce in one after another."""
    draw_playing_screen(surface, state, art, fonts)
    draw_overlay(surface)
    draw_outlined_text(surface, "LEVEL UP!", fonts["title"], COLOR_LEVEL_MESSAGE, (SCREEN_WIDTH / 2, LEVEL_UP_TITLE_Y),
                       scale=pop_scale(screen_time))
    draw_outlined_text(surface, "Choose an upgrade", fonts["medium"], COLOR_TEXT_SOFT,
                       (SCREEN_WIDTH / 2, LEVEL_UP_SUBTITLE_Y))
    labels = upgrade_key_labels()
    count = len(state.upgrade_choices)
    left = (SCREEN_WIDTH - count * CARD_WIDTH - (count - 1) * CARD_GAP) / 2
    for i, upgrade_id in enumerate(state.upgrade_choices):
        image = upgrade_card_image(state, upgrade_id, labels[i], fonts, screen_time)
        center = (left + i * (CARD_WIDTH + CARD_GAP) + CARD_WIDTH / 2, CARD_TOP + CARD_HEIGHT / 2)
        blit_animated(surface, image, center, scale=pop_scale(screen_time - (i + 1) * CARD_STAGGER_SECONDS))
    hint = "PRESS " + " / ".join(labels[:count]) + " TO CHOOSE"
    draw_outlined_text(surface, hint, fonts["big"], COLOR_TEXT, (SCREEN_WIDTH / 2, UPGRADE_HINT_Y),
                       scale=pulse(screen_time))


def draw_button(surface, rect, color, dark, labels, action, fonts):
    """Big rounded button showing its keys on top and its action below."""
    draw_panel(surface, rect, color, dark)
    draw_keys(surface, labels, fonts["small"], rect.centerx - keys_width(labels, fonts["small"]) / 2,
              rect.top + BUTTON_KEYS_Y)
    draw_outlined_text(surface, action, fonts["medium"], COLOR_TEXT, (rect.centerx, rect.top + BUTTON_LABEL_Y))


def draw_game_over_screen(surface, state, art, fonts, screen_time):
    """The final moment, darkened, with "GAME OVER" and a panel: final score, best, "NEW RECORD!"
    or the points that were missing, and the buttons to play again or exit."""
    draw_playing_screen(surface, state, art, fonts)
    draw_overlay(surface)
    draw_outlined_text(surface, "GAME OVER", fonts["huge"], COLOR_TITLE, (SCREEN_WIDTH / 2, GAME_OVER_TITLE_Y),
                       scale=pop_scale(screen_time))

    width, height = GAME_OVER_PANEL_SIZE
    image, panel = new_panel_image(width, height)
    center_x = panel.centerx
    draw_outlined_text(image, "FINAL SCORE", fonts["small"], COLOR_TEXT_SOFT,
                       (center_x, panel.top + GAME_OVER_SCORE_LABEL_Y))
    draw_outlined_text(image, str(state.score), fonts["title"], COLOR_TEXT, (center_x, panel.top + GAME_OVER_SCORE_Y))
    draw_outlined_text(image, f"BEST {state.high_score}", fonts["medium"], COLOR_TEXT_SOFT,
                       (center_x, panel.top + GAME_OVER_BEST_Y))
    if state.score > state.record_at_start:
        draw_outlined_text(image, "NEW RECORD!", fonts["big"], COLOR_RECORD, (center_x, panel.top + GAME_OVER_RECORD_Y),
                           scale=pulse(screen_time))
    else:
        missing = state.record_at_start - state.score + 1
        unit = "POINT" if missing == 1 else "POINTS"
        draw_outlined_text(image, f"{missing} {unit} SHORT OF THE RECORD", fonts["small"], COLOR_TEXT_SOFT,
                           (center_x, panel.top + GAME_OVER_RECORD_Y))

    button_width, button_height = GAME_OVER_BUTTON_SIZE
    buttons_left = center_x - button_width - GAME_OVER_BUTTON_GAP / 2
    play = pygame.Rect(buttons_left, panel.top + GAME_OVER_BUTTON_TOP, button_width, button_height)
    leave = play.move(button_width + GAME_OVER_BUTTON_GAP, 0)
    draw_button(image, play, COLOR_BUTTON_PLAY, COLOR_BUTTON_PLAY_DARK, ["R", "SPACE"], "PLAY AGAIN", fonts)
    draw_button(image, leave, COLOR_BUTTON_EXIT, COLOR_BUTTON_EXIT_DARK, ["ESC"], "EXIT", fonts)
    blit_animated(surface, image, (SCREEN_WIDTH / 2, GAME_OVER_PANEL_CENTER_Y),
                  scale=pop_scale(screen_time - GAME_OVER_PANEL_DELAY))


# ---------------------------------------------------------------------------
# Main loop
# ---------------------------------------------------------------------------
def update_screen_clock(screen_clock, state, dt):
    """Count the seconds since the current screen appeared (a new upgrade offer counts as a new
    screen). It only drives interface animations, so it is not part of the game state."""
    key = (state.screen, sum(state.upgrades.values()))
    if key != screen_clock["key"]:
        screen_clock["key"] = key
        screen_clock["time"] = 0.0
    else:
        screen_clock["time"] += dt


def main():
    pygame.init()
    surface = pygame.display.set_mode((SCREEN_WIDTH, SCREEN_HEIGHT))
    pygame.display.set_caption(WINDOW_TITLE)
    clock = pygame.time.Clock()
    fonts = load_fonts()
    art = build_art()  # terrain and dust images, drawn only once

    state = GameState(high_score=load_high_score())
    screen_clock = {"key": None, "time": 0.0}  # interface only: drives the menus' entry animations
    running = True

    while running:
        # Seconds since the last frame, capped so a slow frame never makes things jump
        dt = min(clock.tick(FPS) / MS_PER_SECOND, MAX_DT)

        # --- Events ---
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
            elif event.type == pygame.KEYDOWN:
                if state.screen in (START, GAME_OVER) and event.key == pygame.K_ESCAPE:
                    running = False
                elif state.screen == START:
                    reset_game(state)
                elif state.screen in (PLAYING, PAUSED) and event.key in (pygame.K_p, pygame.K_ESCAPE):
                    toggle_pause(state)
                elif state.screen == UPGRADE and event.key in UPGRADE_KEYS:
                    choice = UPGRADE_KEYS.index(event.key)
                    if choice < len(state.upgrade_choices):
                        select_upgrade(state, state.upgrade_choices[choice])
                elif state.screen == GAME_OVER and event.key in (pygame.K_r, pygame.K_SPACE):
                    reset_game(state)

        # --- Update ---
        # (PAUSED, UPGRADE and GAME_OVER update nothing, so every effect stays frozen there)
        if state.screen == PLAYING:
            update_screen_effects(state, dt)  # shake and flash keep going during the hit-stop
        if state.screen == PLAYING and state.hit_stop_time_left > 0:
            update_hit_stop(state, dt)  # everything else stays frozen for a moment
        elif state.screen == PLAYING and state.rover_destroyed:
            update_particles(state, dt)  # the explosion plays out over the frozen world
            update_floating_texts(state, dt)
            update_game_over_delay(state, dt)
        elif state.screen == PLAYING:
            command = read_keyboard_command()
            apply_command(state, command, dt)
            update_rover_heading(state, dt)
            spawn_wheel_dust(state, dt)
            apply_wind(state, dt)
            update_world_look(state, dt)
            update_events(state, dt)
            update_level_message(state, dt)
            update_combo(state, dt)
            update_samples(state, dt)
            update_magnet(state, dt)
            check_sample_collection(state)
            update_powerups(state, dt)
            update_rocks(state, dt)
            update_drones(state, dt)
            check_collisions(state, dt)
            update_near_misses(state)
            update_floating_texts(state, dt)
            update_particles(state, dt)
            open_upgrade_screen(state)  # only opens if a level up earned an upgrade this frame

        # --- Draw ---
        update_screen_clock(screen_clock, state, dt)
        screen_time = screen_clock["time"]
        if state.screen == START:
            draw_start_screen(surface, art, fonts, screen_time)
        elif state.screen == PLAYING:
            draw_playing_screen(surface, state, art, fonts)
        elif state.screen == PAUSED:
            draw_paused_screen(surface, state, art, fonts, screen_time)
        elif state.screen == UPGRADE:
            draw_upgrade_screen(surface, state, art, fonts, screen_time)
        elif state.screen == GAME_OVER:
            draw_game_over_screen(surface, state, art, fonts, screen_time)

        pygame.display.flip()

    pygame.quit()
    sys.exit()


if __name__ == "__main__":
    main()
