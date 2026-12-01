"""
Program Name:
Programmer/s: Caylie del Rosario, Soph Kawada, Abri Wisco, Sam Zantua

Description: TODO: fix
"""

from sys import exit
import pygame
from pathlib import Path
from pynnacle_nexus import *

# =========================================================================
# CONSTANTS
# =========================================================================
WINDOW_WIDTH = 1280
WINDOW_HEIGHT = 720
MAX_FPS = 60

## --- FILE DIRECTORIES --- ##
BASE_DIR = Path(__file__).resolve().parent
ASSETS_DIR = BASE_DIR / 'assets'
IMAGES_DIR = BASE_DIR / 'assets' / 'images'

## --- PINNACLE NEXUS --- ##
JOYSTICK_X = AnalogInput(A4)
JOYSTICK_Y = AnalogInput(A5)

B_SHIELD = Button(2) # upper left
LED_SHIELD = DigitalOutput(3)
B_MELEE = Button(4) # lower left
LED_MELEE = DigitalOutput(5)
B_RANGE = Button(7) # upper right
LED_RANGE = DigitalOutput(6)
B_DASH = Button(8) # lower right
LED_DASH = DigitalOutput(9)

# Get default centered value of joystick
DEFAULT_X, DEFAULT_Y = JOYSTICK_X.read(), JOYSTICK_Y.read()
# Shouldn't get messed up by hardware failure/people moving it
while DEFAULT_X == 0 or DEFAULT_Y == 0 or DEFAULT_X >= 600 or DEFAULT_Y >= 600:
    DEFAULT_X, DEFAULT_Y = JOYSTICK_X.read(), JOYSTICK_Y.read()
OFFSET = 10 # so it works with joysticks that have diff default x/y values

# MY JOYSTICK (WHEN POSITIONED ON THE LEFT)
    # Minimum value: 0 (far right/down) lower = right/down
    # Maximum value: 1023 (far left/up) higher = left/up
    # Middle value: x518 y 514

RIGHT_THRESHOLD = DEFAULT_X - OFFSET # x tilted below this = moves right
LEFT_THRESHOLD = DEFAULT_X + OFFSET  # x tilted above this = moves left
DOWN_THRESHOLD = DEFAULT_Y - OFFSET  # y tilted below this = moves down
UP_THRESHOLD = DEFAULT_Y + OFFSET    # y tilted above this = moves up

# Directions for ease of use in movement code
UP = -1   # towards 0
DOWN = 1  # towards WINDOW_HEIGHT
LEFT = -1 # towards 0
RIGHT = 1 # towards WINDOW_WIDTH

# =========================================================================
# CLASSES
# =========================================================================
class Character(pygame.sprite.Sprite):
    def __init__(self, filename, scale, initial_center : tuple):
        super().__init__()
        # TODO: allow for animation, might remove hard-coded image scaling
        self.image = pygame.image.load(IMAGES_DIR / filename).convert_alpha()
        img_scale = (self.image.width * scale, self.image.height * scale)
        self.image = pygame.transform.scale(self.image, img_scale)
        # Position rectangle at initial center location
        self.rect = self.image.get_frect(center=initial_center)
        # Game stats
        self.max_hp = 5        # maximum health stat
        self.hp = self.max_hp  # health remaining
        self.atk = 1           # damage dealt per attack
        self.speed = 100       # pixels moved per second

class Player(Character):
    def __init__(self, filename, img_scale, initial_center):
        super().__init__(filename, img_scale, initial_center)
        # Placeholders for images, really basic right now
        self.placeholder_base = pygame.image.load(IMAGES_DIR / "stick figure.png").convert_alpha()
        self.placeholder_base = pygame.transform.scale(self.placeholder_base, (80, 80))
        self.placeholder_dash = pygame.image.load(IMAGES_DIR / "placeholder dash.png").convert_alpha()
        self.placeholder_dash = pygame.transform.scale(self.placeholder_dash, (80, 80))
        self.placeholder_shield = pygame.image.load(IMAGES_DIR / "placeholder shield.png").convert_alpha()
        self.placeholder_shield = pygame.transform.scale(self.placeholder_shield, (80, 80))
        self.image = self.placeholder_base

        # Game stats
        self.speed = 200

        # Positioning
        self.facing_y = 0  # 1 is DOWN, -1 is UP
        self.facing_x = 0  # 1 is RIGHT, -1 is LEFT

        # Dash
        self.dash_ready = True
        self.is_dashing = False
        self.dash_speed = 400
        self.dash_direction = (0,0)
        self.dash_frame_counter = 0
        self.dash_max_frames = 10
        self.dash_cd_frame_count = 0
        self.dash_cd_max_frames = 30

        # Block
        self.block_ready = False
        self.is_blocking = False
        self.block_frame_counter = 0
        self.block_max_frames = 120
        self.block_cd_frame_count = 0
        self.block_cd_max_frames = 0


    # Starts dash
    def start_dash(self):
        if self.dash_ready: # Only dash when cooldown is done
            self.dash_direction = (self.facing_x, self.facing_y)
            if self.dash_direction == (0, 0): #not moving
                pass #don't dash if not moving
            else:
                self.dash_ready = False # Start dash cooldown
                self.is_dashing = True  # For update function

    # Regular movement functions
    def move(self):
        self.rect.x += self.speed * self.facing_x * dt
        self.rect.y += self.speed * self.facing_y * dt

    # Blocking functions
    def start_block(self):
        if self.block_ready and not self.is_blocking:
            self.is_blocking = True
            self.block_ready = False
    def stop_block(self):
        if self.is_blocking:
            self.is_blocking = False
            self.block_ready = False # Shouldn't be able to block until cd ends
            self.block_cd_max_frames = 60 + self.block_frame_counter
            self.block_frame_counter = 0

    def update(self):
        # Block
        if self.is_blocking:
            # Glow the button
            LED_SHIELD.on()
            self.block_frame_counter += 1 # per frame
            if self.block_frame_counter >= self.block_max_frames:
                self.stop_block()
        if not self.block_ready and not self.is_blocking:
            self.image = self.placeholder_base
            self.is_blocking = False # for safety purposes
            self.block_cd_frame_count += 1
            if self.block_cd_frame_count >= self.dash_cd_max_frames:
                self.block_cd_frame_count = 0
                self.block_ready = True
        if not self.is_blocking and self.block_ready:
            LED_SHIELD.off() # idk

        # Dash
        if self.is_dashing:
            # Change sprite TODO: proper animation here
            self.image = self.placeholder_dash
            # Move in the correct direction
            if self.dash_direction[0] != 0: # move left/right
                self.rect.x += self.dash_speed * self.dash_direction[0] * dt
            if self.dash_direction[1] != 0: # move up/down
                self.rect.y += self.dash_speed * self.dash_direction[1] * dt
            # Update frame count
            self.dash_frame_counter += 1
            # If dashing for a whole lotta frames, stop
            if self.dash_frame_counter >= self.dash_max_frames:
                self.is_dashing = False
                self.dash_frame_counter = 0
        else:
            self.image = self.placeholder_base
        # Cooldown once dash has ended
        if not self.dash_ready and not self.is_dashing:
            self.dash_cd_frame_count += 1
            if self.dash_cd_frame_count >= self.dash_cd_max_frames:
                self.dash_cd_frame_count = 0
                self.dash_ready = True
        # Edge detection
        if self.rect.top <= 0: self.rect.top = 0
        if self.rect.bottom >= WINDOW_HEIGHT: self.rect.bottom = WINDOW_HEIGHT
        if self.rect.left <= 0: self.rect.left = 0
        if self.rect.right >= WINDOW_WIDTH: self.rect.right = WINDOW_WIDTH

# =========================================================================
# INITIALIZATION
# =========================================================================
pygame.init()

## --- DISPLAY SURFACE --- ##
window = pygame.display.set_mode((WINDOW_WIDTH, WINDOW_HEIGHT))
pygame.display.set_caption("Untitled Game")

## -- GAME VARIABLES -- ##
clock = pygame.Clock()
Characters = pygame.sprite.Group()

## --- PLAYER CHARACTER --- ##
Player = Player(
    IMAGES_DIR / 'stick figure.png',
    1,
    (640, 360)
)
Characters.add(Player)

Running = True

# =========================================================================
# GAME LOOP
# =========================================================================
while Running:
    dt = clock.tick(MAX_FPS) / 1000 # Get time between frames in ms

    ## --- EVENT LOOP --- ##
    for event in pygame.event.get():
        if event.type == pygame.QUIT: Running = False

    ## --- CONSOLE INPUT --- ##
    x_move, y_move = JOYSTICK_X.read(), JOYSTICK_Y.read()

    # Dash
    if B_DASH.is_toggled() and not Player.is_blocking: # can't dash while blocking
        Player.start_dash()

    # Block
    if not Player.is_dashing: # can't block while dashing
        if B_SHIELD.read() == 0 and Player.block_ready:
            Player.start_block() # starts blocking
        elif B_SHIELD.read() == 0 and Player.is_blocking:
            pass # player is already blocking
        elif B_SHIELD.read() == 1 and Player.is_blocking:
            Player.stop_block() # prematurely stop blocking
        else: pass

    # Regular movement
    if not Player.is_dashing and not Player.is_blocking:
        # Face right/left (higher x_move = left)
        if not(x_move > LEFT_THRESHOLD or x_move < RIGHT_THRESHOLD):
            Player.facing_x = 0
        elif x_move > LEFT_THRESHOLD: Player.facing_x = LEFT
        elif x_move < RIGHT_THRESHOLD: Player.facing_x = RIGHT
        else: Player.facing_x = 0
        # Face up/down (higher y_move = up)
        if not(y_move < UP_THRESHOLD or y_move > DOWN_THRESHOLD):
            Player.facing_y = 0
        elif y_move < DOWN_THRESHOLD: Player.facing_y = DOWN
        elif y_move > UP_THRESHOLD: Player.facing_y = UP
        else: Player.facing_y = 0
        # Ensures player only moves regularly if not dashing or blocking
        Player.move()

    ## --- DRAWING --- ##
    window.fill((255, 255, 255))

    Characters.update()
    Characters.draw(window)
    pygame.display.update()

# =========================================================================
# CLEANUP
# =========================================================================
pygame.quit() # closes the window
exit()