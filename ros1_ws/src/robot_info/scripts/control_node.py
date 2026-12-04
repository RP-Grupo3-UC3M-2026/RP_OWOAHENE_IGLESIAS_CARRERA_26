#!/usr/bin/env python3
"""control_node: the only node that reads the keyboard. Publishes commands on /keyboard_control.

A small pygame window ("Rover Control Pad") captures key presses and releases: while a direction key is
held, its direction (UP/DOWN/LEFT/RIGHT) is published at a fixed rate (~rate, default 30 Hz); one-shot
commands (START, PAUSE, UPGRADE_n, RESTART, QUIT) are published once per key press.
A terminal cannot read key releases and has a ~0.5 s key-repeat delay, which would make the rover jerky.
"""

import pygame
import rospy
from std_msgs.msg import String

from robot_info import config as cfg


class ControlNode:
    """Keyboard -> /keyboard_control (std_msgs/String, values in capital letters)."""

    def __init__(self):
        rospy.init_node("control_node")
        self.rate_hz = rospy.get_param("~rate", cfg.CONTROL_DEFAULT_RATE)
        self.publisher = rospy.Publisher(cfg.TOPIC_KEYBOARD_CONTROL, String, queue_size=cfg.QUEUE_SIZE)
        # key -> command (built here because the key codes come from pygame)
        self.direction_keys = {
            cfg.COMMAND_UP: (pygame.K_UP, pygame.K_w),
            cfg.COMMAND_DOWN: (pygame.K_DOWN, pygame.K_s),
            cfg.COMMAND_LEFT: (pygame.K_LEFT, pygame.K_a),
            cfg.COMMAND_RIGHT: (pygame.K_RIGHT, pygame.K_d),
        }
        self.one_shot_keys = {
            pygame.K_RETURN: cfg.COMMAND_START, pygame.K_KP_ENTER: cfg.COMMAND_START,
            pygame.K_SPACE: cfg.COMMAND_START, pygame.K_p: cfg.COMMAND_PAUSE,
            pygame.K_1: cfg.COMMAND_UPGRADE_1, pygame.K_KP1: cfg.COMMAND_UPGRADE_1,
            pygame.K_2: cfg.COMMAND_UPGRADE_2, pygame.K_KP2: cfg.COMMAND_UPGRADE_2,
            pygame.K_3: cfg.COMMAND_UPGRADE_3, pygame.K_KP3: cfg.COMMAND_UPGRADE_3,
            pygame.K_r: cfg.COMMAND_RESTART, pygame.K_ESCAPE: cfg.COMMAND_QUIT, pygame.K_q: cfg.COMMAND_QUIT,
        }
        self.held_directions = []  # directions published in the current cycle
        self.last_command = "-"
        pygame.init()
        self.surface = pygame.display.set_mode(cfg.CONTROL_WINDOW_SIZE)
        pygame.display.set_caption(cfg.CONTROL_WINDOW_TITLE)
        self.fonts = {name: pygame.font.SysFont(None, size) for name, size in cfg.CONTROL_FONT_SIZES.items()}
        rospy.loginfo("control_node started: publishing on %s at %s Hz. Keep the '%s' window focused.",
                      cfg.TOPIC_KEYBOARD_CONTROL, self.rate_hz, cfg.CONTROL_WINDOW_TITLE)

    # --- Input ----------------------------------------------------------------
    def handle_events(self):
        """Publish one-shot commands on key press; return False if the window was closed."""
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                return False
            if event.type == pygame.KEYDOWN and event.key in self.one_shot_keys:
                command = self.one_shot_keys[event.key]
                self.publish(command)
                rospy.loginfo("Command sent: %s", command)
        return True

    def read_held_directions(self):
        """Directions whose key (arrow or WASD) is held right now, in a fixed order."""
        pressed = pygame.key.get_pressed()
        return [direction for direction, keys in self.direction_keys.items() if any(pressed[key] for key in keys)]

    def publish_directions(self):
        """Publish every held direction (diagonal = two directions in the same cycle). Logs only changes."""
        directions = self.read_held_directions()
        if directions != self.held_directions:
            rospy.loginfo("Directions held: %s", " + ".join(directions) if directions else "none (released)")
        self.held_directions = directions
        for direction in directions:
            self.publish(direction)

    def publish(self, command):
        """Publish one command and remember it as the last one sent."""
        self.publisher.publish(String(data=command))
        self.last_command = command

    # --- Drawing --------------------------------------------------------------
    def draw_arrow_key(self, direction):
        """One arrow key of the cross, yellow while its direction is held."""
        dx, dy = cfg.DIRECTION_VECTORS[direction]
        cx = cfg.CONTROL_PAD_CENTER[0] + dx * cfg.CONTROL_ARROW_OFFSET
        cy = cfg.CONTROL_PAD_CENTER[1] + dy * cfg.CONTROL_ARROW_OFFSET
        active = direction in self.held_directions
        color = cfg.COLOR_PAD_KEY_ACTIVE if active else cfg.COLOR_PAD_KEY_IDLE
        dark = cfg.COLOR_PAD_KEY_ACTIVE_DARK if active else cfg.COLOR_PAD_KEY_IDLE_DARK
        size = cfg.CONTROL_ARROW_SIZE
        key = pygame.Rect(0, 0, 2 * size, 2 * size)
        key.center = (cx, cy)
        pygame.draw.rect(self.surface, cfg.OUTLINE_COLOR, key.inflate(2 * cfg.OUTLINE_WIDTH, 2 * cfg.OUTLINE_WIDTH),
                         border_radius=cfg.CONTROL_ARROW_CORNER + cfg.OUTLINE_WIDTH)
        pygame.draw.rect(self.surface, dark, key, border_radius=cfg.CONTROL_ARROW_CORNER)
        pygame.draw.rect(self.surface, color, key.inflate(-cfg.OUTLINE_WIDTH, -cfg.OUTLINE_WIDTH),
                         border_radius=cfg.CONTROL_ARROW_CORNER)
        half = size / 2
        tip = (cx + dx * half, cy + dy * half)
        side_a = (cx - dx * half + dy * half, cy - dy * half + dx * half)
        side_b = (cx - dx * half - dy * half, cy - dy * half - dx * half)
        pygame.draw.polygon(self.surface, cfg.OUTLINE_COLOR, [tip, side_a, side_b])

    def draw_text(self, text, font_name, color, y):
        """Centered text line."""
        image = self.fonts[font_name].render(text, True, color)
        self.surface.blit(image, image.get_rect(center=(cfg.CONTROL_WINDOW_SIZE[0] // 2, y)))

    def draw(self):
        """Title, the 4 arrows lighting up while pressed, the last command sent and the key hints."""
        self.surface.fill(cfg.COLOR_BACKGROUND)
        self.draw_text(cfg.CONTROL_WINDOW_TITLE.upper(), "title", cfg.COLOR_ROVER_ACCENT, cfg.CONTROL_TITLE_Y)
        self.draw_text("keep this window focused", "small", cfg.COLOR_TEXT_SOFT, cfg.CONTROL_FOCUS_HINT_Y)
        for direction in cfg.DIRECTION_COMMANDS:
            self.draw_arrow_key(direction)
        self.draw_text("Last command: " + self.last_command, "normal", cfg.COLOR_LEVEL_MESSAGE,
                       cfg.CONTROL_LAST_COMMAND_Y)
        for i, hint in enumerate(cfg.CONTROL_HINTS):
            self.draw_text(hint, "small", cfg.COLOR_TEXT, cfg.CONTROL_HINT_FIRST_Y + i * cfg.CONTROL_HINT_LINE_SPACING)
        pygame.display.flip()

    # --- Main loop ------------------------------------------------------------
    def run(self):
        """Read the keyboard, publish and draw at ~rate Hz until shutdown or until the window is closed."""
        rate = rospy.Rate(self.rate_hz)
        try:
            while not rospy.is_shutdown():
                if not self.handle_events():
                    rospy.loginfo("Control pad window closed, shutting down control_node.")
                    break
                self.publish_directions()
                self.draw()
                rate.sleep()
        except rospy.ROSInterruptException:
            pass
        finally:
            pygame.quit()


def main():
    ControlNode().run()


if __name__ == "__main__":
    main()
