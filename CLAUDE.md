# Mars Rover Game — Design Document

## Game
Top-down 2D arcade game in Python + pygame. The player drives a PURPLE
rover on Mars (arrow keys or WASD), collecting samples while dodging
falling rocks and enemy drones that chase the player. 3 lives.
Single-session game: short runs (1-5 min), instant restart, the only
thing saved between runs is the high score.

## Mandatory requirements (course assignment)
- Welcome screen waiting for a key press
- Keyboard control
- Enemies/obstacles moving automatically
- Collisions make the player lose lives / end the game
- Score increases when collecting samples
- Current score visible on screen
- End screen with final score and options: play again / exit
- Increasing difficulty + pygame clock for smooth FPS
- Player drawn in purple
- Constant screen size

## Game feel goals (design vision)
- "One more run": restarting is instant, deaths feel fair and the
  player always knows why they died.
- Threats are telegraphed before they hit. The rover hitbox is slightly
  smaller than its drawing, so near misses are forgiven.
- Constant risk/reward decisions: combos, near-miss bonuses and rare
  rewards tempt the player to take risks.
- Difficulty escalates continuously, with peaks and short breathers.
- Every action gives feedback: particles, floating text, screen shake.
- Visual style: minimalist geometric shapes (no images). Muted Mars
  palette (rust, ochre, dust) with bright neon accents on important
  things (samples, power-ups, rover glow). HUD styled as rover telemetry.

## Architecture rules (the game will later be migrated to ROS 2)
- Everything in ONE file: game.py. No external images or assets:
  draw everything with pygame shapes.
- All configurable values as UPPERCASE constants at the top.
  They will become ROS parameters. No magic numbers in the code.
- Time-based logic: every speed is in pixels/second and every timer in
  seconds, using dt (seconds since last frame, capped at MAX_DT).
- Game states: START, PLAYING, PAUSED, GAME_OVER (plus any new screen
  a layer explicitly asks for).
- All game state lives in ONE GameState dataclass. It will become a ROS message.
- Input is separated from logic: the keyboard produces a command dict
  {"linear_x": float, "linear_y": float} (like a ROS Twist message), and
  apply_command(state, command, dt) moves the rover. Later a ROS
  subscriber will produce that command instead of the keyboard.
- Discrete actions are standalone functions: reset_game(), toggle_pause(),
  activate_powerup(kind). They will become ROS services.

## Code rules
- Code and comments in English, clear and simple.
- The "Game feel goals" describe the final vision. Only implement what
  the current layer asks. Do not add extra features.
- Ignore the backups folder.
- At the end of each task, explain briefly what changed and how to test it.