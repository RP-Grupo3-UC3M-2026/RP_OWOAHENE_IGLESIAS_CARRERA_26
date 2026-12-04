"""Mars Rover drawing: every screen, the HUD, the sprites, the terrain and the effects (pygame).

It only reads the GameState (never changes the game rules). The Renderer class at the end owns the
window, the fonts, the pre-built images and the menu animation clock.
"""

import functools
import math
import random

import pygame

from robot_info import config as cfg
from robot_info.game_logic import combo_timeout, event_is_active, powerup_duration, rotate_point, upgrade_level

# pygame rectangles built once from the config boxes (constants, not state)
PLAYFIELD_RECT = pygame.Rect(cfg.PLAYFIELD_RECT)
HUD_RECT = pygame.Rect(cfg.HUD_RECT)
START_CONTROLS_RECT = pygame.Rect(cfg.START_CONTROLS_RECT)


# ---------------------------------------------------------------------------
# Drawing
# ---------------------------------------------------------------------------
# --- Interface helpers: fonts, outlined text, panels and animations ---
def load_fonts():
    """One font per FONT_SIZES entry: the first thick system font found in FONT_NAMES or, if none
    exists, pygame's default font in bold (a bit bigger, because it looks smaller)."""
    found = pygame.font.match_font(cfg.FONT_NAMES) is not None
    scale = 1 if found else cfg.FONT_FALLBACK_SCALE
    return {name: pygame.font.SysFont(cfg.FONT_NAMES, int(size * scale), bold=not found)
            for name, size in cfg.FONT_SIZES.items()}


@functools.lru_cache(maxsize=cfg.TEXT_CACHE_MAX)
def outlined_text_image(text, font, color):
    """Text rendered fat and cartoony: a thick dark outline all around plus extra outline below
    (a small 3D depth). Results are cached (lru_cache), since the same texts are drawn every frame."""
    outline = max(cfg.TEXT_OUTLINE_MIN, round(font.get_height() * cfg.TEXT_OUTLINE_FRACTION))
    shadow = round(outline * cfg.TEXT_SHADOW_FRACTION)
    body = font.render(text, True, color)
    edge = font.render(text, True, cfg.OUTLINE_COLOR)
    ring = pygame.Surface((body.get_width() + 2 * outline, body.get_height() + 2 * outline), pygame.SRCALPHA)
    for dx in range(-outline, outline + 1):
        for dy in range(-outline, outline + 1):
            if dx * dx + dy * dy <= outline * outline:
                ring.blit(edge, (outline + dx, outline + dy))
    image = pygame.Surface((ring.get_width(), ring.get_height() + shadow), pygame.SRCALPHA)
    image.blit(ring, (0, shadow))
    image.blit(ring, (0, 0))
    image.blit(body, (outline, outline))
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
    if alpha < cfg.OPAQUE_ALPHA:
        image = image.copy()
        image.set_alpha(int(alpha))
    return image


def blit_animated(surface, image, position, anchor="center", scale=1, alpha=cfg.OPAQUE_ALPHA):
    """Draw an image scaled (around its anchor point) and faded. Returns its rectangle, or None if not drawn."""
    image = animated_image(image, scale, alpha)
    if image is None:
        return None
    rect = image.get_rect(**{anchor: (round(position[0]), round(position[1]))})
    surface.blit(image, rect)
    return rect


def draw_outlined_text(surface, text, font, color, position, anchor="center", scale=1, alpha=cfg.OPAQUE_ALPHA):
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
    if elapsed >= cfg.POP_SECONDS:
        return 1
    t = elapsed / cfg.POP_SECONDS - 1
    return 1 + (cfg.POP_OVERSHOOT + 1) * t ** 3 + cfg.POP_OVERSHOOT * t ** 2


def fade_alpha(time_left):
    """Opacity of a message that fades out during its last FADE_SECONDS."""
    return cfg.OPAQUE_ALPHA * max(0, min(1, time_left / cfg.FADE_SECONDS))


def pulse(seconds):
    """Scale of a softly pulsing text (1 +/- PULSE_AMOUNT, PULSE_FREQUENCY times per second)."""
    return 1 + cfg.PULSE_AMOUNT * math.sin(2 * math.pi * cfg.PULSE_FREQUENCY * seconds)


def draw_panel(surface, rect, color, dark, radius=cfg.PANEL_CORNER_RADIUS, depth=cfg.PANEL_DEPTH, outline_width=cfg.OUTLINE_WIDTH):
    """Rounded cartoon panel: thick outline, a dark "thickness" below it (like the terrain's cliff)
    and a thin lit band along its top."""
    base = rect.copy()
    base.height += depth
    pygame.draw.rect(surface, cfg.OUTLINE_COLOR, base.inflate(outline_width * 2, outline_width * 2),
                     border_radius=radius + outline_width)
    pygame.draw.rect(surface, dark, base, border_radius=radius)
    pygame.draw.rect(surface, color, rect, border_radius=radius)
    shine = pygame.Rect(rect.left + radius, rect.top + cfg.PANEL_SHINE_INSET, rect.width - 2 * radius, cfg.PANEL_SHINE_HEIGHT)
    if shine.width > 0:
        pygame.draw.rect(surface, mix_color(color, cfg.COLOR_HIGHLIGHT, cfg.PANEL_SHINE_MIX), shine,
                         border_radius=cfg.PANEL_SHINE_HEIGHT)


def new_panel_image(width, height, color=cfg.COLOR_PANEL, dark=cfg.COLOR_PANEL_DARK):
    """Transparent surface with a panel drawn on it (so the whole panel can bounce in).
    Returns the surface and the panel's rectangle inside it."""
    image = pygame.Surface((width + cfg.OUTLINE_WIDTH * 2, height + cfg.PANEL_DEPTH + cfg.OUTLINE_WIDTH * 2), pygame.SRCALPHA)
    rect = pygame.Rect(cfg.OUTLINE_WIDTH, cfg.OUTLINE_WIDTH, width, height)
    draw_panel(image, rect, color, dark)
    return image, rect


def draw_overlay(surface):
    """Darken everything already drawn (the frozen game behind a menu)."""
    overlay = pygame.Surface(surface.get_size(), pygame.SRCALPHA)
    overlay.fill((*cfg.COLOR_OVERLAY, cfg.OVERLAY_ALPHA))
    surface.blit(overlay, (0, 0))


def keycap_width(label, font, height):
    """Width of a keyboard key drawn with the given label."""
    return max(height, font.size(label)[0] + 2 * cfg.KEYCAP_PADDING)


def draw_keycap(surface, label, font, center, height=cfg.KEYCAP_HEIGHT):
    """Draw a chunky yellow keyboard key with a dark label. Returns its rectangle."""
    rect = pygame.Rect(0, 0, keycap_width(label, font, height), height)
    rect.center = (round(center[0]), round(center[1]))
    draw_panel(surface, rect, cfg.COLOR_KEYCAP, cfg.COLOR_KEYCAP_DARK, cfg.KEYCAP_CORNER, cfg.KEYCAP_DEPTH, cfg.DETAIL_OUTLINE_WIDTH)
    draw_plain_text(surface, label, font, cfg.OUTLINE_COLOR, rect.center)
    return rect


def keys_width(labels, font):
    """Width of a row of keys."""
    return sum(keycap_width(label, font, cfg.KEYCAP_HEIGHT) for label in labels) + cfg.KEYCAP_GAP * (len(labels) - 1)


def draw_keys(surface, labels, font, left, y):
    """Draw a row of keys starting at x = left, centered at height y."""
    x = left
    for label in labels:
        width = keycap_width(label, font, cfg.KEYCAP_HEIGHT)
        draw_keycap(surface, label, font, (x + width / 2, y))
        x += width + cfg.KEYCAP_GAP


def draw_control_row(surface, labels, action, fonts, column_x, y):
    """Draw one line of a controls table: keys ending left of column_x and the action to its right."""
    left = column_x - cfg.KEY_COLUMN_GAP / 2 - keys_width(labels, fonts["small"])
    draw_keys(surface, labels, fonts["small"], left, y)
    draw_outlined_text(surface, action, fonts["medium"], cfg.COLOR_TEXT, (column_x + cfg.KEY_COLUMN_GAP / 2, y), "midleft")


def upgrade_key_labels():
    """Labels of the control pad keys that pick each offered upgrade ("1", "2", "3")."""
    return list(cfg.UPGRADE_KEY_LABELS)


# --- Cartoon drawing helpers (thick outline, two tones, small shine; light from the top-left) ---

def rounded_box_points(cx, cy, half_length, half_width, corner, angle, grow=0):
    """Polygon of a rounded rectangle centered at (cx, cy) and turned by angle (radians; its length
    points along the angle), with every side moved outward by grow pixels (negative shrinks it)."""
    radius = max(0, corner + grow)
    inner_x = max(0, half_length + grow - radius)
    inner_y = max(0, half_width + grow - radius)
    points = []
    for corner_x, corner_y, start in ((inner_x, inner_y, 0), (-inner_x, inner_y, 90),
                                      (-inner_x, -inner_y, 180), (inner_x, -inner_y, 270)):
        for step in range(cfg.ROUNDED_CORNER_STEPS + 1):
            a = math.radians(start + 90 * step / cfg.ROUNDED_CORNER_STEPS)
            points.append(rotate_point(cx, cy, corner_x + radius * math.cos(a), corner_y + radius * math.sin(a), angle))
    return points


def draw_highlight(surface, x, y, size):
    """Draw the small light shine at the top-left of an object of the given size centered at (x, y)."""
    width = max(2, size * cfg.HIGHLIGHT_SIZE)
    shine = pygame.Rect(0, 0, width, width / 2)
    shine.center = (x - size * cfg.HIGHLIGHT_POSITION, y - size * cfg.HIGHLIGHT_POSITION)
    pygame.draw.ellipse(surface, cfg.COLOR_HIGHLIGHT, shine)


def draw_toon_circle(surface, x, y, radius, light, dark, shine=True, outline_width=cfg.OUTLINE_WIDTH):
    """Draw a cartoon circle: outline, dark tone, lit tone moved toward the top-left (so the dark tone
    stays as a crescent at the bottom-right) and an optional shine."""
    pygame.draw.circle(surface, cfg.OUTLINE_COLOR, (x, y), radius + outline_width)
    pygame.draw.circle(surface, dark, (x, y), radius)
    shade = radius * cfg.SHADE_FRACTION
    pygame.draw.circle(surface, light, (x - shade / 2, y - shade / 2), radius - shade)
    if shine:
        draw_highlight(surface, x, y, radius)


def draw_toon_shape(surface, make_points, size, light, dark, outline_width=cfg.OUTLINE_WIDTH):
    """Draw any cartoon shape like draw_toon_circle (without the shine). make_points(grow) must return
    the shape's polygon grown outward by grow pixels; size is its half width."""
    pygame.draw.polygon(surface, cfg.OUTLINE_COLOR, make_points(outline_width))
    pygame.draw.polygon(surface, dark, make_points(0))
    shade = size * cfg.SHADE_FRACTION
    lit = [(px - shade / 2, py - shade / 2) for px, py in make_points(-shade)]
    pygame.draw.polygon(surface, light, lit)


def draw_outlined_polygon(surface, color, points, outline_width):
    """Fill a polygon and give it an even outline with round corners."""
    pygame.draw.polygon(surface, cfg.OUTLINE_COLOR, points, outline_width * 2)
    for point in points:
        pygame.draw.circle(surface, cfg.OUTLINE_COLOR, point, outline_width)
    pygame.draw.polygon(surface, color, points)


def scaled_shape(shape, x, y, size):
    """Points of a shape (given in units of its size) placed at (x, y)."""
    return [(x + px * size, y + py * size) for px, py in shape]


def draw_shadow(surface, x, y, width, lift=0):
    """Draw the semi-transparent shadow ellipse under an object of the given width centered at (x, y).
    Objects in the air (lift > 0) cast it further toward the bottom-right."""
    height = width * cfg.SHADOW_SQUASH
    shadow = pygame.Surface((int(width), int(height)), pygame.SRCALPHA)
    pygame.draw.ellipse(shadow, cfg.SHADOW_COLOR, shadow.get_rect())
    surface.blit(shadow, (x - width / 2 + cfg.SHADOW_OFFSET_X + lift, y + cfg.SHADOW_OFFSET_Y + lift))


def draw_glow(surface, x, y, radius, color):
    """Draw a soft neon glow (color includes alpha): a transparent disc with a stronger center."""
    radius = int(radius)
    glow = pygame.Surface((radius * 2, radius * 2), pygame.SRCALPHA)
    pygame.draw.circle(glow, color, (radius, radius), radius)
    stronger = (*color[:3], min(cfg.OPAQUE_ALPHA, color[3] * 2))
    pygame.draw.circle(glow, stronger, (radius, radius), radius * 2 // 3)
    surface.blit(glow, (x - radius, y - radius))


# --- Static art, prepared once at startup ---
def build_playfield_mask():
    """White rounded rectangle the size of the playfield, transparent outside the round corners.
    Multiplying a surface by it cuts that surface to the terrain's shape."""
    mask = pygame.Surface(PLAYFIELD_RECT.size, pygame.SRCALPHA)
    pygame.draw.rect(mask, cfg.MASK_OPAQUE, mask.get_rect(), border_radius=cfg.PLAYFIELD_CORNER_RADIUS)
    return mask


def draw_dune(ground, rng):
    """Draw one soft wavy dune: a cream band, thin at both ends, with a rust shadow just below it."""
    width, height = ground.get_size()
    length = rng.randint(cfg.TERRAIN_DUNE_LENGTH_MIN, cfg.TERRAIN_DUNE_LENGTH_MAX)
    start_x = rng.randint(-length // 2, width - length // 2)
    base_y = rng.randint(0, height)
    thickness = rng.randint(cfg.TERRAIN_DUNE_THICKNESS_MIN, cfg.TERRAIN_DUNE_THICKNESS_MAX)
    phase = rng.uniform(0, 2 * math.pi)
    top, bottom = [], []
    for step in range(cfg.TERRAIN_DUNE_STEPS + 1):
        t = step / cfg.TERRAIN_DUNE_STEPS
        x = start_x + t * length
        center_y = base_y + cfg.TERRAIN_DUNE_AMPLITUDE * math.sin(2 * math.pi * cfg.TERRAIN_DUNE_WAVES * t + phase)
        half = thickness / 2 * math.sin(math.pi * t)
        top.append((x, center_y - half))
        bottom.append((x, center_y + half))
    band = top + bottom[::-1]
    shadow = [(px + cfg.TERRAIN_DUNE_SHADOW_OFFSET / 2, py + cfg.TERRAIN_DUNE_SHADOW_OFFSET) for px, py in band]
    pygame.draw.polygon(ground, cfg.COLOR_TERRAIN_SHADOW, shadow)
    pygame.draw.polygon(ground, cfg.COLOR_TERRAIN_LIGHT, band)


def crater_oval(x, y, radius):
    """Rectangle of a squashed crater ellipse with the given radius, centered at (x, y)."""
    rect = pygame.Rect(0, 0, radius * 2, radius * 2 * cfg.TERRAIN_CRATER_SQUASH)
    rect.center = (x, y)
    return rect


def draw_crater(ground, rng):
    """Draw one crater: lit rim toward the top-left, deep bowl, inner wall lit at the bottom-right."""
    width, height = ground.get_size()
    radius = rng.randint(cfg.TERRAIN_CRATER_RADIUS_MIN, cfg.TERRAIN_CRATER_RADIUS_MAX)
    x = rng.randint(radius, width - radius)
    y = rng.randint(radius, height - radius)
    shade = radius * cfg.SHADE_FRACTION
    pygame.draw.ellipse(ground, cfg.COLOR_TERRAIN_LIGHT,
                        crater_oval(x - cfg.TERRAIN_CRATER_RIM / 2, y - cfg.TERRAIN_CRATER_RIM / 2, radius + cfg.TERRAIN_CRATER_RIM))
    pygame.draw.ellipse(ground, cfg.COLOR_TERRAIN_DEEP, crater_oval(x, y, radius))
    pygame.draw.ellipse(ground, cfg.COLOR_TERRAIN_SHADOW, crater_oval(x + shade / 2, y + shade / 2, radius - shade))


def build_terrain(playfield_mask):
    """Draw the whole static world once: indigo background with dots, the terrain block with its bottom
    thickness (rust cliff with a purple stratum) and the ground details: grain, dunes, craters, pebbles."""
    rng = random.Random(cfg.TERRAIN_SEED)
    world = pygame.Surface((cfg.SCREEN_WIDTH, cfg.SCREEN_HEIGHT))
    world.fill(cfg.COLOR_BACKGROUND)
    spacing = cfg.TERRAIN_BACKGROUND_DOT_SPACING
    for row, y in enumerate(range(0, cfg.SCREEN_HEIGHT, spacing)):
        for x in range(spacing // 2 * (row % 2), cfg.SCREEN_WIDTH, spacing):
            pygame.draw.circle(world, cfg.COLOR_BACKGROUND_DOT, (x, y), cfg.TERRAIN_BACKGROUND_DOT_RADIUS)

    block = PLAYFIELD_RECT.copy()
    block.height += cfg.PLAYFIELD_EDGE_THICKNESS
    pygame.draw.rect(world, cfg.OUTLINE_COLOR, block.inflate(cfg.OUTLINE_WIDTH * 2, cfg.OUTLINE_WIDTH * 2),
                     border_radius=cfg.PLAYFIELD_CORNER_RADIUS + cfg.OUTLINE_WIDTH)
    pygame.draw.rect(world, cfg.COLOR_TERRAIN_EDGE_DARK, block, border_radius=cfg.PLAYFIELD_CORNER_RADIUS)
    cliff = PLAYFIELD_RECT.copy()
    cliff.height += cfg.PLAYFIELD_EDGE_THICKNESS // 2
    pygame.draw.rect(world, cfg.COLOR_TERRAIN_EDGE, cliff, border_radius=cfg.PLAYFIELD_CORNER_RADIUS)
    pygame.draw.rect(world, cfg.OUTLINE_COLOR, PLAYFIELD_RECT.move(0, cfg.OUTLINE_WIDTH),
                     border_radius=cfg.PLAYFIELD_CORNER_RADIUS)  # dark seam between the top and the cliff

    ground = pygame.Surface(PLAYFIELD_RECT.size, pygame.SRCALPHA)
    ground.fill(cfg.COLOR_TERRAIN)
    width, height = ground.get_size()
    for _ in range(cfg.TERRAIN_SPECK_COUNT):
        color = rng.choice((cfg.COLOR_TERRAIN_LIGHT, cfg.COLOR_TERRAIN_SHADOW))
        pygame.draw.circle(ground, color, (rng.randrange(width), rng.randrange(height)), rng.randint(1, 2))
    for _ in range(cfg.TERRAIN_DUNE_COUNT):
        draw_dune(ground, rng)
    for _ in range(cfg.TERRAIN_CRATER_COUNT):
        draw_crater(ground, rng)
    for _ in range(cfg.TERRAIN_PEBBLE_COUNT):
        radius = rng.randint(cfg.TERRAIN_PEBBLE_RADIUS_MIN, cfg.TERRAIN_PEBBLE_RADIUS_MAX)
        x, y = rng.randrange(width), rng.randrange(height)
        pebble_shadow = pygame.Rect(0, 0, radius * 2 + cfg.TERRAIN_PEBBLE_OUTLINE_WIDTH * 2, radius)
        pebble_shadow.center = (x + radius / 2, y + radius)
        pygame.draw.ellipse(ground, cfg.COLOR_TERRAIN_SHADOW, pebble_shadow)
        draw_toon_circle(ground, x, y, radius, cfg.COLOR_PEBBLE, cfg.COLOR_PEBBLE_DARK, outline_width=cfg.TERRAIN_PEBBLE_OUTLINE_WIDTH)
    ground.blit(playfield_mask, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
    world.blit(ground, PLAYFIELD_RECT.topleft)
    return world


def build_storm_texture():
    """Tileable square of soft dust puffs in palette tones (each puff gets denser toward its center;
    puffs crossing an edge are also drawn on the opposite side, so the tiles join without seams)."""
    rng = random.Random(cfg.TERRAIN_SEED)
    size = cfg.STORM_TEXTURE_SIZE
    texture = pygame.Surface((size, size), pygame.SRCALPHA)
    for _ in range(cfg.STORM_PUFF_COUNT):
        color = rng.choice(cfg.STORM_PUFF_COLORS)
        radius = rng.randint(cfg.STORM_PUFF_RADIUS_MIN, cfg.STORM_PUFF_RADIUS_MAX)
        puff = pygame.Surface((radius * 2, radius * 2), pygame.SRCALPHA)
        for ring in range(cfg.STORM_PUFF_RINGS):
            alpha = cfg.STORM_PUFF_ALPHA * (ring + 1) // cfg.STORM_PUFF_RINGS
            pygame.draw.circle(puff, (*color, alpha), (radius, radius), radius * (cfg.STORM_PUFF_RINGS - ring) / cfg.STORM_PUFF_RINGS)
        x, y = rng.randrange(size), rng.randrange(size)
        for dx in (-size, 0, size):
            for dy in (-size, 0, size):
                texture.blit(puff, (x + dx - radius, y + dy - radius))
    return texture


def build_storm_clear_circle():
    """White square with a hole: fully clear inside STORM_VISIBILITY_RADIUS, fading back to opaque over
    STORM_EDGE_SOFTNESS pixels. Multiplying the dust by it opens the view around the rover."""
    outer = cfg.STORM_VISIBILITY_RADIUS + cfg.STORM_EDGE_SOFTNESS
    hole = pygame.Surface((outer * 2, outer * 2), pygame.SRCALPHA)
    hole.fill(cfg.MASK_OPAQUE)
    for radius in range(outer, cfg.STORM_VISIBILITY_RADIUS, -1):
        alpha = int(cfg.OPAQUE_ALPHA * (radius - cfg.STORM_VISIBILITY_RADIUS) / cfg.STORM_EDGE_SOFTNESS)
        pygame.draw.circle(hole, (*cfg.MASK_OPAQUE[:3], alpha), (outer, outer), radius)
    pygame.draw.circle(hole, cfg.MASK_CLEAR, (outer, outer), cfg.STORM_VISIBILITY_RADIUS)
    return hole


def build_art():
    """Prepare the static images once (they are drawing resources, not game state)."""
    playfield_mask = build_playfield_mask()
    return {
        "terrain": build_terrain(playfield_mask),
        "playfield_mask": playfield_mask,
        "storm_texture": build_storm_texture(),
        "storm_clear_circle": build_storm_clear_circle(),
        "world_layer": pygame.Surface((cfg.SCREEN_WIDTH, cfg.SCREEN_HEIGHT)),  # the world is drawn here while it shakes
        "effects_layer": pygame.Surface((cfg.SCREEN_WIDTH, cfg.SCREEN_HEIGHT), pygame.SRCALPHA),  # fading particles
    }


# --- World drawing ---
def draw_terrain(surface, state, art):
    """Draw the pre-built terrain, multiplied toward SUNSET_TINT as the sunset advances."""
    surface.blit(art["terrain"], (0, 0))
    if state.sunset > 0:
        tint = tuple(int(cfg.OPAQUE_ALPHA + (channel - cfg.OPAQUE_ALPHA) * state.sunset) for channel in cfg.SUNSET_TINT)
        surface.fill(tint, special_flags=pygame.BLEND_MULT)


def rover_hidden(state):
    """True once the rover has exploded, and while it blinks off during invulnerability."""
    if state.rover_destroyed:
        return True
    return state.invulnerable_time > 0 and int(state.invulnerable_time / cfg.BLINK_INTERVAL_SECONDS) % 2 == 1


def sample_visible(sample):
    """False while a golden sample blinks off during its last GOLDEN_SAMPLE_BLINK_TIME seconds."""
    return not (sample["golden"] and sample["time_left"] < cfg.GOLDEN_SAMPLE_BLINK_TIME
                and int(sample["time_left"] / cfg.GOLDEN_SAMPLE_BLINK_INTERVAL) % 2 == 1)


def draw_shadows(surface, state):
    """Draw every object's shadow first, so no shadow covers another object."""
    for sample in state.samples:
        if sample_visible(sample):
            scale = cfg.GOLDEN_SAMPLE_ART_SCALE if sample["golden"] else 1
            draw_shadow(surface, sample["x"], sample["y"], cfg.SAMPLE_ART_SIZE * 2 * scale)
    if state.powerup_kind != "":
        draw_shadow(surface, state.powerup_x, state.powerup_y, (cfg.POWERUP_RADIUS + cfg.POWERUP_ART_EXTRA) * 2)
    for rock in state.rocks:
        lift = cfg.FLYING_SHADOW_LIFT if rock["meteor"] else 0
        draw_shadow(surface, rock["x"], rock["y"], rock["radius"] * 2, lift)
    for drone in state.drones:
        draw_shadow(surface, drone["x"], drone["y"], (cfg.DRONE_ROTOR_DISTANCE + cfg.DRONE_ROTOR_RADIUS) * 2, cfg.FLYING_SHADOW_LIFT)
    if not rover_hidden(state):
        draw_shadow(surface, state.rover_x, state.rover_y, cfg.ROVER_ART_SHADOW_WIDTH)


def draw_rover(surface, state):
    """Draw the rover at its position and heading. It blinks while invulnerable and flashes after a hit."""
    if rover_hidden(state):
        return
    draw_rover_at(surface, state.rover_x, state.rover_y, state.rover_heading, cfg.PLAYER_COLORS[state.player_color])
    if state.rover_flash_time_left > 0:
        draw_rover_flash(surface, state)


def draw_rover_flash(surface, state):
    """Draw a COLOR_ROVER_FLASH silhouette of the rover on top of it, fading out with the flash time."""
    canvas = pygame.Surface((cfg.ROVER_FLASH_CANVAS, cfg.ROVER_FLASH_CANVAS), pygame.SRCALPHA)
    middle = cfg.ROVER_FLASH_CANVAS / 2
    draw_rover_at(canvas, middle, middle, state.rover_heading)
    canvas.fill((0, 0, 0), special_flags=pygame.BLEND_RGB_MULT)  # every color to black, shape (alpha) kept
    canvas.fill(cfg.COLOR_ROVER_FLASH, special_flags=pygame.BLEND_RGB_ADD)
    blit_animated(surface, canvas, (state.rover_x, state.rover_y),
                  alpha=cfg.OPAQUE_ALPHA * state.rover_flash_time_left / cfg.ROVER_FLASH_DURATION)


def draw_rover_at(surface, x, y, heading, body_colors=(cfg.COLOR_ROVER, cfg.COLOR_ROVER_DARK)):
    """Draw the cartoon rover seen from above, centered at (x, y) and turned to heading (degrees): four
    huge wheels, a body (purple by default, body_colors = (light, dark)) with a solar panel, cream side
    stripes, an orange front stripe, a camera head and headlights."""
    angle = math.radians(heading)

    def part(local_x, local_y):
        return rotate_point(x, y, local_x, local_y, angle)

    def box(local_x, local_y, half_length, half_width, corner):
        cx, cy = part(local_x, local_y)
        return lambda grow: rounded_box_points(cx, cy, half_length, half_width, corner, angle, grow)

    for wheel_x in (-cfg.ROVER_ART_WHEEL_X, cfg.ROVER_ART_WHEEL_X):
        for wheel_y in (-cfg.ROVER_ART_WHEEL_Y, cfg.ROVER_ART_WHEEL_Y):
            wheel = box(wheel_x, wheel_y, cfg.ROVER_ART_WHEEL_HALF_LENGTH, cfg.ROVER_ART_WHEEL_HALF_WIDTH,
                        cfg.ROVER_ART_WHEEL_CORNER)
            draw_toon_shape(surface, wheel, cfg.ROVER_ART_WHEEL_HALF_WIDTH, cfg.COLOR_ROVER_WHEEL, cfg.COLOR_ROVER_WHEEL_DARK)
            for tread in (-1, 0, 1):
                tread_x = wheel_x + tread * cfg.ROVER_ART_TREAD_SPACING
                start = part(tread_x, wheel_y - cfg.ROVER_ART_WHEEL_HALF_WIDTH * cfg.ROVER_ART_TREAD_LENGTH)
                end = part(tread_x, wheel_y + cfg.ROVER_ART_WHEEL_HALF_WIDTH * cfg.ROVER_ART_TREAD_LENGTH)
                pygame.draw.line(surface, cfg.OUTLINE_COLOR, start, end, cfg.DETAIL_OUTLINE_WIDTH)

    body = box(0, 0, cfg.ROVER_ART_HALF_LENGTH, cfg.ROVER_ART_HALF_WIDTH, cfg.ROVER_ART_CORNER)
    draw_toon_shape(surface, body, cfg.ROVER_ART_HALF_WIDTH, *body_colors)
    draw_highlight(surface, x, y, cfg.ROVER_ART_HALF_WIDTH)

    panel = box(cfg.ROVER_ART_PANEL_X, 0, cfg.ROVER_ART_PANEL_HALF_LENGTH, cfg.ROVER_ART_PANEL_HALF_WIDTH, cfg.ROVER_ART_PANEL_CORNER)
    draw_toon_shape(surface, panel, cfg.ROVER_ART_PANEL_HALF_WIDTH, cfg.COLOR_ROVER_PANEL, cfg.COLOR_ROVER_PANEL_DARK,
                    cfg.DETAIL_OUTLINE_WIDTH)
    for line_x in (-cfg.ROVER_ART_PANEL_HALF_LENGTH / 3, cfg.ROVER_ART_PANEL_HALF_LENGTH / 3):
        start = part(cfg.ROVER_ART_PANEL_X + line_x, -cfg.ROVER_ART_PANEL_HALF_WIDTH + cfg.DETAIL_OUTLINE_WIDTH)
        end = part(cfg.ROVER_ART_PANEL_X + line_x, cfg.ROVER_ART_PANEL_HALF_WIDTH - cfg.DETAIL_OUTLINE_WIDTH)
        pygame.draw.line(surface, cfg.COLOR_ROVER_PANEL_LINE, start, end)
    pygame.draw.line(surface, cfg.COLOR_ROVER_PANEL_LINE,
                     part(cfg.ROVER_ART_PANEL_X - cfg.ROVER_ART_PANEL_HALF_LENGTH + cfg.DETAIL_OUTLINE_WIDTH, 0),
                     part(cfg.ROVER_ART_PANEL_X + cfg.ROVER_ART_PANEL_HALF_LENGTH - cfg.DETAIL_OUTLINE_WIDTH, 0))

    for side in (-1, 1):
        stripe = box(0, side * cfg.ROVER_ART_STRIPE_Y, cfg.ROVER_ART_STRIPE_HALF_LENGTH, cfg.ROVER_ART_STRIPE_HALF_WIDTH,
                     cfg.ROVER_ART_STRIPE_HALF_WIDTH)
        pygame.draw.polygon(surface, cfg.COLOR_ROVER_STRIPE, stripe(0))
    front_stripe = box(cfg.ROVER_ART_FRONT_STRIPE_X, 0, cfg.ROVER_ART_STRIPE_HALF_WIDTH, cfg.ROVER_ART_FRONT_STRIPE_HALF_WIDTH,
                       cfg.ROVER_ART_STRIPE_HALF_WIDTH)
    pygame.draw.polygon(surface, cfg.COLOR_ROVER_ACCENT, front_stripe(0))

    head_x, head_y = part(cfg.ROVER_ART_HEAD_X, 0)
    draw_toon_circle(surface, head_x, head_y, cfg.ROVER_ART_HEAD_RADIUS, cfg.COLOR_ROVER_STRIPE, cfg.COLOR_ROVER_STRIPE_DARK,
                     outline_width=cfg.DETAIL_OUTLINE_WIDTH)
    pygame.draw.circle(surface, cfg.COLOR_ROVER_LENS, part(cfg.ROVER_ART_HEAD_X + cfg.ROVER_ART_LENS_OFFSET, 0),
                       cfg.ROVER_ART_LENS_RADIUS)

    for side in (-1, 1):
        light_x, light_y = part(cfg.ROVER_ART_HEADLIGHT_X, side * cfg.ROVER_ART_HEADLIGHT_Y)
        draw_toon_circle(surface, light_x, light_y, cfg.ROVER_ART_HEADLIGHT_RADIUS, cfg.COLOR_ROVER_HEADLIGHT,
                         cfg.COLOR_ROVER_ACCENT, outline_width=cfg.DETAIL_OUTLINE_WIDTH)


def draw_crystal(surface, x, y, size, light, dark, outline_width):
    """Draw one fat cartoon crystal centered at (x, y): lit left facet, dark right facet and a shine."""
    points = scaled_shape(cfg.CRYSTAL_SHAPE, x, y, size)
    top, upper_right, lower_right, bottom, lower_left, upper_left = points
    draw_outlined_polygon(surface, dark, points, outline_width)
    pygame.draw.polygon(surface, light, [top, bottom, lower_left, upper_left])
    pygame.draw.polygon(surface, cfg.COLOR_HIGHLIGHT, scaled_shape(cfg.CRYSTAL_SHINE, x, y, size))


def draw_sparkles(surface, x, y, anim_time):
    """Draw the golden sample's star sparkles, circling around it and twinkling."""
    for i in range(cfg.GOLDEN_SPARKLE_COUNT):
        turn = i / cfg.GOLDEN_SPARKLE_COUNT
        angle = math.radians(cfg.GOLDEN_SPARKLE_SPIN_SPEED * anim_time) + 2 * math.pi * turn
        twinkle = (1 + math.sin(2 * math.pi * (cfg.GOLDEN_SPARKLE_TWINKLE_FREQUENCY * anim_time + turn))) / 2
        sparkle_x = x + math.cos(angle) * cfg.GOLDEN_SPARKLE_DISTANCE
        sparkle_y = y + math.sin(angle) * cfg.GOLDEN_SPARKLE_DISTANCE
        pygame.draw.polygon(surface, cfg.COLOR_SPARKLE,
                            scaled_shape(cfg.SPARKLE_SHAPE, sparkle_x, sparkle_y, cfg.GOLDEN_SPARKLE_SIZE * twinkle))


def draw_samples(surface, state):
    """Draw every sample as a glowing cyan crystal cluster that pulses softly. Golden samples are
    bigger, golden and sparkle; they blink during their last GOLDEN_SAMPLE_BLINK_TIME seconds."""
    for sample in state.samples:
        if not sample_visible(sample):
            continue
        x, y = sample["x"], sample["y"]
        # The x position gives each sample its own pulse phase
        pulse = 1 + cfg.SAMPLE_PULSE_AMOUNT * math.sin(2 * math.pi * cfg.SAMPLE_PULSE_FREQUENCY * state.anim_time + x)
        if sample["golden"]:
            scale, light, dark, glow = cfg.GOLDEN_SAMPLE_ART_SCALE, cfg.COLOR_GOLDEN_SAMPLE, cfg.COLOR_GOLDEN_SAMPLE_DARK, \
                cfg.COLOR_GOLDEN_SAMPLE_GLOW
        else:
            scale, light, dark, glow = 1, cfg.COLOR_SAMPLE, cfg.COLOR_SAMPLE_DARK, cfg.COLOR_SAMPLE_GLOW
        size = cfg.SAMPLE_ART_SIZE * scale * pulse
        draw_glow(surface, x, y, cfg.SAMPLE_GLOW_RADIUS * scale * pulse, glow)
        for side_x, side_y, side_scale in cfg.CRYSTAL_SIDE_CRYSTALS:
            draw_crystal(surface, x + side_x * size, y + side_y * size, size * side_scale, light, dark,
                         cfg.DETAIL_OUTLINE_WIDTH)
        draw_crystal(surface, x, y, size, light, dark, cfg.OUTLINE_WIDTH)
        if sample["golden"]:
            draw_sparkles(surface, x, y, state.anim_time)


def draw_rock_warnings(surface, state):
    """Draw each rock warning as a triangle on the playfield's top edge, pointing down, as wide as its rock."""
    top = PLAYFIELD_RECT.top
    for warning in state.rock_warnings:
        x = warning["x"]
        r = warning["radius"]
        points = [(x - r, top), (x + r, top), (x, top + cfg.ROCK_WARNING_HEIGHT)]
        draw_outlined_polygon(surface, cfg.COLOR_ROCK_WARNING, points, cfg.DETAIL_OUTLINE_WIDTH)


def rock_points(x, y, radius, phase, grow):
    """Polygon of a fat, slightly lumpy rock centered at (x, y), grown outward by grow pixels."""
    points = []
    for i in range(cfg.ROCK_ART_POINTS):
        a = 2 * math.pi * i / cfg.ROCK_ART_POINTS
        r = radius * (1 + cfg.ROCK_LUMPINESS * math.sin(cfg.ROCK_LUMPS * a + phase)) + grow
        points.append((x + r * math.cos(a), y + r * math.sin(a)))
    return points


def draw_rock(surface, rock):
    """Draw a round cartoon rock with an outline, two tones, a few dents and a shine."""
    x, y, radius = rock["x"], rock["y"], rock["radius"]
    phase = x  # each rock column gets its own lumpy shape
    draw_toon_shape(surface, lambda grow: rock_points(x, y, radius, phase, grow), radius, cfg.COLOR_ROCK, cfg.COLOR_ROCK_DARK)
    for spot_x, spot_y, spot_radius in cfg.ROCK_SPOTS:
        pygame.draw.circle(surface, cfg.COLOR_ROCK_DARK, (x + spot_x * radius, y + spot_y * radius), spot_radius * radius)
    draw_highlight(surface, x, y, radius)


def flame_points(x, y, half_width, length):
    """Teardrop polygon: round bottom of half_width around (x, y) and a tip length pixels above."""
    points = [(x, y - length)]
    for step in range(cfg.FLAME_STEPS + 1):
        a = math.pi * step / cfg.FLAME_STEPS  # from the right side, around the bottom, to the left side
        points.append((x + half_width * math.cos(a), y + half_width * math.sin(a)))
    return points


def draw_meteor(surface, rock, anim_time):
    """Draw a meteor: a dark rock with a flickering fire trail above it (it falls downward)."""
    x, y, radius = rock["x"], rock["y"], rock["radius"]
    flicker = 1 + cfg.METEOR_FLICKER_AMOUNT * math.sin(2 * math.pi * cfg.METEOR_FLICKER_FREQUENCY * anim_time + x)
    length = radius * cfg.METEOR_TRAIL_LENGTH * flicker
    half_width = radius * cfg.METEOR_TRAIL_WIDTH
    pygame.draw.polygon(surface, cfg.OUTLINE_COLOR, flame_points(x, y, half_width + cfg.OUTLINE_WIDTH, length + cfg.OUTLINE_WIDTH))
    for color, scale in cfg.METEOR_FIRE_LAYERS:
        pygame.draw.polygon(surface, color, flame_points(x, y, half_width * scale, length * scale))
    draw_toon_circle(surface, x, y, radius, cfg.COLOR_METEOR, cfg.COLOR_METEOR_DARK)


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
    spin = math.radians(cfg.DRONE_ROTOR_SPIN_SPEED * state.anim_time)
    for i in range(cfg.DRONE_ROTOR_COUNT):
        arm_angle = math.pi / cfg.DRONE_ROTOR_COUNT + 2 * math.pi * i / cfg.DRONE_ROTOR_COUNT  # diagonals
        rotor_x = x + math.cos(arm_angle) * cfg.DRONE_ROTOR_DISTANCE
        rotor_y = y + math.sin(arm_angle) * cfg.DRONE_ROTOR_DISTANCE
        pygame.draw.line(surface, cfg.OUTLINE_COLOR, (x, y), (rotor_x, rotor_y), cfg.DRONE_ARM_WIDTH)
        draw_toon_circle(surface, rotor_x, rotor_y, cfg.DRONE_ROTOR_RADIUS, cfg.COLOR_DRONE_ROTOR, cfg.COLOR_DRONE_ROTOR_DARK,
                         shine=False, outline_width=cfg.DETAIL_OUTLINE_WIDTH)
        blade_x = math.cos(spin + i) * cfg.DRONE_ROTOR_RADIUS
        blade_y = math.sin(spin + i) * cfg.DRONE_ROTOR_RADIUS
        pygame.draw.line(surface, cfg.COLOR_DRONE, (rotor_x - blade_x, rotor_y - blade_y),
                         (rotor_x + blade_x, rotor_y + blade_y), cfg.DETAIL_OUTLINE_WIDTH)
    draw_toon_circle(surface, x, y, cfg.DRONE_RADIUS, cfg.COLOR_DRONE, cfg.COLOR_DRONE_DARK)

    dx, dy = state.rover_x - x, state.rover_y - y
    distance = math.hypot(dx, dy)
    if distance > 0:
        dx, dy = dx / distance, dy / distance
    eye_x, eye_y = x + dx * cfg.DRONE_EYE_OFFSET, y + dy * cfg.DRONE_EYE_OFFSET
    light_on = int(state.anim_time / cfg.DRONE_LIGHT_BLINK_INTERVAL) % 2 == 0
    pygame.draw.circle(surface, cfg.OUTLINE_COLOR, (eye_x, eye_y), cfg.DRONE_EYE_RADIUS + cfg.DETAIL_OUTLINE_WIDTH)
    pygame.draw.circle(surface, cfg.COLOR_DRONE_LIGHT if light_on else cfg.COLOR_DRONE_LIGHT_OFF, (eye_x, eye_y),
                       cfg.DRONE_EYE_RADIUS)
    if light_on:
        draw_glow(surface, eye_x, eye_y, cfg.DRONE_EYE_RADIUS * cfg.DRONE_EYE_GLOW_SCALE, cfg.COLOR_DRONE_LIGHT_GLOW)
        draw_highlight(surface, eye_x, eye_y, cfg.DRONE_EYE_RADIUS)


def draw_drones(surface, state):
    """Draw every drone."""
    for drone in state.drones:
        draw_drone(surface, state, drone)


def draw_powerup(surface, state):
    """Draw the power-up waiting in the playfield as a round bobbing token with a clear icon:
    a shield (blue) or a lightning bolt (yellow, turbo)."""
    if state.powerup_kind == "":
        return
    bob = cfg.POWERUP_BOB_AMOUNT * math.sin(2 * math.pi * cfg.POWERUP_BOB_FREQUENCY * state.anim_time)
    draw_powerup_token(surface, state.powerup_kind, state.powerup_x, state.powerup_y + bob,
                       cfg.POWERUP_RADIUS + cfg.POWERUP_ART_EXTRA)


def draw_powerup_token(surface, kind, x, y, radius, outline_width=cfg.OUTLINE_WIDTH):
    """Draw a round power-up token with a cream ring and its icon (details get a thinner outline)."""
    light, dark, icon = cfg.POWERUP_ART[kind]
    detail_width = max(1, outline_width - 1)
    draw_toon_circle(surface, x, y, radius, light, dark, shine=False, outline_width=outline_width)
    pygame.draw.circle(surface, cfg.COLOR_TOKEN_ICON, (x, y), radius * cfg.POWERUP_RING_SIZE, detail_width)
    draw_outlined_polygon(surface, cfg.COLOR_TOKEN_ICON, scaled_shape(icon, x, y, radius * cfg.POWERUP_ICON_SIZE), detail_width)
    draw_highlight(surface, x, y, radius)


def draw_shield(surface, state):
    """Draw an outlined ring around the rover while the shield is active."""
    if cfg.POWERUP_SHIELD in state.active_powerups and not state.rover_destroyed:
        center = (state.rover_x, state.rover_y)
        pygame.draw.circle(surface, cfg.OUTLINE_COLOR, center, cfg.SHIELD_RING_RADIUS + cfg.OUTLINE_WIDTH,
                           cfg.SHIELD_RING_WIDTH + cfg.OUTLINE_WIDTH * 2)
        pygame.draw.circle(surface, cfg.COLOR_SHIELD, center, cfg.SHIELD_RING_RADIUS, cfg.SHIELD_RING_WIDTH)


# --- HUD (rover telemetry panel in the top margin) ---
def heart_points(x, y, size, grow=0):
    """Polygon of a heart centered at (x, y) with half width size, grown outward by about grow pixels."""
    scale = (size + grow) / cfg.HEART_CURVE_SIZE
    points = []
    for i in range(cfg.HEART_STEPS):
        t = 2 * math.pi * i / cfg.HEART_STEPS
        curve_x = cfg.HEART_CURVE_SIZE * math.sin(t) ** 3
        curve_y = -(13 * math.cos(t) - 5 * math.cos(2 * t) - 2 * math.cos(3 * t) - math.cos(4 * t))  # classic heart curve
        points.append((x + curve_x * scale, y + (curve_y + cfg.HEART_CURVE_CENTER_Y) * scale))
    return points


def badge_points(x, y, radius, grow=0):
    """Polygon of a round badge with a scalloped edge, grown outward by grow pixels."""
    points = []
    for i in range(cfg.LEVEL_BADGE_POINTS):
        a = 2 * math.pi * i / cfg.LEVEL_BADGE_POINTS
        r = radius * (1 + cfg.LEVEL_BADGE_SCALLOP_DEPTH * math.cos(cfg.LEVEL_BADGE_SCALLOPS * a)) + grow
        points.append((x + r * math.cos(a), y + r * math.sin(a)))
    return points


def draw_upgrade_icon(surface, upgrade_id, x, y, radius, outline_width):
    """Draw an upgrade's icon: a colored cartoon disc with its cream glyph."""
    light, dark = cfg.UPGRADE_COLORS[upgrade_id]
    draw_toon_circle(surface, x, y, radius, light, dark, shine=False, outline_width=outline_width)
    for shape in cfg.UPGRADE_ICONS[upgrade_id]:
        draw_outlined_polygon(surface, cfg.COLOR_TOKEN_ICON, scaled_shape(shape, x, y, radius * cfg.UPGRADE_ICON_SIZE),
                              max(1, outline_width - 1))


def draw_timer_bar(surface, rect, fraction, color):
    """Rounded bar that empties from right to left as fraction (0..1) goes down."""
    radius = rect.height // 2
    pygame.draw.rect(surface, cfg.OUTLINE_COLOR, rect.inflate(cfg.DETAIL_OUTLINE_WIDTH * 2, cfg.DETAIL_OUTLINE_WIDTH * 2),
                     border_radius=radius + cfg.DETAIL_OUTLINE_WIDTH)
    pygame.draw.rect(surface, cfg.COLOR_SLOT, rect, border_radius=radius)
    filled = rect.copy()
    filled.width = round(rect.width * max(0, min(1, fraction)))
    if filled.width > 0:
        pygame.draw.rect(surface, color, filled, border_radius=radius)
        shine = pygame.Rect(filled.left + radius, filled.top + cfg.DETAIL_OUTLINE_WIDTH, filled.width - 2 * radius,
                            cfg.DETAIL_OUTLINE_WIDTH)
        if shine.width > 0:
            pygame.draw.rect(surface, mix_color(color, cfg.COLOR_HIGHLIGHT, cfg.PANEL_SHINE_MIX * 2), shine)


def draw_timer_ring(surface, x, y, radius, fraction, color):
    """Round timer: a dark disc with a colored slice for the fraction (0..1) left, starting at the top.
    An icon drawn on top leaves only its outer ring visible."""
    pygame.draw.circle(surface, cfg.OUTLINE_COLOR, (x, y), radius + cfg.DETAIL_OUTLINE_WIDTH)
    pygame.draw.circle(surface, cfg.COLOR_SLOT, (x, y), radius)
    fraction = max(0, min(1, fraction))
    if fraction > 0:
        steps = max(2, math.ceil(cfg.TIMER_RING_STEPS * fraction))
        points = [(x, y)]
        for i in range(steps + 1):
            a = -math.pi / 2 + 2 * math.pi * fraction * i / steps
            points.append((x + radius * math.cos(a), y + radius * math.sin(a)))
        pygame.draw.polygon(surface, color, points)


def draw_level_badge(surface, level, fonts, x, y):
    """Yellow scalloped badge with "LV" and the level number."""
    draw_toon_shape(surface, lambda grow: badge_points(x, y, cfg.HUD_LEVEL_RADIUS, grow), cfg.HUD_LEVEL_RADIUS,
                    cfg.COLOR_LEVEL_BADGE, cfg.COLOR_LEVEL_BADGE_DARK, cfg.DETAIL_OUTLINE_WIDTH)
    draw_plain_text(surface, "LV", fonts["tiny"], cfg.OUTLINE_COLOR, (x, y - cfg.HUD_LEVEL_LABEL_OFFSET))
    draw_plain_text(surface, str(level), fonts["medium"], cfg.OUTLINE_COLOR, (x, y + cfg.HUD_LEVEL_LABEL_OFFSET / 2))


def draw_lives(surface, state, y):
    """One heart per life, plus empty hearts for the lives lost (out of STARTING_LIVES)."""
    for i in range(max(state.lives, cfg.STARTING_LIVES)):
        x = cfg.HUD_LIVES_X + i * cfg.HUD_LIFE_SPACING
        light, dark = (cfg.COLOR_HEART, cfg.COLOR_HEART_DARK) if i < state.lives else (cfg.COLOR_SLOT, cfg.COLOR_SLOT_DARK)
        draw_toon_shape(surface, lambda grow: heart_points(x, y, cfg.HUD_HEART_SIZE, grow), cfg.HUD_HEART_SIZE,
                        light, dark, cfg.DETAIL_OUTLINE_WIDTH)
        if i < state.lives:
            draw_highlight(surface, x, y, cfg.HUD_HEART_SIZE)


def draw_combo(surface, state, fonts, y):
    """While the combo is running: the big multiplier (x2, x3...) and a bar with the time left.
    With little time left, both turn orange-red and blink."""
    if state.combo_time_left <= 0:
        return
    fraction = state.combo_time_left / combo_timeout(state)
    color = cfg.COLOR_COMBO
    if fraction < cfg.COMBO_LOW_FRACTION:
        blink_on = int(state.anim_time / cfg.COMBO_LOW_BLINK_INTERVAL) % 2 == 0
        color = cfg.COLOR_COMBO_LOW if blink_on else cfg.COLOR_TEXT
    draw_outlined_text(surface, f"x{state.combo}", fonts["big"], color, (cfg.HUD_COMBO_X, y), "midleft")
    bar = pygame.Rect(cfg.HUD_COMBO_BAR_X, y - cfg.COMBO_BAR_HEIGHT // 2, cfg.COMBO_BAR_WIDTH, cfg.COMBO_BAR_HEIGHT)
    draw_timer_bar(surface, bar, fraction, color)


def draw_active_powerups(surface, state, y):
    """Each active power-up as its icon inside a ring that empties as its time runs out."""
    for i, (kind, seconds_left) in enumerate(state.active_powerups.items()):
        x = cfg.HUD_POWERUP_X + i * cfg.HUD_POWERUP_SPACING
        draw_timer_ring(surface, x, y, cfg.HUD_POWERUP_RING_RADIUS, seconds_left / powerup_duration(state),
                        cfg.POWERUP_ART[kind][0])
        draw_powerup_token(surface, kind, x, y, cfg.HUD_POWERUP_RADIUS, cfg.DETAIL_OUTLINE_WIDTH)


def draw_upgrade_icons(surface, state, fonts, y):
    """Each upgrade owned as a small icon with its level."""
    x = cfg.HUD_UPGRADE_X
    for upgrade_id in cfg.UPGRADES:
        level = upgrade_level(state, upgrade_id)
        if level == 0:
            continue
        draw_upgrade_icon(surface, upgrade_id, x, y, cfg.HUD_UPGRADE_RADIUS, cfg.DETAIL_OUTLINE_WIDTH)
        draw_outlined_text(surface, str(level), fonts["small"], cfg.COLOR_TEXT,
                           (x + cfg.HUD_UPGRADE_LEVEL_OFFSET, y + cfg.HUD_UPGRADE_LEVEL_OFFSET))
        x += cfg.HUD_UPGRADE_SPACING


def draw_hud(surface, state, fonts):
    """Telemetry panel in the top margin: level badge, score, best, lives, combo, power-ups and upgrades."""
    draw_panel(surface, HUD_RECT, cfg.COLOR_PANEL, cfg.COLOR_PANEL_DARK)
    y = HUD_RECT.centery
    draw_level_badge(surface, state.level, fonts, cfg.HUD_LEVEL_X, y)
    draw_outlined_text(surface, str(state.score), fonts["big"], cfg.COLOR_TEXT, (cfg.HUD_SCORE_X, y), "midleft")
    draw_outlined_text(surface, "BEST", fonts["tiny"], cfg.COLOR_TEXT_SOFT, (cfg.HUD_BEST_X, y - cfg.HUD_BEST_LABEL_OFFSET),
                       "midleft")
    draw_outlined_text(surface, str(state.high_score), fonts["small"], cfg.COLOR_TEXT_SOFT,
                       (cfg.HUD_BEST_X, y + cfg.HUD_BEST_LABEL_OFFSET / 2), "midleft")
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
        growth = 1 + cfg.FLOATING_TEXT_GROWTH * elapsed / text["duration"]
        draw_outlined_text(surface, text["text"], font, text["color"], (text["x"], text["y"]),
                           scale=pop_scale(elapsed) * growth, alpha=fade_alpha(text["time_left"]))


# --- Particles ---
def draw_particle(layer, particle):
    """Draw one particle on the transparent effects layer (colors with alpha are written as they are)."""
    x, y, size, color = particle["x"], particle["y"], particle["size"], particle["color"]
    life = particle["time_left"] / particle["duration"]  # 1 when it appears, 0 when it disappears
    angle = math.radians(particle["angle"])
    kind = particle["kind"]
    if kind == cfg.PARTICLE_DUST:
        radius = size * (1 + cfg.DUST_GROWTH * (1 - life))
        pygame.draw.circle(layer, (*color, int(cfg.DUST_ALPHA * life)), (x, y), radius)
    elif kind == cfg.PARTICLE_BLAST:
        radius = size * life
        pygame.draw.circle(layer, cfg.OUTLINE_COLOR, (x, y), radius + cfg.DETAIL_OUTLINE_WIDTH)
        pygame.draw.circle(layer, color, (x, y), radius)
    elif kind == cfg.PARTICLE_SPARK:
        points = [rotate_point(x, y, px * size * life, py * size * life, angle) for px, py in cfg.SPARKLE_SHAPE]
        pygame.draw.polygon(layer, cfg.OUTLINE_COLOR, points, cfg.DETAIL_OUTLINE_WIDTH)
        pygame.draw.polygon(layer, color, points)
    else:  # debris
        alpha = int(cfg.OPAQUE_ALPHA * min(1, life / cfg.DEBRIS_FADE_FRACTION))
        points = [(x + math.cos(corner + angle) * size * reach, y + math.sin(corner + angle) * size * reach)
                  for corner, reach in particle["shape"]]
        pygame.draw.polygon(layer, (*cfg.OUTLINE_COLOR, alpha), points, cfg.DETAIL_OUTLINE_WIDTH)
        pygame.draw.polygon(layer, (*color, alpha), points)


def draw_particles(surface, state, art, dust):
    """Draw the wheel dust (dust=True) or every other particle (dust=False) through the effects layer,
    so they can fade out."""
    selected = [p for p in state.particles if (p["kind"] == cfg.PARTICLE_DUST) == dust]
    if not selected:
        return
    layer = art["effects_layer"]
    layer.fill(cfg.MASK_CLEAR)
    for particle in selected:
        draw_particle(layer, particle)
    surface.blit(layer, (0, 0))


def draw_level_message(surface, state, fonts):
    """Draw the single "LEVEL X" message in the center: it bounces in, stays and fades out."""
    if state.level_message_time_left <= 0:
        return
    elapsed = cfg.LEVEL_MESSAGE_SECONDS - state.level_message_time_left
    draw_outlined_text(surface, f"LEVEL {state.level}", fonts["title"], cfg.COLOR_LEVEL_MESSAGE,
                       (PLAYFIELD_RECT.centerx, cfg.LEVEL_MESSAGE_Y),
                       scale=pop_scale(elapsed), alpha=fade_alpha(state.level_message_time_left))


def draw_storm(surface, state, art):
    """During a dust storm, cover the playfield with dust: a base color plus layers of puffs that drift
    with the wind at different speeds, and a soft clear circle around the rover."""
    if not event_is_active(state, cfg.EVENT_STORM):
        return
    dust = pygame.Surface(PLAYFIELD_RECT.size, pygame.SRCALPHA)
    dust.fill((*cfg.COLOR_STORM_DUST, cfg.STORM_DUST_ALPHA))
    texture = art["storm_texture"]
    size = cfg.STORM_TEXTURE_SIZE
    for layer, speed in enumerate(cfg.STORM_TEXTURE_SPEEDS):
        shift = layer * size // len(cfg.STORM_TEXTURE_SPEEDS)  # so the layers' puffs do not line up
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
    surface.fill(cfg.OUTLINE_COLOR, rect)
    period = cfg.EVENT_STRIPE_WIDTH * 2
    start = rect.left - rect.height - period + int(offset) % period
    for x in range(start, rect.right, period):
        pygame.draw.polygon(surface, cfg.COLOR_HAZARD, [(x, rect.bottom), (x + rect.height, rect.top),
                                                    (x + rect.height + cfg.EVENT_STRIPE_WIDTH, rect.top),
                                                    (x + cfg.EVENT_STRIPE_WIDTH, rect.bottom)])
    surface.set_clip(None)


def draw_warning_sign(surface, x, y, size, font):
    """Yellow outlined triangle with a "!"."""
    points = [(x, y - size), (x + size * 1.1, y + size * 0.8), (x - size * 1.1, y + size * 0.8)]
    draw_outlined_polygon(surface, cfg.COLOR_HAZARD, points, cfg.OUTLINE_WIDTH)
    draw_plain_text(surface, "!", font, cfg.OUTLINE_COLOR, (x, y + size * 0.2))


def draw_event_warning(surface, state, fonts):
    """While an event is being warned: a dark band with scrolling warning stripes, the event's name
    and the seconds left. It bounces in and fades out just before the event starts."""
    if state.event_phase != cfg.EVENT_PHASE_WARNING:
        return
    width = PLAYFIELD_RECT.width
    band = pygame.Surface((width, cfg.EVENT_BAND_HEIGHT), pygame.SRCALPHA)
    band.fill((*cfg.COLOR_EVENT_BAND, cfg.EVENT_BAND_ALPHA))
    offset = state.anim_time * cfg.EVENT_STRIPE_SCROLL_SPEED
    draw_hazard_stripes(band, pygame.Rect(0, 0, width, cfg.EVENT_STRIPE_HEIGHT), offset)
    draw_hazard_stripes(band, pygame.Rect(0, cfg.EVENT_BAND_HEIGHT - cfg.EVENT_STRIPE_HEIGHT, width, cfg.EVENT_STRIPE_HEIGHT),
                        -offset)
    center_x, center_y = width / 2, cfg.EVENT_BAND_HEIGHT / 2
    draw_outlined_text(band, cfg.EVENT_NAMES[state.event_kind], fonts["big"], cfg.COLOR_EVENT_WARNING,
                       (center_x, center_y + cfg.EVENT_TITLE_OFFSET_Y))
    draw_outlined_text(band, f"INCOMING IN {int(state.event_time_left) + 1}", fonts["small"], cfg.COLOR_TEXT_SOFT,
                       (center_x, center_y + cfg.EVENT_SUBTITLE_OFFSET_Y))
    for side in (-1, 1):
        draw_warning_sign(band, center_x + side * cfg.EVENT_SIGN_OFFSET_X, center_y, cfg.EVENT_SIGN_SIZE, fonts["medium"])

    elapsed = cfg.EVENT_WARNING_TIME - state.event_time_left
    surface.set_clip(PLAYFIELD_RECT)
    blit_animated(surface, band, (PLAYFIELD_RECT.centerx, cfg.EVENT_WARNING_Y),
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
        surface.fill(cfg.COLOR_BACKGROUND)
        surface.blit(world, offset)
    draw_level_message(surface, state, fonts)
    draw_event_warning(surface, state, fonts)
    draw_hud(surface, state, fonts)


def draw_info_strip(surface, phase, player, difficulty, fonts):
    """Small line under the terrain with the game phase, the player and the difficulty."""
    name = player["name"] if player is not None else "-"
    text = "{}  |  PLAYER {}  |  DIFFICULTY {}".format(phase.upper(), name.upper(), difficulty.upper())
    draw_outlined_text(surface, text, fonts["tiny"], cfg.COLOR_TEXT_SOFT, (cfg.SCREEN_WIDTH / 2, cfg.INFO_STRIP_Y))


# --- Menu screens (screen_time = seconds since the screen appeared, for the bounce-in animations) ---
def draw_big_rover(surface, x, y, heading, body_colors):
    """Draw the rover (with its shadow) scaled up by START_ROVER_SCALE, centered at (x, y)."""
    canvas = pygame.Surface((cfg.START_ROVER_CANVAS, cfg.START_ROVER_CANVAS), pygame.SRCALPHA)
    middle = cfg.START_ROVER_CANVAS / 2
    draw_shadow(canvas, middle, middle, cfg.ROVER_ART_SHADOW_WIDTH)
    draw_rover_at(canvas, middle, middle, heading, body_colors)
    blit_animated(surface, canvas, (x, y), scale=cfg.START_ROVER_SCALE)


def draw_welcome_screen(surface, state, player, art, fonts, screen_time):
    """Phase 1. Title with outline, the rover drawn big and a panel with the player: "Waiting for player
    information..." until it arrives, then "Hello, <name>!" with username, age and difficulty and a
    pulsing prompt to start from the control pad. player is None or {"name", "username", "age"}."""
    surface.blit(art["terrain"], (0, 0))
    draw_overlay(surface)

    # Title: "MARS" in orange and "ROVER" in purple, bouncing in and bobbing softly
    mars = outlined_text_image("MARS", fonts["huge"], cfg.COLOR_ROVER_ACCENT)
    rover = outlined_text_image("ROVER", fonts["huge"], cfg.COLOR_ROVER)
    title = pygame.Surface((mars.get_width() + cfg.START_TITLE_WORD_GAP + rover.get_width(),
                            max(mars.get_height(), rover.get_height())), pygame.SRCALPHA)
    title.blit(mars, (0, 0))
    title.blit(rover, (mars.get_width() + cfg.START_TITLE_WORD_GAP, 0))
    bob = cfg.START_TITLE_BOB_AMOUNT * math.sin(2 * math.pi * cfg.START_TITLE_BOB_FREQUENCY * screen_time)
    blit_animated(surface, title, (cfg.SCREEN_WIDTH / 2, cfg.START_TITLE_Y + bob), scale=pop_scale(screen_time))
    draw_outlined_text(surface, "Collect crystals - dodge rocks and drones", fonts["medium"], cfg.COLOR_TEXT_SOFT,
                       (cfg.SCREEN_WIDTH / 2, cfg.START_SUBTITLE_Y))

    # The rover between a crystal and a golden crystal
    for side, light, dark, glow in ((-1, cfg.COLOR_SAMPLE, cfg.COLOR_SAMPLE_DARK, cfg.COLOR_SAMPLE_GLOW),
                                    (1, cfg.COLOR_GOLDEN_SAMPLE, cfg.COLOR_GOLDEN_SAMPLE_DARK, cfg.COLOR_GOLDEN_SAMPLE_GLOW)):
        x = cfg.SCREEN_WIDTH / 2 + side * cfg.START_CRYSTAL_OFFSET_X
        size = cfg.SAMPLE_ART_SIZE * cfg.START_CRYSTAL_SCALE * (1 + cfg.SAMPLE_PULSE_AMOUNT * math.sin(
            2 * math.pi * cfg.SAMPLE_PULSE_FREQUENCY * screen_time + side))
        draw_glow(surface, x, cfg.START_ROVER_Y, cfg.SAMPLE_GLOW_RADIUS * cfg.START_CRYSTAL_SCALE, glow)
        draw_crystal(surface, x, cfg.START_ROVER_Y, size, light, dark, cfg.OUTLINE_WIDTH)
    wobble = cfg.START_ROVER_WOBBLE * math.sin(2 * math.pi * cfg.START_ROVER_WOBBLE_FREQUENCY * screen_time)
    draw_big_rover(surface, cfg.SCREEN_WIDTH / 2, cfg.START_ROVER_Y, cfg.ROVER_START_HEADING + wobble,
                   cfg.PLAYER_COLORS[state.player_color])

    # Player panel
    draw_panel(surface, START_CONTROLS_RECT, cfg.COLOR_PANEL, cfg.COLOR_PANEL_DARK)
    center_x = cfg.SCREEN_WIDTH / 2
    if player is None:
        dots = "." * (1 + int(screen_time * cfg.WAITING_DOTS_PER_SECOND) % cfg.WAITING_DOTS_MAX)
        draw_outlined_text(surface, "Waiting for player information" + dots, fonts["medium"], cfg.COLOR_TEXT,
                           (center_x, cfg.WELCOME_WAITING_Y))
        draw_outlined_text(surface, "Type your data in the info_user_node terminal", fonts["small"],
                           cfg.COLOR_TEXT_SOFT, (center_x, cfg.WELCOME_HINT_Y))
    else:
        draw_outlined_text(surface, "Hello, {}!".format(player["name"]), fonts["big"], cfg.COLOR_LEVEL_MESSAGE,
                           (center_x, cfg.WELCOME_HELLO_Y), scale=pop_scale(screen_time))
        details = "@{}   -   age {}".format(player["username"], player["age"])
        draw_outlined_text(surface, details, fonts["medium"], cfg.COLOR_TEXT, (center_x, cfg.WELCOME_DETAILS_Y))
        draw_outlined_text(surface, "DIFFICULTY: " + state.difficulty.upper(), fonts["medium"], cfg.COLOR_TEXT_SOFT,
                           (center_x, cfg.WELCOME_DIFFICULTY_Y))
        draw_outlined_text(surface, "Press ENTER on the control pad to start", fonts["big"], cfg.COLOR_LEVEL_MESSAGE,
                           (center_x, cfg.START_PROMPT_Y), scale=pulse(screen_time))
    draw_outlined_text(surface, "Control pad: ARROWS/WASD drive - P pause - 1 2 3 upgrades - ESC/Q quit",
                       fonts["small"], cfg.COLOR_TEXT_SOFT, (center_x, cfg.WELCOME_CONTROLS_Y))


def draw_paused_screen(surface, state, art, fonts, screen_time):
    """The frozen game, darkened, with a central panel showing "PAUSED" and the controls."""
    draw_playing_screen(surface, state, art, fonts)
    draw_overlay(surface)
    image, panel = new_panel_image(*cfg.PAUSE_PANEL_SIZE)
    draw_outlined_text(image, "PAUSED", fonts["title"], cfg.COLOR_LEVEL_MESSAGE, (panel.centerx, panel.top + cfg.PAUSE_TITLE_Y))
    rows = [(["P", "ESC"], "RESUME"), (["ARROWS", "WASD"], "DRIVE")]
    for i, (labels, action) in enumerate(rows):
        draw_control_row(image, labels, action, fonts, panel.centerx,
                         panel.top + cfg.PAUSE_FIRST_ROW_Y + i * cfg.PAUSE_ROW_SPACING)
    blit_animated(surface, image, (cfg.SCREEN_WIDTH / 2, cfg.SCREEN_HEIGHT / 2), scale=pop_scale(screen_time))


def upgrade_card_image(state, upgrade_id, key_label, fonts, screen_time):
    """One rounded upgrade card: its key, icon, name, short description and level as stars
    (the star it would gain pulses)."""
    image, card = new_panel_image(cfg.CARD_WIDTH, cfg.CARD_HEIGHT, cfg.COLOR_CARD, cfg.COLOR_CARD_DARK)
    info = cfg.UPGRADES[upgrade_id]
    level = upgrade_level(state, upgrade_id)
    light, _ = cfg.UPGRADE_COLORS[upgrade_id]
    draw_keycap(image, key_label, fonts["big"], (card.centerx, card.top + cfg.CARD_KEY_Y), cfg.CARD_KEYCAP_HEIGHT)
    draw_upgrade_icon(image, upgrade_id, card.centerx, card.top + cfg.CARD_ICON_Y, cfg.CARD_ICON_RADIUS, cfg.OUTLINE_WIDTH)
    draw_outlined_text(image, info["name"].upper(), fonts["medium"], light, (card.centerx, card.top + cfg.CARD_NAME_Y))
    description = info["description"][0].upper() + info["description"][1:]
    for i, line in enumerate(wrap_text(description, fonts["small"], cfg.CARD_WIDTH - 2 * cfg.CARD_TEXT_MARGIN)):
        draw_plain_text(image, line, fonts["small"], cfg.OUTLINE_COLOR,
                        (card.centerx, card.top + cfg.CARD_DESCRIPTION_Y + i * cfg.CARD_LINE_SPACING))
    for star in range(info["max_level"]):
        x = card.centerx + (star - (info["max_level"] - 1) / 2) * cfg.CARD_STAR_SPACING
        size = cfg.CARD_STAR_SIZE
        if star < level:
            color = cfg.COLOR_LEVEL_BADGE
        elif star == level:
            color = cfg.COLOR_RECORD
            size *= pulse(screen_time)
        else:
            color = cfg.COLOR_STAR_EMPTY
        draw_outlined_polygon(image, color, scaled_shape(cfg.STAR_SHAPE, x, card.top + cfg.CARD_STARS_Y, size),
                              cfg.DETAIL_OUTLINE_WIDTH)
    return image


def draw_upgrade_screen(surface, state, art, fonts, screen_time):
    """The frozen game, darkened, with "LEVEL UP!" and one card per offered upgrade (keys 1, 2, 3).
    The cards bounce in one after another."""
    draw_playing_screen(surface, state, art, fonts)
    draw_overlay(surface)
    draw_outlined_text(surface, "LEVEL UP!", fonts["title"], cfg.COLOR_LEVEL_MESSAGE, (cfg.SCREEN_WIDTH / 2, cfg.LEVEL_UP_TITLE_Y),
                       scale=pop_scale(screen_time))
    draw_outlined_text(surface, "Choose an upgrade", fonts["medium"], cfg.COLOR_TEXT_SOFT,
                       (cfg.SCREEN_WIDTH / 2, cfg.LEVEL_UP_SUBTITLE_Y))
    labels = upgrade_key_labels()
    count = len(state.upgrade_choices)
    left = (cfg.SCREEN_WIDTH - count * cfg.CARD_WIDTH - (count - 1) * cfg.CARD_GAP) / 2
    for i, upgrade_id in enumerate(state.upgrade_choices):
        image = upgrade_card_image(state, upgrade_id, labels[i], fonts, screen_time)
        center = (left + i * (cfg.CARD_WIDTH + cfg.CARD_GAP) + cfg.CARD_WIDTH / 2, cfg.CARD_TOP + cfg.CARD_HEIGHT / 2)
        blit_animated(surface, image, center, scale=pop_scale(screen_time - (i + 1) * cfg.CARD_STAGGER_SECONDS))
    hint = "PRESS " + " / ".join(labels[:count]) + " TO CHOOSE"
    draw_outlined_text(surface, hint, fonts["big"], cfg.COLOR_TEXT, (cfg.SCREEN_WIDTH / 2, cfg.UPGRADE_HINT_Y),
                       scale=pulse(screen_time))


def draw_button(surface, rect, color, dark, labels, action, fonts):
    """Big rounded button showing its keys on top and its action below."""
    draw_panel(surface, rect, color, dark)
    draw_keys(surface, labels, fonts["small"], rect.centerx - keys_width(labels, fonts["small"]) / 2,
              rect.top + cfg.BUTTON_KEYS_Y)
    draw_outlined_text(surface, action, fonts["medium"], cfg.COLOR_TEXT, (rect.centerx, rect.top + cfg.BUTTON_LABEL_Y))


def draw_game_over_screen(surface, state, player, percentage, art, fonts, screen_time):
    """Phase 3. The final moment, darkened, with "GAME OVER" and a panel: player, final score, best,
    "NEW RECORD!" or the points that were missing, the percentage of the record, "Result published"
    and the buttons to play again or exit."""
    draw_playing_screen(surface, state, art, fonts)
    draw_overlay(surface)
    draw_outlined_text(surface, "GAME OVER", fonts["huge"], cfg.COLOR_TITLE, (cfg.SCREEN_WIDTH / 2, cfg.GAME_OVER_TITLE_Y),
                       scale=pop_scale(screen_time))

    width, height = cfg.GAME_OVER_PANEL_SIZE
    image, panel = new_panel_image(width, height)
    center_x = panel.centerx
    if player is not None:
        pilot = "@{}  -  AGE {}".format(player["username"], player["age"])
        draw_outlined_text(image, pilot, fonts["medium"], cfg.COLOR_LEVEL_MESSAGE, (center_x, panel.top + cfg.GAME_OVER_PLAYER_Y))
    draw_outlined_text(image, "FINAL SCORE", fonts["small"], cfg.COLOR_TEXT_SOFT,
                       (center_x, panel.top + cfg.GAME_OVER_SCORE_LABEL_Y))
    draw_outlined_text(image, str(state.score), fonts["title"], cfg.COLOR_TEXT, (center_x, panel.top + cfg.GAME_OVER_SCORE_Y))
    draw_outlined_text(image, f"BEST {state.high_score}", fonts["medium"], cfg.COLOR_TEXT_SOFT,
                       (center_x, panel.top + cfg.GAME_OVER_BEST_Y))
    if state.score > state.record_at_start:
        draw_outlined_text(image, "NEW RECORD!", fonts["big"], cfg.COLOR_RECORD, (center_x, panel.top + cfg.GAME_OVER_RECORD_Y),
                           scale=pulse(screen_time))
    else:
        missing = state.record_at_start - state.score + 1
        unit = "POINT" if missing == 1 else "POINTS"
        draw_outlined_text(image, f"{missing} {unit} SHORT OF THE RECORD", fonts["small"], cfg.COLOR_TEXT_SOFT,
                           (center_x, panel.top + cfg.GAME_OVER_RECORD_Y))
    draw_outlined_text(image, "YOUR BEST = {}% OF THE RECORD".format(percentage), fonts["small"], cfg.COLOR_TEXT,
                       (center_x, panel.top + cfg.GAME_OVER_PERCENT_Y))
    draw_outlined_text(image, "Result published on " + cfg.TOPIC_RESULT_INFORMATION, fonts["tiny"], cfg.COLOR_RECORD,
                       (center_x, panel.top + cfg.GAME_OVER_PUBLISHED_Y))

    button_width, button_height = cfg.GAME_OVER_BUTTON_SIZE
    buttons_left = center_x - button_width - cfg.GAME_OVER_BUTTON_GAP / 2
    play = pygame.Rect(buttons_left, panel.top + cfg.GAME_OVER_BUTTON_TOP, button_width, button_height)
    leave = play.move(button_width + cfg.GAME_OVER_BUTTON_GAP, 0)
    draw_button(image, play, cfg.COLOR_BUTTON_PLAY, cfg.COLOR_BUTTON_PLAY_DARK, ["R", "SPACE"], "PLAY AGAIN", fonts)
    draw_button(image, leave, cfg.COLOR_BUTTON_EXIT, cfg.COLOR_BUTTON_EXIT_DARK, ["ESC", "Q"], "EXIT", fonts)
    blit_animated(surface, image, (cfg.SCREEN_WIDTH / 2, cfg.GAME_OVER_PANEL_CENTER_Y),
                  scale=pop_scale(screen_time - cfg.GAME_OVER_PANEL_DELAY))



# ---------------------------------------------------------------------------
# Renderer: window, fonts, pre-built images and the menu animation clock
# ---------------------------------------------------------------------------
class Renderer:
    """Owns the pygame window and every drawing resource, and draws one frame of the game.

    It reads the GameState and the player information but never changes them.
    """

    def __init__(self, window_title=cfg.WINDOW_TITLE):
        pygame.init()
        self.surface = pygame.display.set_mode((cfg.SCREEN_WIDTH, cfg.SCREEN_HEIGHT))
        pygame.display.set_caption(window_title)
        self.fonts = load_fonts()
        self.art = build_art()  # terrain and dust images, drawn only once
        self.screen_clock = {"key": None, "time": 0.0}  # interface only: drives the menus' entry animations
        self.frame_clock = pygame.time.Clock()

    def tick(self):
        """Wait for the next frame (FPS) and return the seconds since the last one, capped at MAX_DT
        so a slow frame never makes things jump."""
        return min(self.frame_clock.tick(cfg.FPS) / cfg.MS_PER_SECOND, cfg.MAX_DT)

    def update_screen_clock(self, state, dt):
        """Count the seconds since the current screen appeared (a new upgrade offer counts as a new
        screen). It only drives interface animations, so it is not part of the game state."""
        key = (state.screen, sum(state.upgrades.values()))
        if key != self.screen_clock["key"]:
            self.screen_clock["key"] = key
            self.screen_clock["time"] = 0.0
        else:
            self.screen_clock["time"] += dt

    def draw_frame(self, state, dt, phase, player, percentage=0):
        """Draw the screen that matches state.screen, the info strip during the game, and show it.
        player is None or {"name", "username", "age"}; percentage is shown on the final screen."""
        self.update_screen_clock(state, dt)
        screen_time = self.screen_clock["time"]
        surface, art, fonts = self.surface, self.art, self.fonts
        if state.screen == cfg.START:
            draw_welcome_screen(surface, state, player, art, fonts, screen_time)
        elif state.screen == cfg.PLAYING:
            draw_playing_screen(surface, state, art, fonts)
        elif state.screen == cfg.PAUSED:
            draw_paused_screen(surface, state, art, fonts, screen_time)
        elif state.screen == cfg.UPGRADE:
            draw_upgrade_screen(surface, state, art, fonts, screen_time)
        elif state.screen == cfg.GAME_OVER:
            draw_game_over_screen(surface, state, player, percentage, art, fonts, screen_time)
        if state.screen != cfg.START:
            draw_info_strip(surface, phase, player, state.difficulty, fonts)
        pygame.display.flip()

    @staticmethod
    def window_closed():
        """Read the window events (keeps the window responsive) and return True if it was closed.
        Keys are ignored on purpose: the game is driven only by /keyboard_control."""
        closed = False
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                closed = True
        return closed

    @staticmethod
    def close():
        """Close the window and pygame."""
        pygame.quit()
