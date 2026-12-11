"""
Program Name: Charm School Apocalypse
Programmer/s: Caylie del Rosario, Soph Kawada, Abri Wisco, Sam Zantua

Description:
Game where zombies have taken over your school and you have to fight them
"""

from sys import exit
import pygame
from pathlib import Path
from pynnacle_nexus import *
import random

# =========================================================================
# CONSTANTS
# =========================================================================
# For rendering the window
WINDOW_WIDTH = 1280
WINDOW_HEIGHT = 720

# For positioning in-game objects
GAME_AREA_TOP = 200
GAME_AREA_BOTTOM = 720
GAME_AREA_LEFT = 0
GAME_AREA_RIGHT = 1280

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
B_RANGE = Button(4) # upper right
LED_RANGE = DigitalOutput(5)
B_MELEE = Button(7) # lower left
LED_MELEE = DigitalOutput(6)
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
PLAYER_MAX_DASH_CD = 30
PLAYER_MELEE_DURATION = 10
ZOMBIE_MAX_CD_FRAMES = 120
PLAYER_DASH_SPEED = 600
INVULNERABILITY_DURATION = 1.0 # invulnerability after being attacked
FIREBALL_SPEED = 100 # movement speed of Longy's projectiles
POWERUP_DURATION = 5.0
POWERUP_DISAPPEAR_TIME = 4.0
RANGE_COOLDOWN_FRAMES = 30

GAME_DURATION = 180.0 # in seconds

GAME_DURATION = 30.0

# =========================================================================
# CLASSES
# =========================================================================
## --- ANIMATION --- ##
class Animation(object):
    def __init__(self, folder, prefix, n, rate, scale=0.4):
        # <Animation>.frames returns the images in an animation/spritesheet
        self.frames = []
        for number in range(0, n):
            img = pygame.image.load(folder / f"{prefix}_{number}.png").convert_alpha()
            img = pygame.transform.scale(img, (img.width * scale, img.height * scale))
            self.frames.append(img)
        # <Animation>.rate is used for animation timing
        self.rate = rate
    def flip_horizontal(self):
        flipped = []
        for frame in self.frames:
            flipped.append(pygame.transform.flip(frame, True, False))
        self.frames = flipped
    def flip_vertical(self):
        flipped = []
        for frame in self.frames:
            flipped.append(pygame.transform.flip(frame, False, True))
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
        self.anim_run_left.flip_horizontal()
        self.anim_run_front = Animation(PLAYER_SPRITES / "move", "front", 3, 0.3)
        self.anim_idle = Animation(PLAYER_SPRITES / "idle", "idle", 2, 0.15)
        self.anim_shield = Animation(PLAYER_SPRITES / "shield", "shield", 3, 0.3)
        self.anim_melee = Animation(PLAYER_SPRITES / "melee", "melee", 5, 0.5)
        self.anim_hurt = Animation(PLAYER_SPRITES / "hurt", "hurt", 3, 0.3)
        self.anim_dash = Animation(PLAYER_SPRITES / "dash", "dash", 2, 0.3)
        self.anim_dash_flipped = Animation(PLAYER_SPRITES / "dash", "dash", 2, 0.3)
        self.anim_dash_flipped.flip_horizontal()
        self.anim_dash_boosted = Animation(PLAYER_SPRITES / "dash", "dash_boosted", 2, 0.3)
        self.anim_dash_boosted_flipped = Animation(PLAYER_SPRITES / "dash", "dash_boosted", 2, 0.3)
        self.anim_dash_boosted_flipped.flip_horizontal()
        self.anim_range = Animation(PLAYER_SPRITES / "range", "range", 2, 0.5)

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
        self.is_melee_attacking = False # used for melee
        # rectangle slightly larger than player for melee attack range
        self.melee_range_box = pygame.Rect(self.rect.centerx, self.rect.centery, 210, 210)

        #range attack
        self.range_ready = True
        self.range_cd_frame_count = 0

        # Dash
        self.dash_ready = True
        self.is_dashing = False
        self.dash_direction = (0,0)
        self.dash_frame_counter = 0
        self.dash_cd_frame_count = 0

        #Power-ups
        self.active_powerup = None
        self.powerup_timer = 0.0
        self.phasing = False
        self.dash_hit_zombies = set()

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

    # Starts long-ranged attack
    def start_range(self):
        if self.range_ready:
            if self.facing_x == 0 and self.facing_y == 0:
                direction = (RIGHT, 0)
            else:
                direction = (self.facing_x, self.facing_y)
            Projectiles.add(
                CassProjectile(
                    self.rect.centerx,
                    self.rect.centery,
                    direction
                )
            )
            self.change_animation(self.anim_range)
            self.range_ready = False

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
        self.dash_direction = (self.facing_x, self.facing_y)
        if self.dash_direction == (0, 0): #not moving
            pass #don't dash if not moving
        else:
            Player.end_block() # Interrupt block
            Player.melee_ready = True # Interrupt melee
            Player.is_melee_attacking = False
            Player.melee_frame_counter = 0
            self.dash_hit_zombies.clear()
            self.dash_ready = False # Start dash cooldown
            self.is_dashing = True  # For update function
            if self.active_powerup == "dash_damage":
                if self.dash_direction[0] == LEFT:
                    self.change_animation(self.anim_dash_boosted_flipped)
                else:
                    self.change_animation(self.anim_dash_boosted)
            else:
                if self.dash_direction[0] == LEFT:
                    self.change_animation(self.anim_dash_flipped)
                else:
                    self.change_animation(self.anim_dash)

    # Cass has been hit!
    def hit(self):
        global invulnerable_timer
        if invulnerable_timer > 0 or self.is_blocking or self.is_dashing:
            pass # girl is invulnerable
        else:
            self.change_animation(self.anim_hurt)
            self.hp -= 0.5
            invulnerable_timer = INVULNERABILITY_DURATION

    # Activate a collected power-up
    def activate_powerup(self, powerup_type):
        # Health is permanent and does not occupy the temporary power-up slot
        if powerup_type == "health":
            health_increase = min(1, 5 - self.max_hp)
            if health_increase > 0:
                self.max_hp += health_increase
                self.hp = min(self.hp + health_increase, self.max_hp)
            return
        # Only one temporary power-up can be active at a time
        if self.active_powerup is not None:
            return
        self.active_powerup = powerup_type
        self.powerup_timer = POWERUP_DURATION
        if powerup_type == "strength":
            self.atk = 2
        elif powerup_type == "phasing":
            self.phasing = True

    # Update and expire temporary powerups
    def update_powerup(self):
        if self.active_powerup is not None:
            self.powerup_timer -= dt
            if self.powerup_timer <= 0:
                if self.active_powerup == "strength":
                    self.atk = 1
                elif self.active_powerup == "phasing":
                    self.phasing = False
                self.active_powerup = None
                self.powerup_timer = 0.0

    # Regular movement functions
    def move(self):
        dx = self.speed * self.facing_x * dt
        dy = self.speed * self.facing_y * dt
        self.move_with_obstacles(dx, dy)

    def move_with_obstacles(self, dx, dy):
        if self.phasing or self.is_dashing:
            self.rect.x += dx
            self.rect.y += dy
            return
        self.rect.x += dx
        self.rect.y += dy
        for obstacle in Obstacles:
            if self.rect.colliderect(obstacle.rect):
                if dx > 0: self.rect.right = obstacle.rect.left # moving right
                elif dx < 0: self.rect.left = obstacle.rect.right # moving left
                if dy > 0:  self.rect.bottom = obstacle.rect.top # moving down
                elif dy < 0: self.rect.top = obstacle.rect.bottom # moving up
        self.rect.clamp_ip(window.get_rect())  # Edge detection
        # Don't leave the building just yet
        if self.rect.centery <= GAME_AREA_TOP: self.rect.centery = GAME_AREA_TOP

    def update(self):
        # Animate current thing
        self.anim_index += self.anim_rate
        if self.anim_index >= len(self.anim_current):
            self.anim_index = 0
            if self.anim_current == self.anim_hurt.frames:
                self.change_animation(self.anim_idle) # hurt animation can be interrupted
        self.image = self.anim_current[int(self.anim_index)]
        if self.active_powerup == "phasing": self.image.set_alpha(128)
        else: self.image.set_alpha(255)

        # Update melee attack
        if self.is_melee_attacking:
            self.melee_frame_counter += 1
            if self.melee_frame_counter >= PLAYER_MELEE_DURATION:
                # End melee attack
                for enemy in Zombies: # should only hit nearby zombies
                    enemy.hit(self.melee_range_box, self.atk)
                self.melee_ready = True
                self.is_melee_attacking = False
                self.melee_frame_counter = 0
                self.change_animation(self.anim_idle)

        # Update ranged attack cooldown
        if not self.range_ready:
            self.range_cd_frame_count += 1

            if self.range_cd_frame_count >= RANGE_COOLDOWN_FRAMES:
                self.range_ready = True
                self.range_cd_frame_count = 0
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
            # Move in the correct direction, totally disregarding obstacles
            if self.dash_direction[0] != 0:  # move left/right
                self.rect.x += PLAYER_DASH_SPEED * self.dash_direction[0] * dt
            if self.dash_direction[1] != 0:  # move up/down
                self.rect.y += PLAYER_DASH_SPEED * self.dash_direction[1] * dt
            # Dash damage: each zombie can only be hit once per dash
            if self.active_powerup == "dash_damage":
                for enemy in list(Zombies):
                    if enemy.rect.colliderect(self.rect) and enemy not in self.dash_hit_zombies:
                        self.dash_hit_zombies.add(enemy)
                        enemy.hit(self.rect, 1)

        # Update frame count
        self.dash_frame_counter += 1
        # If dashing for a whole lotta frames, stop
        if self.dash_frame_counter >= PLAYER_MAX_DASHING_FRAMES:
            self.is_dashing = False
            self.dash_frame_counter = 0
            self.facing_x, self.facing_y = 0, 0
        # Cooldown once dash has ended
        if not self.dash_ready and not self.is_dashing:
            self.dash_cd_frame_count += 1
            if self.dash_cd_frame_count >= PLAYER_MAX_DASH_CD:
                self.dash_cd_frame_count = 0
                self.dash_ready = True

        self.rect.clamp_ip(window.get_rect()) # Edge detection
        # Don't leave the building just yet
        if self.rect.centery <= GAME_AREA_TOP: self.rect.centery = GAME_AREA_TOP

        self.melee_range_box.center = (self.rect.centerx, self.rect.centery)  # Melee range box follows player

## --- ZOMBIES --- ##
class Zombie(pygame.sprite.Sprite):
    def __init__(self, zombie_type, pos):
        super().__init__()
        self.type = zombie_type
        # Stats for zombies
        self.hp = 2
        if zombie_type == "punchy":
            self.speed = 90  # A bit slower than Cass
            self.animation_rate = 0.3
        elif zombie_type == "longy":
            self.speed = 20  # Slow / mostly stationary
            self.attack_x = 0  # direction of attack not bound to facing
            self.attack_y = 0
            self.animation_rate = 0.3
        elif zombie_type == "dashy":
            self.speed = 260  # Fast
            self.animation_rate = 0.5

        # Load animations. All zombies are drawn facing left by default
        self.anim_move_left = Animation(IMAGES_DIR / self.type, f"{self.type}_move", 3, self.animation_rate)
        self.anim_move_right = Animation(IMAGES_DIR / self.type, f"{self.type}_move", 3, self.animation_rate)
        self.anim_move_right.flip_horizontal()
        self.anim_attack = Animation(IMAGES_DIR / self.type, f"{self.type}_attack", 3, 0.3)
        self.anim_attack_flipped = Animation(IMAGES_DIR / self.type, f"{self.type}_attack", 3, 0.3)
        self.anim_attack_flipped.flip_horizontal()
        self.anim_die = Animation(IMAGES_DIR, "pop", 2, 0.3)

        # Initial animation
        self.anim_current = self.anim_move_right.frames
        self.anim_rate = self.anim_move_right.rate  # set initial animation frame rate
        self.anim_index = 0  # tracker for current image
        self.image = self.anim_current[self.anim_index]  # set initial image
        self.rect = self.image.get_frect(center=pos)
        self.animation_cycle_done = False

        # Used for positioning
        self.facing_x = 0
        self.facing_y = 0

        # Used for attacking
        self.is_attacking = False
        self.current_attack_duration = 0
        self.attack_cd_frame_count = 0
        self.on_cooldown = False

    # Change animations
    def change_animation(self, target: Animation):
        self.anim_current = target.frames
        self.anim_rate = target.rate
        self.anim_index = 0

    def hit(self, hit_rect, damage=1):
        if self.rect.colliderect(hit_rect):
            self.hp -= damage
            if self.hp <= 0 and self.anim_current != self.anim_die.frames:
                self.change_animation(self.anim_die)
                spawn_powerup(self.rect.center)

    def move_towards_player(self, player_rect):
        # move towards player x
        if self.rect.centerx < player_rect.centerx: self.facing_x = RIGHT
        elif self.rect.centerx > player_rect.centerx: self.facing_x = LEFT
        # move towards player y
        if self.rect.centery < player_rect.centery: self.facing_y = DOWN
        elif self.rect.centery > player_rect.centery: self.facing_y = UP
        # stop that weird bugging out the zombies do
        if player_rect.left - 20 <= self.rect.centerx <= player_rect.right + 20: self.facing_x = 0
        if player_rect.top - 20 <= self.rect.centerx <= player_rect.bottom + 20: self.facing_y = 0
        # move for real
        self.rect.centerx += self.facing_x * self.speed * dt
        self.rect.centery += self.facing_y * self.speed * dt
        # avoid going onto the back wall of the room
        if self.rect.centery <= GAME_AREA_TOP: self.rect.centery = GAME_AREA_TOP

    # Zombie attack-related methods
    def start_attack_cooldown(self):
        self.on_cooldown = True
    def ready_attack(self):
        if not self.on_cooldown and not self.is_attacking:
            self.is_attacking = True
            if self.facing_x == RIGHT: self.change_animation(self.anim_attack_flipped)
            else: self.change_animation(self.anim_attack)

    def update(self, player_rect):
        initial_facing_x = self.facing_x

        # Animate self
        self.anim_index += self.anim_rate
        if self.anim_index >= len(self.anim_current):
            self.anim_index = 0
            self.animation_cycle_done = True
        else:
            self.animation_cycle_done = False
        self.image = self.anim_current[int(self.anim_index)]

        # Move if not attacking or dying
        if not self.is_attacking and not self.anim_current == self.anim_die:
            if self.type == "punchy":
                self.move_towards_player(player_rect)
            elif self.type == "longy":
                # moves into view
                if self.rect.centery <= GAME_AREA_TOP + 100:
                    self.rect.centery += self.speed * dt
                elif self.rect.centery >= GAME_AREA_BOTTOM - 100:
                    self.rect.centery -= self.speed * dt
                if self.rect.centerx <= GAME_AREA_LEFT + 100:
                    self.rect.centerx += self.speed * dt
                elif self.rect.centerx >= GAME_AREA_RIGHT - 100:
                    self.rect.centerx -= self.speed * dt
                # has a small chance of moving towards the player
                if random.randint(0, 5) == 5:
                    self.move_towards_player(player_rect)
            elif self.type == "dashy":
                if self.on_cooldown:
                    # Runs away if not seeking to Kill
                    self.rect.centerx += self.speed * self.facing_x * dt
                    self.rect.centery += self.speed * self.facing_y * dt
                else:
                    self.move_towards_player(player_rect)
        # If attacking, check if the current animation is done yet.
        elif self.animation_cycle_done:
            # Deals damage
            if self.type == "punchy" or self.type == "dashy":
                if self.rect.colliderect(Player.rect):
                    Player.hit()
            elif self.type == "longy":
                # Summon fireball, with slight offset so it generates at his mouth lol
                Projectiles.add(Fireball(self.rect.centerx, self.rect.centery - 5, Player.rect))
            # Prepare to run away if dashy
            if self.type == "dashy":
                self.facing_x = random.choice([LEFT, 0, RIGHT])
                if self.facing_x == 0: self.facing_y = random.choice([UP, DOWN])
                else: self.facing_y = random.choice([UP, 0, DOWN])
            # cannot attack for the next few frames due to the cooldown
            self.is_attacking = False
            self.on_cooldown = True
            self.change_animation(self.anim_move_left)

        # Manage attack cooldown
        if self.on_cooldown:
            self.attack_cd_frame_count += 1
            if self.attack_cd_frame_count >= ZOMBIE_MAX_CD_FRAMES:
                # Reset cooldown
                self.on_cooldown = False
                self.attack_cd_frame_count = 0

        # Change animation direction when movement direction changes
        if self.facing_x != initial_facing_x:
            if self.facing_x == RIGHT:
                self.change_animation(self.anim_move_right)
            else:
                self.change_animation(self.anim_move_left)

        # Die dramatically
        if self.image == self.anim_die.frames[1]:
            Zombies.remove(self)
            self.kill()

class Fireball(pygame.sprite.Sprite): # Projectiles
    def __init__(self, fireball_x, fireball_y, target_rect):
        super().__init__()
        self.projectile_type = "Fireball"
        # Position fireball left/right
        if target_rect.top - 20 <= fireball_x <= target_rect.bottom + 20: self.direction = [0]
        elif fireball_x < target_rect.centerx: self.direction = [RIGHT]
        elif fireball_x > target_rect.centerx: self.direction = [LEFT]
        # Position fireball top/bottom
        if target_rect.right - 20 <= fireball_y <= target_rect.left + 20:
            if self.direction[0] != 0: self.direction.append(0) # horizontal
            else: self.direction.append(random.choice([UP, DOWN]))
        elif fireball_y < target_rect.centery: self.direction.append(DOWN)
        elif fireball_y > target_rect.centery: self.direction.append(UP)
        # Get correct sprites
        if self.direction[1] == 0: # left, right
            self.anim_fireball = Animation(IMAGES_DIR / 'fireball', 'horizontal', 2, 0.3, 1.0)
        elif self.direction[0] == 0:
            self.anim_fireball = Animation(IMAGES_DIR / 'fireball', 'vertical', 2, 0.3, 1.0)
        else:
            self.anim_fireball = Animation(IMAGES_DIR / 'fireball', 'diagonal', 2, 0.3, 1.0)
        if self.direction[0] == LEFT: self.anim_fireball.flip_horizontal()
        if self.direction[1] == DOWN: self.anim_fireball.flip_vertical()
        # Animate
        self.anim_index = 0
        self.image = self.anim_fireball.frames[0]
        self.rect = self.image.get_frect(center=(fireball_x, fireball_y))
    def update(self):
        # Animate
        self.anim_index += self.anim_fireball.rate
        if self.anim_index >= len(self.anim_fireball.frames):
            self.anim_index = 0
        self.image = self.anim_fireball.frames[int(self.anim_index)]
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

class CassProjectile(pygame.sprite.Sprite): # Cass's ranged attack
   def __init__(self, projectile_x, projectile_y, direction):
       super().__init__()
       self.projectile_type = "cass"

       # Set projectile direction
       self.direction = list(direction)

       # Get correct sprites
       if self.direction[1] == 0: # left, right
           self.anim_projectile = Animation(IMAGES_DIR / 'cass_range', 'cass_horizontal', 2, 0.3, 1.0)
       elif self.direction[0] == 0: # up, down
           self.anim_projectile = Animation(IMAGES_DIR / 'cass_range', 'cass_vertical', 2, 0.3, 1.0)
       else: # diagonal
           self.anim_projectile = Animation(IMAGES_DIR / 'cass_range', 'cass_diagonal', 2, 0.3, 1.0)

       # Flip sprites depending on direction
       if self.direction[0] == LEFT:
           self.anim_projectile.flip_horizontal()
       if self.direction[1] == DOWN:
           self.anim_projectile.flip_vertical()

       # Animate
       self.anim_index = 0
       self.image = self.anim_projectile.frames[0]
       self.rect = self.image.get_frect(center=(projectile_x, projectile_y))


   def update(self):
       # Animate
       self.anim_index += self.anim_projectile.rate
       if self.anim_index >= len(self.anim_projectile.frames):
           self.anim_index = 0
       self.image = self.anim_projectile.frames[int(self.anim_index)]

       # Move in direction
       self.rect.centerx += FIREBALL_SPEED * self.direction[0] * dt
       self.rect.centery += FIREBALL_SPEED * self.direction[1] * dt

       # Remove out-of-bounds projectile
       if self.rect.centerx >= WINDOW_WIDTH or self.rect.centerx <= 0:
           self.die()
       if self.rect.centery >= WINDOW_HEIGHT or self.rect.centery <= 0:
           self.die()


   def die(self):
       Projectiles.remove(self)
       self.kill()

class PowerUp(pygame.sprite.Sprite):
    def __init__(self, powerup_type, pos):
        super().__init__()
        self.type = powerup_type

        # Load the image matching this power-up's type
        self.image = pygame.image.load(IMAGES_DIR / "powerups" / f"{powerup_type}.png").convert_alpha()
        self.image = pygame.transform.scale(self.image, (50, 50))
        self.rect = self.image.get_rect(center=pos)

        # Power-ups disappear if not collected within 4 seconds
        self.lifetime = POWERUP_DISAPPEAR_TIME

    def update(self):
        self.lifetime -= dt
        if self.lifetime <= 0:
            Powerups.remove(self)
            self.kill()

## --- OBSTACLES --- ##
class Obstacle(pygame.sprite.Sprite):
    def __init__(self, image_name, pos, scale=0.1):
        super().__init__()
        image_path = IMAGES_DIR / "obstacles" / image_name
        self.image = pygame.image.load(image_path).convert_alpha()
        #scale image
        self.image = pygame.transform.scale(
            self.image, (self.image.width * scale, self.image.height * scale)
        )
        self.rect = self.image.get_rect(topleft=pos)

# =========================================================================
# INITIALIZATION
# =========================================================================
pygame.init()

## --- DISPLAY SURFACE --- ##
window = pygame.display.set_mode((WINDOW_WIDTH, WINDOW_HEIGHT))
pygame.display.set_caption("Charm School Apocalypse")
background_image = pygame.image.load(IMAGES_DIR / "background.png").convert_alpha()

## --- FONT -- ##
font = pygame.font.SysFont("arial", 20)

## --- SPRITES --- ##
Player = Player((WINDOW_WIDTH / 2, WINDOW_HEIGHT / 2))
Zombies = pygame.sprite.Group()
Projectiles = pygame.sprite.Group()
Powerups = pygame.sprite.Group()
Obstacles = pygame.sprite.Group()

## --- CREATE OBSTACLES --- ##
Obstacles.add(Obstacle("backpack.png", (412,200)))
#Obstacles.add(Obstacle("school_bag.png", (),()))
#Obstacles.add(Obstacle("book_stack1", (),()))
#Obstacles.add(Obstacle("book_stack2", (),()))
#Obstacles.add(Obstacle("crack_right", (),()))
#Obstacles.add(Obstacle("crack_left", (),()))

## --- GAME TIMERS --- ##
clock = pygame.Clock()
invulnerable_timer = 0.0 # not instant death when touch zombie
spawn_timer = 0.0
spawn_interval = 2.0     # every 2 seconds
game_timer = GAME_DURATION

def start_game():
    global invulnerable_timer, spawn_timer, spawn_interval, game_timer, Zombies, Projectiles
    for z in Zombies:
        Zombies.remove(z)
        z.kill()
    for p in Projectiles:
        Projectiles.remove(p)
        p.kill()
    invulnerable_timer = 0.0 # not instant death when touch zombie
    spawn_timer = 0.0
    spawn_interval = 2.0     # every 2 seconds
    game_timer = GAME_DURATION
    # reset player stuff
    Player.hp = 5.0          # 5 hearts (10 hits)
    Player.dash_ready = True
    Player.melee_ready = True
    Player.block_ready = True
    Player.range_ready = True
    Player.facing_x, Player.facing_y = 0, 0
    Player.rect.center = (WINDOW_WIDTH / 2, WINDOW_HEIGHT / 2)
start_game()

Running = True

## --- ZOMBIES --- ##
def spawn_zombie():
    position = random.choice([
        (random.randint(GAME_AREA_LEFT, GAME_AREA_RIGHT), GAME_AREA_BOTTOM + 50), #bottom, random x
        (GAME_AREA_LEFT -50, random.randint(GAME_AREA_TOP, GAME_AREA_BOTTOM)), #left, random y
        (GAME_AREA_RIGHT + 50, random.randint(GAME_AREA_TOP, GAME_AREA_TOP)) #right, random y
    ]) #start from the edge and randomly appears

    #Punchy is most common (60%), Longy (25%), Dashy least common (15%)
    chance = random.randint(1, 100)
    if chance <= 60:  # 1 to 60 = 60% chance
        z_type = "punchy"
    elif chance <= 85:  # 61 to 85 = 25% chance
        z_type = "longy"
    else:  # 86 to 100 = 15% chance
        z_type = "dashy"

    Zombies.add(Zombie(z_type, position))

## --- POWERUPS --- ##
def spawn_powerup(pos):
    # 50% chance that nothing drops
    if random.randint(1, 100) <= 50:
        return
    # These percentages are conditional on a power-up dropping
    chance = random.randint(1, 100)

    if chance <= 10:
        powerup_type = "health"  # 10% of drops
    elif chance <= 40:
        powerup_type = "strength"  # 30% of drops
    elif chance <= 70:
        powerup_type = "phasing"  # 30% of drops
    else:
        powerup_type = "dash_damage"  # 30% of drops

    Powerups.add(PowerUp(powerup_type, pos))

## --- HEARTS ---- ##
heart_scale = 0.4
heart_full = pygame.image.load(IMAGES_DIR / "heart" / "full_heart.png").convert_alpha()
heart_half = pygame.image.load(IMAGES_DIR / "heart" / "half_heart.png").convert_alpha()
heart_empty = pygame.image.load(IMAGES_DIR / "heart" / "empty_heart.png").convert_alpha()

#Heart Size/Scale
heart_size = (int(heart_full.get_width() * heart_scale), int(heart_full.get_height() * heart_scale))
heart_full = pygame.transform.scale(heart_full, heart_size)
heart_half = pygame.transform.scale(heart_half, heart_size)
heart_empty = pygame.transform.scale(heart_empty, heart_size)

## --- CUTSCENES --- ##
op_0 = pygame.transform.scale(pygame.image.load(IMAGES_DIR / "opening scene" / "op_0.png").convert_alpha(),(WINDOW_WIDTH, WINDOW_HEIGHT))
op_1 = pygame.transform.scale(pygame.image.load(IMAGES_DIR / "opening scene" / "op_1.png").convert_alpha(), (WINDOW_WIDTH, WINDOW_HEIGHT))
op_2 = pygame.transform.scale(pygame.image.load(IMAGES_DIR / "opening scene" / "op_2.png").convert_alpha(), (WINDOW_WIDTH, WINDOW_HEIGHT))
op_3 = pygame.transform.scale(pygame.image.load(IMAGES_DIR / "opening scene" / "op_3.png").convert_alpha(), (WINDOW_WIDTH, WINDOW_HEIGHT))
op_4 = pygame.transform.scale(pygame.image.load(IMAGES_DIR /  "opening scene" / "op_4.png").convert_alpha(), (WINDOW_WIDTH, WINDOW_HEIGHT))
op_5 = pygame.transform.scale(pygame.image.load(IMAGES_DIR / "opening scene" / "op_5.png").convert_alpha(), (WINDOW_WIDTH, WINDOW_HEIGHT))

win_img = pygame.transform.scale(pygame.image.load(IMAGES_DIR / "closing scene" / "win.png").convert_alpha(), (WINDOW_WIDTH, WINDOW_HEIGHT))
lose_img = pygame.transform.scale(pygame.image.load(IMAGES_DIR / "closing scene" / "lose.png").convert_alpha(), (WINDOW_WIDTH, WINDOW_HEIGHT))

## --- TUTORIAL --- ##
tutor_1 = pygame.transform.scale(pygame.image.load(IMAGES_DIR / "tutorial" / "tutor_1.png").convert_alpha(), (WINDOW_WIDTH, WINDOW_HEIGHT))
tutor_2 = pygame.transform.scale(pygame.image.load(IMAGES_DIR / "tutorial" / "tutor_2.png").convert_alpha(), (WINDOW_WIDTH, WINDOW_HEIGHT))
tutor_3 = pygame.transform.scale(pygame.image.load(IMAGES_DIR / "tutorial" / "tutor_3.png").convert_alpha(), (WINDOW_WIDTH, WINDOW_HEIGHT))
tutor_4 = pygame.transform.scale(pygame.image.load(IMAGES_DIR / "tutorial" / "tutor_4.png").convert_alpha(), (WINDOW_WIDTH, WINDOW_HEIGHT))
tutor_5 = pygame.transform.scale(pygame.image.load(IMAGES_DIR / "tutorial" / "tutor_5.png").convert_alpha(), (WINDOW_WIDTH, WINDOW_HEIGHT))

game_state = "OP0"    # OP1 -> OP2 -> OP3 -> OP4 -> OP5 -> TUTORIALS -> PLAYING -> WIN/LOSE
#cutscene_timer = 3.0 # seconds per slide pls change it na lang

## --- TUTORIAL --- ##
tutor_1 = pygame.transform.scale(pygame.image.load(IMAGES_DIR / "tutorial" / "tutor_1.png").convert_alpha(), (WINDOW_WIDTH, WINDOW_HEIGHT))
tutor_2 = pygame.transform.scale(pygame.image.load(IMAGES_DIR / "tutorial" / "tutor_2.png").convert_alpha(), (WINDOW_WIDTH, WINDOW_HEIGHT))
tutor_3 = pygame.transform.scale(pygame.image.load(IMAGES_DIR / "tutorial" / "tutor_3.png").convert_alpha(), (WINDOW_WIDTH, WINDOW_HEIGHT))
tutor_4 = pygame.transform.scale(pygame.image.load(IMAGES_DIR / "tutorial" / "tutor_4.png").convert_alpha(), (WINDOW_WIDTH, WINDOW_HEIGHT))
tutor_5 = pygame.transform.scale(pygame.image.load(IMAGES_DIR / "tutorial" / "tutor_5.png").convert_alpha(), (WINDOW_WIDTH, WINDOW_HEIGHT))

game_state = "TUTORIAL1"
# =========================================================================
# GAME LOOP
# =========================================================================
while Running:
    dt = clock.tick(MAX_FPS) / 1000 # Get time between frames in ms
    for event in pygame.event.get():
        if event.type == pygame.QUIT: Running = False

    ## --- GAME LOOP --- ##
    if game_state == "PLAYING":
        # Light up leds
        if B_MELEE.read() == 0: LED_MELEE.on()
        else: LED_MELEE.off()
        if B_RANGE.read() == 0: LED_RANGE.on()
        else: LED_RANGE.off()
        if B_SHIELD.read() == 0: LED_SHIELD.on()
        else: LED_SHIELD.off()
        if B_DASH.read() == 0: LED_DASH.on()
        else: LED_DASH.off()

        # Inputs
        x_move, y_move = JOYSTICK_X.read(), JOYSTICK_Y.read()

        # Attack
        if B_MELEE.is_toggled() and not Player.is_blocking and not Player.is_dashing:
            Player.start_melee()

        # Range attack
        if B_RANGE.is_toggled() and not Player.is_blocking and not Player.is_dashing:
            Player.start_range()

        # Block
        if B_SHIELD.read() == 0: # reads 0 when pressed
            if not Player.is_dashing and not Player.is_melee_attacking:
                Player.start_block() # attempt to start block
        if B_SHIELD.read() == 1 and Player.is_blocking:
            Player.end_block()

        # Dash
        if B_DASH.is_toggled():
            if not Player.is_dashing:
                Player.start_dash() # attempts to start dash

        ## --- UPDATES --- ##
        Player.update()
        Zombies.update(Player.rect) # Zombies move
        Projectiles.update()
        Powerups.update()

        # Pick up a power-up only if no temporary power-up is active.
        # Health is permanent and does not occupy the temporary slot.
        if Player.active_powerup is None:
            for powerup in list(Powerups):
                if Player.rect.colliderect(powerup.rect):
                    Player.activate_powerup(powerup.type)
                    Powerups.remove(powerup)
                    powerup.kill()
                    break

        # Regular movement
        if not Player.is_dashing and not Player.is_blocking and not Player.is_melee_attacking:
            initial_direction = (Player.facing_x, Player.facing_y)
            # Face right/left (higher x_move = left)
            x_tilted = (x_move > LEFT_THRESHOLD or x_move < RIGHT_THRESHOLD)
            if not x_tilted:
                Player.facing_x = 0
            elif x_move > LEFT_THRESHOLD:
                Player.facing_x = LEFT
            elif x_move < RIGHT_THRESHOLD:
                Player.facing_x = RIGHT
            else:
                Player.facing_x = 0
            # Face up/down (higher y_move = up)
            y_tilted = (y_move < UP_THRESHOLD or y_move > DOWN_THRESHOLD)
            if not y_tilted:
                Player.facing_y = 0
            elif y_move < DOWN_THRESHOLD:
                Player.facing_y = DOWN
            elif y_move > UP_THRESHOLD:
                Player.facing_y = UP
            else:
                Player.facing_y = 0
            # Did direction change?
            x_direction_changed = Player.facing_x != initial_direction[0]
            y_direction_changed = Player.facing_y != initial_direction[1]
            # If direction changed, change animation
            if x_direction_changed or y_direction_changed:
                if Player.facing_x == RIGHT:
                    Player.change_animation(Player.anim_run_right)
                elif Player.facing_x == LEFT:
                    Player.change_animation(Player.anim_run_left)
                elif Player.facing_y == UP:  # facing straight up
                    Player.change_animation(Player.anim_run_right)
                elif Player.facing_y == DOWN:  # facing straight down
                    Player.change_animation(Player.anim_run_front)
                elif not x_tilted and not y_tilted:  # player straight up not moving at. all.
                    Player.change_animation(Player.anim_idle)
            # Ensures player only moves regularly if not dashing or blocking
            Player.move()

        # I don't know why I moved this here let me be
        Player.update_powerup()

        # Spawn New Zombies
        spawn_timer += dt
        if spawn_timer >= spawn_interval:
            spawn_timer = 0.0
            spawn_zombie()

        # Projectiles Do Damage
        for projectile in list(Projectiles):
            # Cass's ranged attack damages zombies
            if projectile.projectile_type == "cass":
                for zombie in list(Zombies):
                    if projectile.rect.colliderect(zombie.rect):
                        zombie.hit(projectile.rect)
                        projectile.die()
                        break
            # Longy's fireballs damage Cass
            elif projectile.projectile_type == "Fireball":
                if Player.rect.colliderect(projectile.rect):
                    if invulnerable_timer <= 0 and not Player.is_blocking and not Player.is_dashing:
                        Player.hit()
                    projectile.die()

        # Zombies Attack
        for zombie in Zombies:
            if zombie.type == "punchy":
                if Player.rect.colliderect(zombie.rect):
                    zombie.ready_attack()  # zombie attempts to attack.
            elif zombie.type == "longy":
                # Longy always tries to attack regardless of player distance
                zombie.ready_attack()
            elif zombie.type == "dashy":
                if Player.rect.colliderect(zombie.rect):
                    zombie.ready_attack()  # zombie attempts to attack.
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
    window.blit(background_image, (0, 0))

    # Draw Game
    if game_state == "PLAYING":
        Obstacles.draw(window)
        window.blit(Player.image, Player.rect)
        Zombies.draw(window)
        Projectiles.draw(window)
        Powerups.draw(window)

        # Draw Rune Timer (Top Left)
        minutes = int(game_timer // 60)
        seconds = int(game_timer % 60)
        timer_surface = font.render("Time Left: " + str(minutes) + ":" + str(seconds), True,(25,9,46),(174,163,223))
        window.blit(timer_surface, (20, 20))

        # Draw current power-up
        if Player.active_powerup is not None:
            powerup_text = font.render(
                "Power-up: " + Player.active_powerup +
                " (" + str(round(Player.powerup_timer, 1)) + "s)",
                True, (10, 52, 99)
            )
            window.blit(powerup_text, (20, 50))

        # Draw 5 Hearts
        x = 20
        y = 55
        heart_count = 1

        while heart_count <= Player.max_hp:
            if Player.hp >= heart_count:
                window.blit(heart_full, (x, y))
            elif Player.hp >= heart_count - 0.5:
                window.blit(heart_half, (x, y))
            else:
                window.blit(heart_empty, (x, y))

            x += heart_full.get_width() + 5  # Move right for the next heart
            heart_count += 1

    # Draw Win Message
    elif game_state == "WIN":
        if B_DASH.is_toggled():
            start_game()
            game_state = "PLAYING"
        else:
            win_surface = font.render("YOU WIN!", True, (34, 139, 34))
            win_rect = win_surface.get_rect(center=(WINDOW_WIDTH // 2, WINDOW_HEIGHT // 2))
            window.blit(win_surface, win_rect)
    # Draw Lose Message
    elif game_state == "LOSE":
        if B_DASH.is_toggled():
            start_game()
            game_state = "PLAYING"
        else:
            lose_surface = font.render("YOU LOSE! GAME OVER", True, (180, 30, 30))
            lose_rect = lose_surface.get_rect(center=(WINDOW_WIDTH // 2, WINDOW_HEIGHT // 2))
            window.blit(lose_surface, lose_rect)
    # Draw Cutscenes
    elif game_state == "OP0":
        window.blit(op_0, (0, 0))
        if B_DASH.is_toggled():
            game_state = "OP1"
    elif game_state == "OP1":
        window.blit(op_1, (0, 0))
        if B_DASH.is_toggled():
            game_state = "OP2"
    elif game_state == "OP2":
        window.blit(op_2, (0, 0))
        if B_DASH.is_toggled():
            game_state = "OP3"
    elif game_state == "OP3":
        window.blit(op_3, (0, 0))
        if B_DASH.is_toggled():
            game_state = "OP4"
    elif game_state == "OP4":
        window.blit(op_4, (0, 0))
        if B_DASH.is_toggled():
            game_state = "OP5"
    elif game_state == "OP5":
        window.blit(op_5, (0, 0))
        if B_DASH.is_toggled():
            # fades into the tutorial
            fadeout = pygame.Surface((WINDOW_WIDTH, WINDOW_HEIGHT))
            fadeout = fadeout.convert()
            fadeout.fill((25,9,46))
            for i in range(255):
                fadeout.set_alpha(i)
                window.blit(fadeout, (0, 0))
                pygame.display.update()
            game_state = "TUTORIAL1"
    elif game_state == "TUTORIAL1":
        window.blit(tutor_1, (0, 0))
        if B_DASH.is_toggled():
            game_state = "TUTORIAL2"
    elif game_state == "TUTORIAL2":
        window.blit(tutor_2, (0, 0))
        if B_DASH.is_toggled():
            game_state = "TUTORIAL3"
    elif game_state == "TUTORIAL3":
        window.blit(tutor_3, (0, 0))
        if B_DASH.is_toggled():
            game_state = "TUTORIAL4"
    elif game_state == "TUTORIAL4":
        window.blit(tutor_4, (0, 0))
        if B_DASH.is_toggled():
            game_state = "TUTORIAL5"
    elif game_state == "TUTORIAL5":
        window.blit(tutor_5, (0, 0))
        if B_DASH.is_toggled():
            game_state = "PLAYING"
    pygame.display.update()

# =========================================================================
# CLEANUP
# =========================================================================
pygame.quit() # closes the window
exit()