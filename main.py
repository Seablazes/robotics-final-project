"""
Program Name:
Programmer/s: Caylie del Rosario, Soph Kawada, Abri Wisco, Sam Zantua

Description: TODO: fix game
"""

from sys import exit
import pygame
from pathlib import Path
from pynnacle_nexus import *
import random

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
PLAYER_SPRITES = IMAGES_DIR / "Cass"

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

## --- GAME CONSTANTS --- ##
PLAYER_MAX_BLOCKING_FRAMES = 60
PLAYER_MAX_DASHING_FRAMES = 10
PLAYER_MELEE_DURATION = 10
ZOMBIE_MAX_CD_FRAMES = 120
INVULNERABILITY_DURATION = 1.0 # invulnerability after being attacked
FIREBALL_SPEED = 100 # movement speed of Longy's projectiles

# =========================================================================
# CLASSES
# =========================================================================
## --- ANIMATION --- ##
class Animation(object):
    def __init__(self, folder, prefix, n, rate, scale=0.4):
        # <Animation>.frames returns the images in an animation/spritesheet
        self.frames = []
        for i in range(0, n):
            img = pygame.image.load(folder / f"{prefix}_{i}.png").convert_alpha()
            img = pygame.transform.scale(img, (img.width * scale, img.height * scale))
            self.frames.append(img)
        # <Animation>.rate is used for animation timing
        self.rate = rate
    def flip_frames(self):
        flipped = []
        for frame in self.frames:
            flipped.append(pygame.transform.flip(frame, True, False))
        self.frames = flipped

## --- PLAYER --- ##
class Player(pygame.sprite.Sprite):
    def __init__(self, initial_center):
        super().__init__()
        # Game stats
        self.max_hp = 5.0  # 5 hearts total (zombies deal 0.5 damage)
        self.hp = self.max_hp  # health remaining
        self.atk = 1  # damage dealt per attack
        self.speed = 100  # pixels moved per second

        # Load base animations
        self.anim_run_right = Animation(PLAYER_SPRITES / "move", "side", 3, 0.3)
        self.anim_run_left = Animation(PLAYER_SPRITES / "move", "side", 3, 0.3)
        self.anim_run_left.flip_frames()
        self.anim_run_front = Animation(PLAYER_SPRITES / "move", "front", 3, 0.3)
        self.anim_idle = Animation(PLAYER_SPRITES / "idle", "idle", 2, 0.15)
        self.anim_shield = Animation(PLAYER_SPRITES / "shield", "shield", 3, 0.3)
        self.anim_melee = Animation(PLAYER_SPRITES / "melee", "melee", 5, 0.5)

        # Initial animation
        self.anim_current = self.anim_idle.frames
        self.anim_index = 0  # tracker for current image
        self.anim_rate = self.anim_idle.rate # set initial animation frame rate
        self.image = self.anim_current[self.anim_index]  # set initial image

        # Positioning
        self.rect = self.image.get_frect(center=initial_center)
        self.facing_y = 0  # 1 is DOWN, -1 is UP
        self.facing_x = 0  # 1 is RIGHT, -1 is LEFT
        self.speed = 200

        # Attacks
        self.melee_ready = True
        self.melee_frame_counter = 0
        self.is_melee_attacking = False # used for both ranged and melee
        # rectangle slightly larger than player for melee attack range
        self.melee_range_box = pygame.Rect(self.rect.centerx, self.rect.centery, 210, 210)

        # Dash
        self.dash_ready = True
        self.is_dashing = False
        self.dash_speed = 500
        self.dash_direction = (0,0)
        self.dash_frame_counter = 0
        self.dash_cd_frame_count = 0
        self.dash_cd_max_frames = 30

        # Block
        self.block_ready = True
        self.is_blocking = False
        self.blocking_frame_count = 0
        self.block_cd_frame_count = 0
        self.block_cd_max_frames = 0

    # Change animations
    def change_animation(self, target : Animation):
        self.anim_current = target.frames
        self.anim_rate = target.rate
        self.anim_index = 0

    # Starts close-ranged attack
    def start_melee(self):
        if self.melee_ready and not self.is_melee_attacking:
            self.change_animation(self.anim_melee)
            self.is_melee_attacking = True
            self.melee_ready = False

    # Starts and ends block
    def start_block(self):
        if self.block_ready and not self.is_dashing:
            self.change_animation(self.anim_shield)
            self.is_blocking = True
            self.block_ready = False
    def end_block(self):
        if self.is_blocking:
            self.change_animation(self.anim_idle)
            self.is_blocking = False
            self.block_cd_max_frames = self.blocking_frame_count * 2
            self.blocking_frame_count = 0

    # Starts dash
    def start_dash(self):
        # Only dash when cooldown is done, and not doing the other stuff
        if self.dash_ready and not self.is_blocking and not self.is_melee_attacking:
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

    def update(self):
        # Animate current thing
        self.anim_index += self.anim_rate
        if self.anim_index >= len(self.anim_current):
            self.anim_index = 0
        self.image = self.anim_current[int(self.anim_index)]

        # Update melee attack
        if self.is_melee_attacking:
            self.melee_frame_counter += 1
            if self.melee_frame_counter >= PLAYER_MELEE_DURATION:
                for enemy in Zombies: # should only hit nearby zombies
                    enemy.hit(self.melee_range_box)
                self.melee_ready = True
                self.is_melee_attacking = False
                self.melee_frame_counter = 0
                self.change_animation(self.anim_idle)

        # Update block
        if self.is_blocking:
            self.blocking_frame_count += 1
            if self.blocking_frame_count >= PLAYER_MAX_BLOCKING_FRAMES:
                self.end_block()
        elif not self.is_blocking and not self.block_ready:
            # Cooldown is happening
            self.block_cd_frame_count += 1
            if self.block_cd_frame_count >= self.block_cd_max_frames:
                # End cooldown
                self.block_cd_frame_count = 0
                self.block_cd_max_frames = 0
                self.block_ready = True

        # Update dash
        if self.is_dashing:
            # Move in the correct direction
            if self.dash_direction[0] != 0: # move left/right
                self.rect.x += self.dash_speed * self.dash_direction[0] * dt
            if self.dash_direction[1] != 0: # move up/down
                self.rect.y += self.dash_speed * self.dash_direction[1] * dt
            # Update frame count
            self.dash_frame_counter += 1
            # If dashing for a whole lotta frames, stop
            if self.dash_frame_counter >= PLAYER_MAX_DASHING_FRAMES:
                self.is_dashing = False
                self.dash_frame_counter = 0
        # Cooldown once dash has ended
        if not self.dash_ready and not self.is_dashing:
            self.dash_cd_frame_count += 1
            if self.dash_cd_frame_count >= self.dash_cd_max_frames:
                self.dash_cd_frame_count = 0
                self.dash_ready = True

        self.rect.clamp_ip(window.get_rect()) # Edge detection
        self.melee_range_box.center = (self.rect.centerx, self.rect.centery)  # Melee range box follows player

## --- ZOMBIES --- ##
class Zombie(pygame.sprite.Sprite):
    def __init__(self, image_path, zombie_type, pos):
        super().__init__()
        self.image = pygame.image.load(image_path).convert_alpha()
        self.image = pygame.transform.scale(self.image, (100, 100))
        self.rect = self.image.get_frect(center=pos)
        self.type = zombie_type
        # Used for positioning
        self.facing_x = 0  # Used for attack positioning
        self.facing_y = 0
        # Stats for zombies
        self.hp = 2
        if zombie_type == "punchy":
            self.speed = 100   # A bit slower than Cass
        elif zombie_type == "longy":
            self.speed = 20    # Slow / mostly stationary
            self.attack_x = 0  # direction of attack not bound to facing
            self.attack_y = 0
        elif zombie_type == "dashy":
            self.speed = 260   # Fast
        self.is_attacking = False
        self.attack_cd_frame_count = 0
        self.on_cooldown = False

    def hit(self, hit_rect):
        if self.rect.colliderect(hit_rect):
            self.hp -= 1
            if self.hp <= 0:
                Zombies.remove(self)
                self.kill()

    def move_towards_player(self, player_rect):
        if self.rect.centerx < player_rect.centerx: # Player to the right
            self.rect.centerx += self.speed * dt
            self.facing_x = RIGHT
        elif self.rect.centerx > player_rect.centerx: # Player to the left
            self.rect.centerx -= self.speed * dt
            self.facing_x = LEFT
        if self.rect.centery < player_rect.centery: # Player below zombie
            self.rect.centery += self.speed * dt
            self.facing_y = DOWN
        elif self.rect.centery > player_rect.centery: # Player above zombie
            self.rect.centery -= self.speed * dt
            self.facing_y = UP

    # Zombie attack-related methods
    def start_attack_cooldown(self):
        self.on_cooldown = True
    def attack(self, player_rect):
        if not self.on_cooldown:
            self.is_attacking = True
            if self.type == "punchy":
                # animation goes here
                Player.hp -= 0.5
            elif self.type == "longy":
                # Position fireball left/right
                if player_rect.top - 20 <= self.rect.centerx <= player_rect.bottom + 20:
                    self.attack_x = 0
                elif self.rect.centerx < player_rect.centerx:
                    self.attack_x = RIGHT
                elif self.rect.centerx > player_rect.centerx:
                    self.attack_x = LEFT
                # Position fireball top/bottom
                if player_rect.right - 20 <= self.rect.centery <= player_rect.left + 20:
                    self.attack_y = 0
                elif self.rect.centery < player_rect.centery:
                    self.attack_y = DOWN
                elif self.rect.centery > player_rect.centery:
                    self.attack_y = UP
                # Summon fireball
                Projectiles.add(Fireball((self.rect.centerx, self.rect.centery),
                         (self.attack_x, self.attack_y)))
            elif self.type == "dashy":
                Player.hp -= 0.5
                # Run away!
                self.facing_x = random.choice([LEFT, 0, RIGHT])
                if self.facing_x == 0: self.facing_y = random.choice([UP, DOWN])
                else: self.facing_y = random.choice([UP, 0, DOWN])
            self.is_attacking = False
            self.on_cooldown = True

    def update(self, player_rect):
        # Move
        if self.type == "punchy":
            self.move_towards_player(player_rect)
        elif self.type == "longy":
            # moves into view
            if self.rect.centerx <= 100: self.rect.centerx += self.speed * dt
            elif self.rect.centerx >= WINDOW_WIDTH - 100: self.rect.centerx -= self.speed * dt
            if self.rect.centery <= 100: self.rect.centery += self.speed * dt
            elif self.rect.centery >= WINDOW_HEIGHT - 100: self.rect.centery -= self.speed * dt
            # has a small chance of moving towards the player
            if random.randint(0, 3) == 3:
                self.move_towards_player(player_rect)
        elif self.type == "dashy":
            if self.on_cooldown:
                # Runs away if not seeking to Kill
                self.rect.centerx += self.speed * self.facing_x * dt
                self.rect.centery += self.speed * self.facing_y * dt
            else:
                self.move_towards_player(player_rect)

        # Manage attack cooldown
        if self.on_cooldown:
            self.attack_cd_frame_count += 1
            if self.attack_cd_frame_count >= ZOMBIE_MAX_CD_FRAMES:
                # Reset cooldown
                self.on_cooldown = False
                self.attack_cd_frame_count = 0

class Fireball(pygame.sprite.Sprite): # Projectiles
    def __init__(self, pos : tuple, direction : tuple):
        super().__init__()
        self.image = pygame.image.load(IMAGES_DIR / 'cass.png').convert_alpha()
        self.image = pygame.transform.scale(self.image, (80, 80))
        self.rect = self.image.get_frect(center=pos)
        self.direction = direction
        self.projectile_type = "Fireball"

    def update(self):
        # Move in direction
        self.rect.centerx += FIREBALL_SPEED * self.direction[0] * dt
        self.rect.centery += FIREBALL_SPEED * self.direction[1] * dt
        # Remove out-of-bounds fireball
        if self.rect.centerx >= WINDOW_WIDTH or self.rect.centerx <= 0:
            self.die()
        if self.rect.centery >= WINDOW_HEIGHT or self.rect.centery <= 0:
            self.die()

    def die(self):
        Projectiles.remove(self)
        self.kill()

# =========================================================================
# INITIALIZATION
# =========================================================================
pygame.init()

## --- DISPLAY SURFACE --- ##
window = pygame.display.set_mode((WINDOW_WIDTH, WINDOW_HEIGHT))
pygame.display.set_caption("Untitled Game")

## --- FONT -- ##
font = pygame.font.SysFont("arial", 20)

## --- SPRITES --- ##
Player = Player((640, 360))
Zombies = pygame.sprite.Group()
Projectiles = pygame.sprite.Group()

## --- GAME TIMERS --- ##
clock = pygame.Clock()
invulnerable_timer = 0.0  # Not instant death when touch zombie
spawn_timer = 0.0
spawn_interval = 2.0      # Spawns a zombie every 2 seconds
game_timer = 30.0         # 5 minutes = 300 seconds (change to 15.0 for quick testing)
game_state = "PLAYING"    # "PLAYING", "WIN", or "LOSE"

Running = True

## --- ZOMBIES --- ##
def spawn_zombie():
    position = random.choice([
        (random.randint(0, WINDOW_WIDTH), -50), # top
        (random.randint(0, WINDOW_WIDTH), WINDOW_HEIGHT + 50), #bottom
        (-50, random.randint(0, WINDOW_HEIGHT)), #left
        (WINDOW_WIDTH + 50, random.randint(0, WINDOW_HEIGHT)) #right
    ]) #start from the edge and randomly appears

    #Punchy is most common (60%), Longy (25%), Dashy least common (15%)
    chance = random.randint(1, 100)
    if chance <= 60:  # 1 to 60 = 60% chance
        z_type = "punchy"
        img_path = IMAGES_DIR / "punchy.png"
    elif chance <= 85:  # 61 to 85 = 25% chance
        z_type = "longy"
        img_path = IMAGES_DIR / "longy.png"
    else:  # 86 to 100 = 15% chance
        z_type = "dashy"
        img_path = IMAGES_DIR / "dashy.png"

    Zombies.add(Zombie(img_path, z_type, position))

# =========================================================================
# GAME LOOP
# =========================================================================
while Running:
    dt = clock.tick(MAX_FPS) / 1000 # Get time between frames in ms

    ## --- INPUTS --- ##
    for event in pygame.event.get():
        if event.type == pygame.QUIT: Running = False

    if game_state == "PLAYING":
        x_move, y_move = JOYSTICK_X.read(), JOYSTICK_Y.read()

        # Attack
        if B_MELEE.is_toggled() and not Player.is_blocking and not Player.is_dashing:
            Player.start_melee()

        # Block
        if B_SHIELD.read() == 0: # reads 0 when pressed
            if not Player.is_dashing and not Player.is_melee_attacking:
                Player.start_block() # attempt to start block
        if B_SHIELD.read() == 1 and Player.is_blocking:
            Player.end_block()

        # Dash
        if B_DASH.is_toggled():
            Player.start_dash()

        # Regular movement
        if not Player.is_dashing and not Player.is_blocking and not Player.is_melee_attacking:
            initial_direction = (Player.facing_x, Player.facing_y)
            # Face right/left (higher x_move = left)
            x_tilted = (x_move > LEFT_THRESHOLD or x_move < RIGHT_THRESHOLD)
            if not x_tilted: Player.facing_x = 0
            elif x_move > LEFT_THRESHOLD: Player.facing_x = LEFT
            elif x_move < RIGHT_THRESHOLD: Player.facing_x = RIGHT
            else: Player.facing_x = 0
            # Face up/down (higher y_move = up)
            y_tilted = (y_move < UP_THRESHOLD or y_move > DOWN_THRESHOLD)
            if not y_tilted: Player.facing_y = 0
            elif y_move < DOWN_THRESHOLD: Player.facing_y = DOWN
            elif y_move > UP_THRESHOLD: Player.facing_y = UP
            else: Player.facing_y = 0

            # Did direction change?
            x_direction_changed = Player.facing_x != initial_direction[0]
            y_direction_changed = Player.facing_y != initial_direction[1]
            direction_changed = x_direction_changed or y_direction_changed

            # If x-direction changed, change animation
            if x_tilted and x_direction_changed:
                if Player.facing_x == RIGHT:
                    Player.change_animation(Player.anim_run_right)
                elif Player.facing_x == LEFT:
                    Player.change_animation(Player.anim_run_left)
            # If y-direction changed, change animation
            elif not x_tilted and y_tilted and y_direction_changed:
                if Player.facing_y == DOWN:
                    Player.change_animation(Player.anim_run_front)
                elif Player.facing_y == UP:
                    Player.change_animation(Player.anim_run_right)
                else:
                    Player.change_animation(Player.anim_idle)
            # Set idle animation if not moving
            if direction_changed and Player.facing_x == 0 and Player.facing_y == 0:
                Player.change_animation(Player.anim_idle)
            # Ensures player only moves regularly if not dashing or blocking
            Player.move()

        ## --- UPDATES --- ##
        Player.update()
        Zombies.update(Player.rect)
        Projectiles.update()

        # Spawn New Zombies
        spawn_timer += dt
        if spawn_timer >= spawn_interval:
            spawn_timer = 0.0
            spawn_zombie()

        # Projectiles Do Damage
        for projectile in Projectiles:
            if projectile.projectile_type == "Fireball":
                if Player.rect.colliderect(projectile.rect):
                    if invulnerable_timer <= 0 and not Player.is_blocking and not Player.is_dashing:
                        Player.hp -= 0.5
                        invulnerable_timer = INVULNERABILITY_DURATION
                    projectile.die()

        # Zombies Attack
        for zombie in Zombies:
            if zombie.type == "punchy":
                if Player.rect.colliderect(zombie.rect) and invulnerable_timer <= 0 and not Player.is_blocking and not Player.is_dashing:
                    zombie.attack(Player.rect)  # zombie attempts to attack.
                    invulnerable_timer = INVULNERABILITY_DURATION  # TODO: make it so that it only starts whenever player is hit
            elif zombie.type == "longy":
                # Longy always tries to attack regardless of player distance
                zombie.attack(Player.rect)
            elif zombie.type == "dashy":
                if Player.rect.colliderect(zombie.rect) and invulnerable_timer <= 0 and not Player.is_blocking and not Player.is_dashing:
                    zombie.attack(Player.rect)  # zombie attempts to attack.
                    invulnerable_timer = INVULNERABILITY_DURATION
            # Check if player lost
            if Player.hp <= 0 and game_state != "WIN":
                Player.hp = 0
                game_state = "LOSE"
                break

        # Update Timers
        if invulnerable_timer > 0:
            invulnerable_timer -= dt
        game_timer -= dt
        if game_timer <= 0 and game_state != "LOSE":
            game_timer = 0
            game_state = "WIN"

    ## --- DRAWING --- ##
    window.fill((255, 255, 255))

    # Draw Game
    if game_state == "PLAYING":
        # pygame.draw.rect(window, "Red", Player.melee_range_box)

        window.blit(Player.image, Player.rect)
        Zombies.draw(window)
        Projectiles.draw(window)

        # Draw Rune Timer (Top Center)
        minutes = int(game_timer // 60)
        seconds = int(game_timer % 60)
        timer_surface = font.render("Charm School - Time Left: " + str(minutes) + ":" + str(seconds) + " | Hearts: " + str(Player.hp), True,(10,52,99),(255,255,255))
        window.blit(timer_surface, (20, 20))
    # Draw Win Message
    elif game_state == "WIN":
        win_surface = font.render("YOU WIN! RUNE UNLOCKED!", True, (34, 139, 34))
        win_rect = win_surface.get_rect(center=(WINDOW_WIDTH // 2, WINDOW_HEIGHT // 2))
        window.blit(win_surface, win_rect)
    # Draw Lose Message
    elif game_state == "LOSE":
        lose_surface = font.render("YOU LOSE! GAME OVER", True, (180, 30, 30))
        lose_rect = lose_surface.get_rect(center=(WINDOW_WIDTH // 2, WINDOW_HEIGHT // 2))
        window.blit(lose_surface, lose_rect)
    pygame.display.update()

# =========================================================================
# CLEANUP
# =========================================================================
pygame.quit() # closes the window
exit()