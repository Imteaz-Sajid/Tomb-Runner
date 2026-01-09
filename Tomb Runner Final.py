from OpenGL.GL import *
from OpenGL.GLUT import *
from OpenGL.GLU import *
import math
import random
from dataclasses import dataclass
from math import sin, cos
from math import atan2, degrees

#  GAME CONFIGURATION
WINDOW_WIDTH = 1000
WINDOW_HEIGHT = 800
GRID_LENGTH = 600
fovY = 120
DRAW_SCALE = 60.0
final_transition = 0
# Final arena gorilla speeds (tweak these to tune final fight pacing)
GORILLA_WALK_SPEED = 1.2
GORILLA_CHARGE_SPEED = 2.5
# 3D vector helper
@dataclass
class Vector3:
    x: float
    y: float
    z: float
    def __add__(self, other):
        return Vector3(self.x + other.x, self.y + other.y, self.z + other.z)
    def __sub__(self, other):
        return Vector3(self.x - other.x, self.y - other.y, self.z - other.z)
    def __mul__(self, scalar):
        return Vector3(self.x * scalar, self.y * scalar, self.z * scalar)
    def normalize(self):
        length = math.sqrt(self.x**2 + self.y**2 + self.z**2)
        if length > 0:
            return Vector3(self.x / length, self.y / length, self.z / length)
        return Vector3(0, 0, 0)
# Game States
GAME_PLAYING = 0
GAME_OVER = 1
LEVEL_COMPLETE = 2
GAME_WON = 3
MONKEYS_CHASING = 4
SHOOTING_GALLERY = 5
FINAL_FIGHT = 6


@dataclass
class Bullet:
    pos: 'Vector3'
    dir: 'Vector3'
    speed: float = 15.0
    active: bool = True


@dataclass
class Projectile:
    pos: 'Vector3'
    dir: 'Vector3'
    speed: float = 3.0
    active: bool = True


class SmallMonster:
    def __init__(self, lane):
        self.lane = lane
        self.pos = Vector3(lane * 60, 350, 30)
        self.is_alive = True
        self.throw_timer = random.uniform(1.5, 3.5)
        self.anim_time = random.random() * 6.28  # Random start for variety
        # Movement pattern
        self.move_direction = random.choice([-1, 1])
        self.move_speed = random.uniform(0.3, 0.8)
        self.jump_timer = random.uniform(2, 5)
        self.is_jumping = False
        self.jump_height = 0
        self.jump_velocity = 0

    def update(self, dt):
        self.anim_time += dt * 3
        self.throw_timer -= dt
        
        # Move side to side randomly
        self.pos.x += self.move_direction * self.move_speed
        if abs(self.pos.x) > 80:
            self.move_direction *= -1
        
        # Random jumping
        self.jump_timer -= dt
        if self.jump_timer <= 0 and not self.is_jumping:
            self.is_jumping = True
            self.jump_velocity = random.uniform(3, 6)
            self.jump_timer = random.uniform(3, 7)
        
        if self.is_jumping:
            self.jump_height += self.jump_velocity
            self.jump_velocity -= 15 * dt
            if self.jump_height <= 0:
                self.jump_height = 0
                self.is_jumping = False
        
        self.pos.z = 30 + self.jump_height
        
        if self.throw_timer <= 0 and self.is_alive:
            # Use game-level multiplier to slow down throwing in shooting gallery when desired
            try:
                mult = getattr(game, 'shooting_throw_multiplier', 1.0)
            except Exception:
                mult = 1.0
            self.throw_timer = random.uniform(1.5, 3.5) * mult
            return True  # Time to throw
        return False


class BossEnemy:
    """Big gorilla boss that chases player after shooting gallery"""
    def __init__(self):
        self.pos = Vector3(0, -300, 0)  # Start far behind
        self.base_speed = 2.0  # Slower base speed - gives player time to react
        self.size = 25  # Bigger than regular enemies
        self.active = False
        self.attacking = False
        self.health = 5
        self.anim_time = 0
        self.roar_timer = 0
        # Aggressive movement
        self.charge_timer = 0
        self.is_charging = False
    
    # Method to decrease health (attacked by the player)
    def take_damage(self, damage=1):
        self.health -= damage
        if self.health <= 0:
            self.health = 0
            # Trigger game won state when boss health reaches 0
            game.state = GAME_WON


    def throw_object(self, target_pos):
        """The boss throws a cube-shaped object towards the player."""
        # This is where the logic to throw an object goes.
        # The object will be represented as a projectile.
        direction = (target_pos - self.pos).normalize()
        projectile = Projectile(pos=self.pos, dir=direction, speed=5.0)
        game.projectiles.append(projectile)


    def activate(self):
        """Activate boss to start chasing"""
        self.active = True
        self.pos.y = -100  # Start visible behind camera so player can see gorilla appear
        self.attacking = True
        self.roar_timer = 3.0  # Roar for 3 seconds
    
    def update(self, world_speed, player_speed):
        if not self.active:
            return
        
        self.anim_time += 0.25
        self.roar_timer = max(0, self.roar_timer - 1/60)
        
        # Boss moves faster than world, catching up to player
        # Speed increases gradually as it gets closer
        distance_to_player = self.pos.y - game.player.pos.y
        if distance_to_player < -50:
            # Close to player, charge but not too fast
            self.is_charging = True
            self.base_speed = GORILLA_CHARGE_SPEED + player_speed * 0.3
        else:
            self.is_charging = False
            self.base_speed = GORILLA_WALK_SPEED + player_speed * 0.2
        
        # Move toward player (slower catch-up)
        self.pos.y += (self.base_speed - world_speed) * 0.7
        
        # Follow player's lane with more lag (harder to catch)
        target_x = game.player.pos.x
        if abs(self.pos.x - target_x) > 5:
            self.pos.x += (target_x - self.pos.x) * 0.01


class Particle:
    def __init__(self, pos, color, lifetime=1.0):
        self.pos = Vector3(pos.x, pos.y, pos.z)
        self.velocity = Vector3(
            random.uniform(-2, 2),
            random.uniform(-2, 2),
            random.uniform(2, 8)
        )
        self.color = color
        self.lifetime = lifetime
        self.age = 0
        self.size = random.uniform(2, 5)
    
    def update(self, dt):
        self.age += dt
        self.pos = self.pos + self.velocity * dt
        self.velocity.z -= 15 * dt  # Gravity
        return self.age < self.lifetime


class Player:
    def __init__(self):

        self.pos = Vector3(0, 0, 0)  # x: left/right, y: fixed at 0, z: up/down
        self.lives = 3
        self.coins = 0
        self.distance = 0  # How far the world has scrolled
        self.speed = 1.8 #1.8
        self.world_speed = self.speed  
        self.lane = 0  # -1: left, 0: center, 1: right
        self.is_jumping = False
        self.jump_velocity = 0
        self.jump_height = 0
        self.size = 10
        self.anim_time = 0  # Animation timer for running
        self.health = 5
    
    def move_left(self):
        if self.lane > -1:
            self.lane -= 1
    
    def move_right(self):
        if self.lane < 1:
            self.lane += 1
    def jump(self):
        if not self.is_jumping:
            self.is_jumping = True
            self.jump_velocity = 3.2  # slightly higher jump


    # Method to decrease health (attacked by the boss)
    def take_damage(self, damage=1):
        self.health -= damage
        if self.health <= 0:
            self.health = 0  # Prevent going below zero health
            # Trigger game over state when health reaches 0
            game.state = GAME_OVER


    def update(self, dt=0.016):

        self.distance += self.world_speed * dt
        
        # Update running animation timer (slower)
        self.anim_time += 0.15

        # Handle jumping
        if self.is_jumping:
            self.jump_height += self.jump_velocity
            self.jump_velocity -= 0.10  
            if self.jump_height <= 0:
                self.jump_height = 0
                self.is_jumping = False
                self.jump_velocity = 0
        
        # Update position based on lane (X changes, Y stays 0)
        self.pos.x = self.lane * 40
        self.pos.y = 0  # Player stays at Y=0
        self.pos.z = self.jump_height

def trigger():
    global camera_pos, fovY, GRID_LENGTH, p_life, gorilla_health, game_over, fp_fixed_angle, nearest_box, player_x, player_y, gun_angle, gorilla_x, gorilla_y, bullets, boxes_thrown, camera_angle, camera_radius, first_person, no_box, gorilla, total_box, box_count, box_position, throw_box
    camera_pos = (0,500,500)
    fovY = 120  # Field of view
    GRID_LENGTH = 600  # Length of grid lines
    p_life=10
    gorilla_health=5
    game_over = False
    fp_fixed_angle = 0
    nearest_box= []
    player_x = 0
    player_y = 0
    gun_angle = 0
    gorilla_x= 0
    gorilla_y =500
    bullets = []   
    boxes_thrown=[]
    camera_angle = 0
    camera_radius = 700
    first_person = False
    no_box= False
    gorilla=True
    gorilla_health=5
    total_box=5
    box_count=0
    box_position=[]
    throw_box=True
    # Final-fight tracking
    global final_fight_active, final_result
    final_fight_active = False
    final_result = None


class Enemy:
    def __init__(self, index, start_behind):
        self.index = index  # 0, 1, 2
        # Start behind the player (negative Y), chase toward camera
        self.pos = Vector3((index - 1) * 30, start_behind - index * 40, 0)
        self.base_speed = 2.8 + index * 0.15  # Speed - slightly faster than world
        self.size = 15
        self.lane = index - 1  # Each monkey in different lane
        # Always active so the three monkeys are visible from the start
        self.active = True
        self.attacking = False
        self.anim_time = 0
        # Jumping state for death animation (randomized order)
        self.jumping = False
        self.jump_timer = 0
        self.jump_duration = random.randint(18, 36)
        self.jump_amplitude = random.uniform(12.0, 35.0)
        self.jump_height = 0.0
        # schedule next jump (in frames relative to death timer)
        self.next_jump_time = random.randint(10, 80)

        self.visible_timer = 900
    
    def update(self, world_speed):

        try:
            if game.state != MONKEYS_CHASING and getattr(game, 'player', None) is not None:
                # If still within visible timer, remain at fixed offsets
                if self.visible_timer > 0:
                    self.visible_timer -= 1
                    fixed_x = [-40, 0, 40]
                    base_behind = 40
                    gap = 0
                    self.pos.x = game.player.pos.x + fixed_x[self.index]
                    self.pos.y = game.player.pos.y - (base_behind + self.index * gap)
                    self.pos.z = 0
                    # keep a gentle anim timer so limbs still move
                    self.anim_time += 0.15
                    return
                else:
                    # Begin slow retreat backwards (more negative Y)
                    retreat_speed = 1.8 + self.index * 0.2
                    self.pos.y -= retreat_speed
                    self.anim_time += 0.1
                    # When far enough behind, hide the enemy
                    if self.pos.y < -500:
                        self.active = False
                    return
        except Exception:
            pass


        self.pos.y += (self.base_speed - world_speed)
        self.anim_time += 0.2
        self.pos.x = self.lane * 40
    
    def activate(self):
        """Activate monkey enemy after player loses all lives"""
        self.active = True
        self.pos.y = -80 - self.index * 20  # Start behind but visible (camera is at y=-120)
        self.attacking = False
        # reset jumping state when activated
        self.jumping = False
        self.jump_timer = 0
        self.jump_height = 0.0
    
    def increase_speed(self):
        self.base_speed += 0.3  # Get faster, catching up to player

    def start_jump(self, current_time):
        """Begin a jump sequence and schedule next jump time."""
        if not self.jumping:
            self.jumping = True
            self.jump_timer = 0
            self.jump_duration = random.randint(18, 36)
            self.jump_amplitude = random.uniform(12.0, 35.0)
            # schedule next one after this finishes
            self.next_jump_time = current_time + random.randint(40, 120)

    def update_jump(self):
        """Update jump position (called every frame during MONKEYS_CHASING)."""
        if not self.jumping:
            self.jump_height = 0.0
            self.pos.z = 0.0
            return
        self.jump_timer += 1
        d = max(1, self.jump_duration)
        # smooth sine-shaped jump
        self.jump_height = math.sin(math.pi * self.jump_timer / d) * self.jump_amplitude
        if self.jump_timer >= d:
            self.jumping = False
            self.jump_timer = 0
            self.jump_height = 0.0
        self.pos.z = self.jump_height


class Obstacle:
    def __init__(self, pos_y, lane, obstacle_type=None, init_z=0):
        self.pos = Vector3(lane * 40, pos_y, init_z)
        self.lane = lane
        self.size = 12
        self.active = True
        # Allow explicit obstacle_type (e.g., 'branch') or pick random
        if obstacle_type is None:
            self.obstacle_type = random.choice(['log', 'rock'])
        else:
            self.obstacle_type = obstacle_type
        # Adjust properties for special obstacle types
        if self.obstacle_type == 'branch':
            self.size = 14
        # (boulder type removed - treat as regular rock)
    
    def update(self, world_speed):
        # If this obstacle was spawned in the air (init_z > 0) handle vertical fall first
        if self.pos.z > 0:
            # Fall speed in world units per frame
            fall_speed = 8.0
            self.pos.z -= fall_speed
            if self.pos.z <= 0:
                self.pos.z = 0
            return
        # Move obstacle toward player (scrolling backward)
        self.pos.y -= world_speed


class Coin:
    def __init__(self, pos_y):
        self.pos = Vector3(random.randint(-1, 1) * 40, pos_y, 20)
        self.size = 6
        self.active = True
        self.rotation = 0
    
    def update(self, world_speed):
        # Scroll coin toward player
        self.pos.y -= world_speed
        self.rotation += 5


class CollectibleItem:
    def __init__(self, item_type, pos_y):
        self.type = item_type  # 'key', 'box', 'gun'
        self.pos = Vector3(random.randint(-1, 1) * 40, pos_y, 25)
        self.size = 12
        self.active = True
        self.rotation = 0
    
    def update(self, world_speed):
        # Scroll collectible toward player
        self.pos.y -= world_speed
        self.rotation += 3


class RoadGap:
    """Broken road section - player must jump over"""
    def __init__(self, pos_y):
        self.pos = Vector3(0, pos_y, 0)
        self.length = 60  # Gap length
        self.active = True
    
    def update(self, world_speed):
        self.pos.y -= world_speed


class Cloud:
    """Moving cloud in the sky"""
    def __init__(self, x, y, z, size):
        self.pos = Vector3(x, y, z)
        self.size = size
        self.speed = random.uniform(0.3, 0.8)
    
    def update(self):
        # Clouds drift slowly
        self.pos.x -= self.speed
        if self.pos.x < -400:
            self.pos.x = 400
            self.pos.y = random.uniform(-100, 600)


class GameState:
    def __init__(self):
        self.player = Player()
        trigger()
        # Enemies start behind player (negative Y)
        self.enemies = [Enemy(i, -150) for i in range(3)]

        for enemy in self.enemies:
            enemy.active = True
            enemy.attacking = False

            enemy.pos.y = -40 - enemy.index * 30

            enemy.base_speed = self.player.world_speed + 0.25
        
        # Boss gorilla (activated after shooting gallery)
        self.boss = BossEnemy()
        self.boss_spawn_distance = -1  # Distance at which boss will spawn (-1 means not set)
        self.obstacles = []
        self.coins = []
        self.collectibles = []
        self.road_gaps = []  # Broken road sections
        
        # Create clouds in the sky
        self.clouds = []
        for i in range(8):
            x = random.uniform(-350, 350)
            y = random.uniform(-100, 600)
            z = random.uniform(150, 250)
            size = random.uniform(20, 40)
            self.clouds.append(Cloud(x, y, z, size))
        
        self.level = 1
        self.state = GAME_PLAYING
        self.game_time = 0
        self.spawn_counter = 0
        # Count how many times player has hit obstacles
        self.obstacle_hits = 0
        # Timer for monkey chase/death animation
        self.death_timer = 0
        # Day/night mode toggle
        self.night_mode = False
        # Whether monkeys have reached player and the final lay-down should start
        self.monkeys_arrived = False
        
        # Level tracking
        self.level_1_keys_collected = 0
        self.level_2_boxes_collected = 0
        self.level_3_guns_collected = 0
        
        # Shooting gallery state
        self.next_gate_distance = 100 + random.randint(10, 100)
        self.in_shooting_gallery = False
        self.gallery_start_distance = 0
        self.gallery_progress = 0
        self.small_monsters = []
        self.projectiles = []
        self.player_bullets = []
        # Multiplier to slow down small monster throw rate in shooting gallery (1.0 = normal)
        self.shooting_throw_multiplier = 1.0
        self.camera_yaw = 0.0  # Camera horizontal rotation
        self.camera_pitch = 0.0  # Camera vertical rotation
        self.combo_count = 0
        self.combo_timer = 0
        self.muzzle_flash = 0
        self.hit_markers = []  # Store hit marker positions
        
        # Visual effects
        self.particles = []
        self.screen_shake = 0
        self.damage_flash = 0
        
        self.spawn_next_obstacle()
        self.spawn_next_collectible()
    
    def spawn_next_obstacle(self):
        lane = random.randint(-1, 1)
        # Spawn far ahead (positive Y)
        self.obstacles.append(Obstacle(450, lane))

    
    def spawn_falling_log(self):
        """Spawn a wooden log falling from the sky for level 3."""
        lane = random.randint(-1, 1)
        pos_y = random.uniform(420, 700)
        init_z = random.uniform(180, 320)
        self.obstacles.append(Obstacle(pos_y, lane, obstacle_type='log', init_z=init_z))
    
    
    def spawn_next_collectible(self):
        if self.level == 1:
            item_type = 'key'
        elif self.level == 2:
            item_type = 'box'
        else:
            item_type = 'gun'
        # Spawn far ahead
        self.collectibles.append(CollectibleItem(item_type, 550))
    
    def spawn_next_coin(self):
        # Spawn coin ahead
        self.coins.append(Coin(400))
    
    def spawn_road_gap(self):
        # Spawn a gap in the road ahead
        gap = RoadGap(500)
        gap.length = random.uniform(70, 120)  # Larger gap sizes
        self.road_gaps.append(gap)
    
    def update(self):

        self.game_time += 1
        dt = 1.0 / 60.0  # Fixed timestep
        
        # Update visual effects
        self.particles = [p for p in self.particles if p.update(dt)]
        self.screen_shake = max(0, self.screen_shake - dt * 2)
        self.damage_flash = max(0, self.damage_flash - dt * 3)
        
        # keep clouds moving even during death/transition states
        for cloud in self.clouds:
            cloud.update()

        # Handle shooting gallery state
        # Ensure boss/gorilla systems are disabled during level 3 gameplay
        # but do not disable them if we are already in the FINAL_FIGHT state
        if self.level == 3 and self.state != FINAL_FIGHT:
            try:
                self.boss.active = False
            except Exception:
                pass
            self.boss_spawn_distance = -1
            try:
                # disable legacy global gorilla logic if present
                global gorilla, boxes_thrown, bullets, box_position, nearest_box
                gorilla = False
                boxes_thrown.clear()
                bullets.clear()
                box_position.clear()
                nearest_box = []
            except Exception:
                pass

        if self.state == SHOOTING_GALLERY:
            self.gallery_progress += self.player.world_speed * dt
            # Distance does NOT increase in shooting gallery
            
            # Update combo timer
            self.combo_timer -= dt
            if self.combo_timer <= 0:
                self.combo_count = 0
            
            # Update muzzle flash
            self.muzzle_flash = max(0, self.muzzle_flash - dt * 10)
            
            # Update hit markers
            self.hit_markers = [(x, y, z, t - dt) for x, y, z, t in self.hit_markers if t > dt]
            
            # Update small monsters
            for monster in self.small_monsters:
                if monster.update(dt):
                    # Monster throws a projectile toward player with some randomness
                    target_x = random.uniform(-20, 20)
                    target_z = random.uniform(30, 50)
                    direction = (Vector3(target_x, 0, target_z) - monster.pos).normalize()
                    proj = Projectile(
                        pos=Vector3(monster.pos.x, monster.pos.y, monster.pos.z),
                        dir=direction,
                        speed=random.uniform(2.5, 4.0)
                    )
                    self.projectiles.append(proj)
            
            # Update projectiles
            for proj in self.projectiles[:]:
                if proj.active:
                    proj.pos = proj.pos + proj.dir * proj.speed
                    # Check if projectile hit player
                    dist = math.sqrt(
                        (proj.pos.x - 0)**2 + 
                        (proj.pos.y - 0)**2 + 
                        (proj.pos.z - 40)**2
                    )
                    if dist < 25:
                        self.player.lives -= 1
                        proj.active = False
                        self.combo_count = 0  # Reset combo on hit
                        self.screen_shake = 0.8
                        self.damage_flash = 0.5
                        for _ in range(15):
                            self.particles.append(Particle(Vector3(0, 0, 40), (1, 0, 0), 0.8))
                        # Reset speed and make monkeys visible
                        self.player.world_speed = 1.5
                        for enemy in self.enemies:
                            enemy.visible_timer = 900
                            enemy.active = True
                            enemy.pos.y = 20 + enemy.index * 5  # Position monkeys closer (visible)
                        if self.player.lives <= 0:
                            self.state = MONKEYS_CHASING
                            for enemy in self.enemies:
                                enemy.activate()
                    # Remove projectiles that are too far
                    if proj.pos.y < -50 or abs(proj.pos.x) > 200 or proj.pos.z < 0:
                        proj.active = False
            
            # Remove inactive projectiles
            self.projectiles = [p for p in self.projectiles if p.active]
            
            # Update player bullets
            for bullet in self.player_bullets[:]:
                if bullet.active:
                    bullet.pos = bullet.pos + bullet.dir * bullet.speed
                    # Check collision with monsters
                    for monster in self.small_monsters:
                        if monster.is_alive:
                            dist = math.sqrt(
                                (bullet.pos.x - monster.pos.x)**2 + 
                                (bullet.pos.y - monster.pos.y)**2 + 
                                (bullet.pos.z - monster.pos.z)**2
                            )
                            if dist < 20:
                                monster.is_alive = False
                                bullet.active = False
                                
                                # Combo system
                                self.combo_count += 1
                                self.combo_timer = 3.0  # 3 seconds to keep combo
                                
                                # Hit marker
                                self.hit_markers.append((monster.pos.x, monster.pos.y, monster.pos.z, 0.5))
                                
                                # Reward with combo multiplier
                                base_reward = 5
                                combo_bonus = self.combo_count * 2
                                if random.random() < 0.5:
                                    self.player.coins += base_reward + combo_bonus
                                else:
                                    self.player.coins += (base_reward + combo_bonus) * 2  # Fragment worth more
                                
                                # Spawn particles
                                for _ in range(20):
                                    self.particles.append(Particle(monster.pos, (1, 0.5, 0), 1.0))
                                break
                    # Check collision with projectiles
                    for proj in self.projectiles:
                        if proj.active:
                            dist = math.sqrt(
                                (bullet.pos.x - proj.pos.x)**2 + 
                                (bullet.pos.y - proj.pos.y)**2 + 
                                (bullet.pos.z - proj.pos.z)**2
                            )
                            if dist < 15:
                                proj.active = False
                                bullet.active = False
                                self.player.coins += 2  # Small reward for defense
                                # Spawn small particle effect
                                for _ in range(8):
                                    self.particles.append(Particle(proj.pos, (1, 0.7, 0), 0.5))
                                break
                    # Remove bullets that are too far
                    if bullet.pos.y > 500 or abs(bullet.pos.x) > 200:
                        bullet.active = False
            
            # Remove inactive bullets
            self.player_bullets = [b for b in self.player_bullets if b.active]
            
            # Check if all monsters are dead - auto exit when cleared
            all_monsters_dead = all(not monster.is_alive for monster in self.small_monsters)
            if all_monsters_dead and len(self.small_monsters) > 0:
                self.state = GAME_PLAYING
                self.in_shooting_gallery = False
                # Next shooting gallery after 200 meters
                self.next_gate_distance = self.player.distance + 200
                self.small_monsters.clear()
                self.projectiles.clear()
                self.player_bullets.clear()
                self.camera_yaw = 0.0
                self.camera_pitch = 0.0
                self.combo_count = 0
                self.combo_timer = 0
                self.muzzle_flash = 0
                
                # Schedule BOSS GORILLA to spawn 50m after first shooting gallery!
                # Do NOT schedule or activate the boss during level 3 (we disable gorilla on level 3)
                if self.level < 3 and not self.boss.active and self.boss_spawn_distance < 0:
                    self.boss_spawn_distance = self.player.distance + 50
                    # Deactivate the 3 regular monkeys - only boss chases later
                    for enemy in self.enemies:
                        enemy.active = False
                # Boss stays active for subsequent shooting galleries
            
            return

        if self.state == MONKEYS_CHASING:
            self.death_timer += 1
            # fixed offsets for three monkeys (left, center, right)
            offsets = [(-50, 20), (0, 30), (50, 20)]
            arrived_all = True
            for enemy in self.enemies:
                if not enemy.active:
                    enemy.activate()
                idx = enemy.index
                tx = self.player.pos.x + offsets[idx][0]
                ty = self.player.pos.y + offsets[idx][1]
                dx = tx - enemy.pos.x
                dy = ty - enemy.pos.y
                dist = math.hypot(dx, dy)
                if dist > 1.5:
                    # move into position smoothly
                    step = min(6.0, dist)
                    enemy.pos.x += (dx / dist) * step
                    enemy.pos.y += (dy / dist) * step
                    enemy.attacking = False
                    enemy.anim_time += 0.2
                    arrived_all = False
                else:
                    # arrived at position - do not set attacking; prepare jumping
                    enemy.pos.x = tx
                    enemy.pos.y = ty
                    enemy.attacking = False
                    enemy.anim_time += 0.1
                    # start jump when scheduled (random order)
                    if not getattr(enemy, 'jumping', False) and self.death_timer >= getattr(enemy, 'next_jump_time', 9999):
                        enemy.start_jump(self.death_timer)
                # update any jump animation (will set enemy.pos.z)
                if hasattr(enemy, 'update_jump'):
                    enemy.update_jump()
            # If all monkeys have arrived at their surround positions, mark arrival
            if arrived_all and not self.monkeys_arrived:
                self.monkeys_arrived = True
                # lock enemies into attacking pose
                for enemy in self.enemies:
                    enemy.attacking = True
            # Once monkeys have arrived, make player lay down (final state)
            if self.monkeys_arrived:
                self.player.is_jumping = False
                self.player.jump_height = 0
                self.player.pos.z = 0
                # After a short delay, show game over
                if self.death_timer > 120:  # 2 seconds after arrival
                    self.state = GAME_OVER
            return
        
        if self.state != GAME_PLAYING:
            return
        
        # Check if boss should spawn
        if self.boss_spawn_distance > 0 and self.player.distance >= self.boss_spawn_distance and not self.boss.active and self.level < 3:
            self.boss.activate()
            self.screen_shake = 1.5
            self.boss_spawn_distance = -1  # Reset
        
        # Check for entering shooting gallery
        if self.player.distance >= self.next_gate_distance:
            self.state = SHOOTING_GALLERY
            self.in_shooting_gallery = True
            self.gallery_start_distance = self.player.distance
            self.gallery_progress = 0
            # Spawn 5 small monkeys in different positions
            self.small_monsters = [
                SmallMonster(-1),
                SmallMonster(-0.5),
                SmallMonster(0),
                SmallMonster(0.5),
                SmallMonster(1)
            ]
            # Slow down throwing in the shooting gallery so balls are easier to dodge
            # Adjust this multiplier to tune difficulty (e.g., 1.5-2.0 slows throws)
            self.shooting_throw_multiplier = 1.8
            for m in self.small_monsters:
                try:
                    m.throw_timer *= self.shooting_throw_multiplier
                except Exception:
                    pass
            self.combo_count = 0
            self.combo_timer = 0
            return
        
        self.game_time += 1
        self.spawn_counter += 1
        world_speed = self.player.world_speed
        
        # Spawn obstacles every 150 frames (longer intervals for extended gameplay)
        if self.spawn_counter % 150 == 0:
            self.spawn_next_obstacle()
        # In level 2 occasionally spawn a falling log from the sky (use same function as level 3)
        if self.level == 2 and self.spawn_counter % 300 == 0:
            self.spawn_falling_log()

        if self.level == 3 and self.spawn_counter % 400 == 0:
            self.spawn_falling_log()
        
        # Spawn coins every 120 frames
        if self.spawn_counter % 120 == 0:
            self.spawn_next_coin()
        
        # Spawn collectibles very rarely (keys, boxes, guns appear much later)
        if self.spawn_counter % 2000 == 0:
            self.spawn_next_collectible()
        
        
        
        # Update player (use fixed dt seconds per tick for realistic meters)
        dt = 1.0 / 60.0
        self.player.update(dt=dt)
        
        # Update enemies (they chase from behind) - only if active
        for enemy in self.enemies:
            if enemy.active:
                enemy.update(world_speed)
        
        # Update boss gorilla if active
        if self.boss.active:
            self.boss.update(world_speed, self.player.world_speed)
            # Check if boss caught player - need to be very close
            dx = abs(self.player.pos.x - self.boss.pos.x)
            dy = self.boss.pos.y - self.player.pos.y
            if dx < 25 and dy > -15:  # Tighter catch radius - player can dodge
                # Boss caught player!
                self.player.lives = 0
                self.state = MONKEYS_CHASING
                for enemy in self.enemies:
                    enemy.activate()

        
        # Update and remove obstacles that passed behind camera
        for obstacle in self.obstacles[:]:
            obstacle.update(world_speed)
            if obstacle.pos.y < -100:
                self.obstacles.remove(obstacle)
        
        # Update and remove coins
        for coin in self.coins[:]:
            coin.update(world_speed)
            if coin.pos.y < -100:
                self.coins.remove(coin)
        
        # Update and remove collectibles
        for collectible in self.collectibles[:]:
            collectible.update(world_speed)
            if collectible.pos.y < -100:
                self.collectibles.remove(collectible)
        
        # Check collisions with obstacles
        self.check_obstacle_collisions()
        
        # Check for falling into road gaps
        self.check_gap_collisions()
        
        # Check collisions with coins
        self.check_coin_collisions()
        
        # Check collisions with collectibles
        self.check_collectible_collisions()
        
        # Check if enemies caught player
        self.check_enemy_collision()
        
        # Check level completion
        self.check_level_completion()
        
        # If player loses all lives, start monkey chase animation
        if self.player.lives <= 0 and self.state == GAME_PLAYING:
            self.state = MONKEYS_CHASING
            # Activate all monkeys to rush forward
            for enemy in self.enemies:
                enemy.activate()
                enemy.base_speed = 4.0  # faster when approaching
                enemy.attacking = False
            # Make sure player immediately lies down
            self.player.is_jumping = False
            self.player.jump_height = 0
            self.player.pos.z = 0
    
    def check_obstacle_collisions(self):
        for obstacle in self.obstacles:
            if not obstacle.active:
                continue

            # If obstacle is still in the air (pos.z > 0) it should not collide yet
            if obstacle.pos.z > 0:
                continue

            if self.player.pos.z < 15:  #
                # Check horizontal and forward distance
                dx = abs(self.player.pos.x - obstacle.pos.x)
                dy = abs(self.player.pos.y - obstacle.pos.y)
                if dx < 25 and dy < 20:
                    # Player hit the obstacle!
                    self.player.lives -= 1
                    self.obstacle_hits += 1
                    obstacle.active = False
                    
                    # Reset to default speed and make monkeys visible again
                    self.player.world_speed = 1.5  # Reset to default speed
                    for enemy in self.enemies:
                        enemy.visible_timer = 900  # Make monkeys visible again
                        enemy.active = True
                        enemy.pos.y = 20 + enemy.index * 5  # Position monkeys closer behind player (visible)
                    
                    # Visual effects
                    self.screen_shake = 0.5
                    self.damage_flash = 0.3
                    for _ in range(20):
                        self.particles.append(Particle(self.player.pos, (0.8, 0.3, 0.1), 1.0))

    
    def check_gap_collisions(self):
        """Check if player falls into a road gap"""
        for gap in self.road_gaps:
            if not gap.active:
                continue
            # Check if player is over the gap
            dy = abs(self.player.pos.y - gap.pos.y)
            if dy < gap.length / 2:
                # Player is over the gap - must be jumping!
                if self.player.pos.z < 15:  # Must jump higher for larger gaps
                    self.player.lives -= 1
                    self.obstacle_hits += 1
                    gap.active = False
                    
                    # Reset to default speed and make monkeys visible again
                    self.player.world_speed = 1.5  # Reset to default speed
                    for enemy in self.enemies:
                        enemy.visible_timer = 900  # Make monkeys visible again
                        enemy.active = True
                        enemy.pos.y = 20 + enemy.index * 5  # Position monkeys closer behind player (visible)
    
    def check_coin_collisions(self):
        for coin in self.coins:
            if coin.active and self.distance_between(self.player, coin) < (self.player.size + coin.size) * 1.5:
                self.player.coins += 1
                coin.active = False
                # Speed up player slightly with each coin
                self.player.world_speed += 0.05
                # Push enemies further behind when player speeds up
                for enemy in self.enemies:
                    enemy.pos.y -= 15  # Push them back
                # Spawn golden particles
                for _ in range(15):
                    self.particles.append(Particle(coin.pos, (1, 1, 0), 0.8))
    
    def check_collectible_collisions(self):
        for collectible in self.collectibles:
            if collectible.active and self.distance_between(self.player, collectible) < (self.player.size + collectible.size) * 1.5:
                if self.level == 1 and collectible.type == 'key':
                    self.level_1_keys_collected += 1
                    collectible.active = False
                elif self.level == 2 and collectible.type == 'box':
                    self.level_2_boxes_collected += 1
                    collectible.active = False
                elif self.level == 3 and collectible.type == 'gun':
                    self.level_3_guns_collected += 1
                    collectible.active = False
    
    def check_enemy_collision(self):
        """Monkeys kill the player when they catch up (after 3 obstacle hits)"""
        for enemy in self.enemies:
            # Check if monkey caught up to player
            dx = abs(self.player.pos.x - enemy.pos.x)
            dy = enemy.pos.y - self.player.pos.y  # Monkey approaches from behind
            # Only lethal during the chase phase. Before that the monkeys
            # follow behind but do not kill the player.
            if (dx < 30 and dy > -20) and self.state == MONKEYS_CHASING:
                self.state = GAME_OVER
    
    def check_level_completion(self):
        if self.level == 1 and self.level_1_keys_collected >= 1:
            self.state = LEVEL_COMPLETE
        elif self.level == 2 and self.level_2_boxes_collected >= 2:
            self.state = LEVEL_COMPLETE
        elif self.level == 3 and self.level_3_guns_collected >= 3:
            self.state = FINAL_FIGHT
            # Enable legacy gorilla for the final arena (use draw_gorilla / update_gorilla_attack)
            try:
                global gorilla
                gorilla = True
            except Exception:
                pass
            # Ensure BossEnemy entity does not interfere with legacy gorilla
            if hasattr(self, 'boss'):
                self.boss.active = False
            # Mark that final fight is now active
            try:
                global final_fight_active
                final_fight_active = True
            except Exception:
                pass
        if game_over==True:
            self.state = GAME_OVER    
    
    @staticmethod
    def distance_between(obj1, obj2):
        dx = obj1.pos.x - obj2.pos.x
        dy = obj1.pos.y - obj2.pos.y
        dz = obj1.pos.z - obj2.pos.z
        return math.sqrt(dx*dx + dy*dy + dz*dz)
    
    def next_level(self):
        self.level += 1
        # Don't reset collectibles - keep track of all items collected across levels
        self.state = GAME_PLAYING

        speed_increment = 0.8 + 0.4 * (self.level - 1)
        self.player.speed += speed_increment
        self.player.world_speed = self.player.speed
        # Also increase enemies' base speed proportionally so difficulty scales
        enemy_increment = 0.6 + 0.3 * (self.level - 1)
        for enemy in self.enemies:
            enemy.base_speed += enemy_increment
        self.spawn_next_collectible()


# ==================== GLOBAL GAME STATE ====================
game = GameState()


# ==================== DRAWING FUNCTIONS ====================
def draw_text(x, y, text, font=GLUT_BITMAP_HELVETICA_18):
    """Draw 2D text on screen (adapted from 3D_OpenGL_Intro.py)"""
    glColor3f(1, 1, 1)
    glMatrixMode(GL_PROJECTION)
    glPushMatrix()
    glLoadIdentity()
    gluOrtho2D(0, WINDOW_WIDTH, 0, WINDOW_HEIGHT)
    
    glMatrixMode(GL_MODELVIEW)
    glPushMatrix()
    glLoadIdentity()
    
    glRasterPos2f(x, y)
    for ch in text:
        glutBitmapCharacter(font, ord(ch))
    
    glPopMatrix()
    glMatrixMode(GL_PROJECTION)
    glPopMatrix()
    glMatrixMode(GL_MODELVIEW)


def draw_player():
    """Draw a running person with animated limbs, or lying down when dead"""
    glPushMatrix()
    glTranslatef(game.player.pos.x, game.player.pos.y, game.player.pos.z)
    
    # If monkeys are chasing and they have arrived, player lies on ground
    if game.state == MONKEYS_CHASING and getattr(game, 'monkeys_arrived', False):
        # Player is knocked down and lying on the ground
        glRotatef(90, 1, 0, 0)  # Rotate forward to lie on ground
        # Draw legs first so torso overlays them (painter's order)
        # === LEFT LEG ===
        glPushMatrix()
        glTranslatef(-5, 0, -12)
        glColor3f(0.3, 0.3, 0.5)  # Dark pants
        glScalef(0.45, 0.45, 1)
        glutSolidCube(12)
        glPopMatrix()

        # === RIGHT LEG ===
        glPushMatrix()
        glTranslatef(5, 0, -12)
        glColor3f(0.3, 0.3, 0.5)
        glScalef(0.45, 0.45, 1)
        glutSolidCube(12)
        glPopMatrix()

        # === BODY (Torso) ===
        glPushMatrix()
        glTranslatef(0, 0, -5)
        glColor3f(0.2, 0.6, 1.0)  # Blue shirt
        glScalef(1, 0.6, 1.5)
        glutSolidCube(16)
        glPopMatrix()

        # === HEAD ===
        glPushMatrix()
        glTranslatef(0, 0, 12)
        glColor3f(1.0, 0.85, 0.7)  # Skin color
        gluSphere(gluNewQuadric(), 7, 10, 10)
        glPopMatrix()

        # === LEFT ARM ===
        glPushMatrix()
        glTranslatef(-10, 0, 3)
        glColor3f(1.0, 0.85, 0.7)  # Skin
        glScalef(0.3, 0.3, 0.8)
        glutSolidCube(10)
        glPopMatrix()

        # === RIGHT ARM ===
        glPushMatrix()
        glTranslatef(10, 0, 3)
        glColor3f(1.0, 0.85, 0.7)  # Skin
        glScalef(0.3, 0.3, 0.8)
        glutSolidCube(10)
        glPopMatrix()
    else:

        anim = game.player.anim_time
        leg_swing = math.sin(anim) * 30  # Degrees
        arm_swing = math.sin(anim + math.pi) * 25  # Opposite to legs
        
        # === BODY (Torso) ===
        glPushMatrix()
        glTranslatef(0, 0, 25)
        glColor3f(0.2, 0.6, 1.0)  # Blue shirt
        glScalef(1, 0.6, 1.5)
        glutSolidCube(16)
        glPopMatrix()
        
        # === HEAD ===
        glPushMatrix()
        glTranslatef(0, 0, 42)
        glColor3f(1.0, 0.85, 0.7)  # Skin color
        gluSphere(gluNewQuadric(), 7, 10, 10)
        glPopMatrix()
        
        # === LEFT LEG ===
        glPushMatrix()
        glTranslatef(-5, 0, 12)
        glRotatef(leg_swing, 1, 0, 0)  # Swing forward/back
        glColor3f(0.3, 0.3, 0.5)  # Dark pants
        glTranslatef(0, 0, -6)
        glScalef(0.4, 0.4, 1)
        glutSolidCube(12)
        glPopMatrix()
        
        # === RIGHT LEG ===
        glPushMatrix()
        glTranslatef(5, 0, 12)
        glRotatef(-leg_swing, 1, 0, 0)  # Opposite swing
        glColor3f(0.3, 0.3, 0.5)
        glTranslatef(0, 0, -6)
        glScalef(0.4, 0.4, 1)
        glutSolidCube(12)
        glPopMatrix()
        
        # === LEFT ARM ===
        glPushMatrix()
        glTranslatef(-10, 0, 30)
        glRotatef(arm_swing, 1, 0, 0)  # Swing opposite to legs
        glColor3f(1.0, 0.85, 0.7)  # Skin
        glTranslatef(0, 0, -5)
        glScalef(0.3, 0.3, 0.8)
        glutSolidCube(10)
        glPopMatrix()
        
        # === RIGHT ARM ===
        glPushMatrix()
        glTranslatef(10, 0, 30)
        glRotatef(-arm_swing, 1, 0, 0)  # Opposite swing
        glColor3f(1.0, 0.85, 0.7)  # Skin
        glTranslatef(0, 0, -5)
        glScalef(0.3, 0.3, 0.8)
        glutSolidCube(10)
        glPopMatrix()
    
    glPopMatrix()


def draw_enemies():
    """Draw monkey enemies chasing from behind, or attacking when at player"""
    # Draw all three monkey enemies so they are visible while active.
    for enemy in game.enemies:
        if not getattr(enemy, 'active', True):
            continue
        draw_single_enemy(enemy)


def draw_single_enemy(enemy):
    """Draw a single enemy instance (extracted for per-entity ordering)."""
    glPushMatrix()
    # Use enemy.pos.z which will be modified by jump logic during MONKEYS_CHASING
    glTranslatef(enemy.pos.x, enemy.pos.y, enemy.pos.z)

    # Monkey animation - more aggressive when chasing player
    anim = enemy.anim_time
    if enemy.attacking:
        arm_swing = math.sin(anim * 0.7) * 80  # violent attack motion when at player
    elif game.state == MONKEYS_CHASING:
        if getattr(enemy, 'jumping', False):
            arm_swing = math.sin(anim * 0.5) * 20
        else:
            arm_swing = 0
    else:
        arm_swing = math.sin(anim) * 20

    # === MONKEY BODY ===
    glPushMatrix()
    glTranslatef(0, 0, 15)
    glColor3f(0.45, 0.25, 0.1)  # Brown fur
    glScalef(1, 0.8, 1.2)
    glutSolidCube(18)
    glPopMatrix()

    # === MONKEY HEAD ===
    glPushMatrix()
    glTranslatef(0, 0, 30)
    glColor3f(0.5, 0.3, 0.15)  # Brown
    gluSphere(gluNewQuadric(), 10, 10, 10)
    # (Removed the additional face sphere to avoid stray ball on head)
    glPopMatrix()

    # === LEFT ARM ===
    glPushMatrix()
    glTranslatef(-12, 0, 18)
    glRotatef(arm_swing + 30, 1, 0, 0)
    glColor3f(0.45, 0.25, 0.1)
    glTranslatef(0, 0, -8)
    glScalef(0.4, 0.4, 1)
    glutSolidCube(12)
    glPopMatrix()

    # === RIGHT ARM ===
    glPushMatrix()
    glTranslatef(12, 0, 18)
    glRotatef(-arm_swing + 30, 1, 0, 0)
    glColor3f(0.45, 0.25, 0.1)
    glTranslatef(0, 0, -8)
    glScalef(0.4, 0.4, 1)
    glutSolidCube(12)
    glPopMatrix()

    # === LEGS ===
    glPushMatrix()
    glTranslatef(-6, 0, 5)
    glColor3f(0.45, 0.25, 0.1)
    glutSolidCube(8)
    glPopMatrix()

    glPushMatrix()
    glTranslatef(6, 0, 5)
    glColor3f(0.45, 0.25, 0.1)
    glutSolidCube(8)
    glPopMatrix()

    glPopMatrix()


def draw_boss_gorilla():
    """Draw the big boss gorilla chasing the player"""
    if not game.boss.active:
        return
    
    boss = game.boss
    glPushMatrix()
    glTranslatef(boss.pos.x, boss.pos.y, boss.pos.z)
    
    # Scale up - boss is much bigger
    scale = 2.5
    glScalef(scale, scale, scale)
    
    # Animation - very aggressive and fast
    anim = boss.anim_time
    arm_swing = math.sin(anim * 0.8) * 60 if not boss.is_charging else math.sin(anim * 1.5) * 90
    
    # Roaring effect - head tilts back
    roar_tilt = -30 if boss.roar_timer > 0 else 0
    
    # === GORILLA BODY (massive chest) ===
    glPushMatrix()
    glTranslatef(0, 0, 15)
    glColor3f(0.15, 0.15, 0.15)  # Dark gray/black fur
    glScalef(1.4, 1.0, 1.8)  # Wide chest
    glutSolidCube(18)
    glPopMatrix()
    
    # === GORILLA HEAD (huge) ===
    glPushMatrix()
    glTranslatef(0, 0, 30)
    glRotatef(roar_tilt, 1, 0, 0)  # Tilt back when roaring
    glColor3f(0.2, 0.2, 0.2)
    gluSphere(gluNewQuadric(), 12, 12, 12)
    
    # Fierce face
    glTranslatef(0, 10, 2)
    glColor3f(0.1, 0.1, 0.1)
    gluSphere(gluNewQuadric(), 6, 8, 8)
    
    # Angry red eyes
    glColor3f(1, 0, 0)
    glPushMatrix()
    glTranslatef(-4, 3, 3)
    gluSphere(gluNewQuadric(), 2, 6, 6)
    glPopMatrix()
    glPushMatrix()
    glTranslatef(4, 3, 3)
    gluSphere(gluNewQuadric(), 2, 6, 6)
    glPopMatrix()
    
    # Large teeth when roaring
    if boss.roar_timer > 0:
        glColor3f(1, 1, 1)
        glPushMatrix()
        glTranslatef(-2, 5, 0)
        glScalef(0.3, 0.3, 1)
        glutSolidCube(3)
        glPopMatrix()
        glPushMatrix()
        glTranslatef(2, 5, 0)
        glScalef(0.3, 0.3, 1)
        glutSolidCube(3)
        glPopMatrix()
    
    glPopMatrix()
    
    # === MASSIVE ARMS (gorilla knuckle-walk style) ===
    glPushMatrix()
    glTranslatef(-15, 0, 18)
    glRotatef(arm_swing + 45, 1, 0, 0)
    glColor3f(0.15, 0.15, 0.15)
    glTranslatef(0, 0, -10)
    glScalef(0.7, 0.7, 1.5)
    glutSolidCube(12)
    # Huge fist
    glTranslatef(0, 0, -10)
    glColor3f(0.1, 0.1, 0.1)
    gluSphere(gluNewQuadric(), 6, 8, 8)
    glPopMatrix()
    
    glPushMatrix()
    glTranslatef(15, 0, 18)
    glRotatef(-arm_swing + 45, 1, 0, 0)
    glColor3f(0.15, 0.15, 0.15)
    glTranslatef(0, 0, -10)
    glScalef(0.7, 0.7, 1.5)
    glutSolidCube(12)
    # Huge fist
    glTranslatef(0, 0, -10)
    glColor3f(0.1, 0.1, 0.1)
    gluSphere(gluNewQuadric(), 6, 8, 8)
    glPopMatrix()
    
    # === THICK LEGS ===
    glPushMatrix()
    glTranslatef(-8, 0, 5)
    glColor3f(0.15, 0.15, 0.15)
    glScalef(1, 1, 1.5)
    glutSolidCube(10)
    glPopMatrix()
    
    glPushMatrix()
    glTranslatef(8, 0, 5)
    glColor3f(0.15, 0.15, 0.15)
    glScalef(1, 1, 1.5)
    glutSolidCube(10)
    glPopMatrix()
    
    glPopMatrix()


def draw_obstacles():
    """Draw obstacles as wooden logs and rocks on the ground"""
    for obstacle in game.obstacles:
        if not obstacle.active:
            continue
        glPushMatrix()
        glTranslatef(obstacle.pos.x, obstacle.pos.y, obstacle.pos.z)
        # If obstacle is still falling (any type spawned with init_z), show falling orientation
        if obstacle.pos.z > 0:
            # Draw falling cylinder (rotate so axis points across X)
            glColor3f(0.45, 0.28, 0.12)
            length = 38
            glPushMatrix()
            glRotatef(90, 0, 1, 0)
            glTranslatef(0, 0, -length/2)
            # Slightly thicker for logs
            radius_top = 9 if obstacle.obstacle_type == 'log' else 6
            radius_bottom = 9 if obstacle.obstacle_type == 'log' else 5
            gluCylinder(gluNewQuadric(), radius_top, radius_bottom, length, 12, 4)
            glPopMatrix()
        else:
            # Landed on ground: draw per-type
            if obstacle.obstacle_type == 'branch':
                length = 35
                glPushMatrix()
                glRotatef(90, 0, 1, 0)
                glTranslatef(0, 0, -length/2)
                gluCylinder(gluNewQuadric(), 8, 6, length, 12, 4)
                glPushMatrix()
                glTranslatef(0, 0, 0)
                glutSolidCube(6)
                glPopMatrix()
                glPushMatrix()
                glTranslatef(0, 0, length)
                glutSolidCube(6)
                glPopMatrix()
                glPopMatrix()
            elif obstacle.obstacle_type == 'log':
                # Wooden log lying across the path (lay horizontally after landing)
                glColor3f(0.4, 0.25, 0.1)  # Brown wood
                length = 35
                glPushMatrix()
                # Rotate cylinder axis to run across the road (X axis)
                glRotatef(90, 0, 1, 0)
                # Center the cylinder so it lies centered on obstacle.pos
                glTranslatef(0, 0, -length/2)
                gluCylinder(gluNewQuadric(), 8, 8, length, 12, 4)
                # End caps using triangle-fan disk
                glColor3f(0.55, 0.35, 0.15)
                draw_disk(8, slices=12)
                glTranslatef(0, 0, length)
                draw_disk(8, slices=12)
                glPopMatrix()
            else:
                # Rock on the ground
                glColor3f(0.5, 0.5, 0.55)  # Gray rock
                glScalef(1.2, 1, 0.7)
                glutSolidCube(20)
                # Add some texture with smaller rocks
                glColor3f(0.4, 0.4, 0.45)
                glTranslatef(8, 5, 8)
                glutSolidCube(8)
                glTranslatef(-16, -3, -5)
                glutSolidCube(6)
        
        glPopMatrix()


def draw_disk(radius, slices=16):
    """Draw a flat disk in the local XY plane using a triangle fan.
    Uses only basic glBegin/glVertex calls (compatible with sample file).
    """
    # Approximate a filled disk by composing triangles (center + two edge verts)
    glBegin(GL_TRIANGLES)
    for i in range(slices):
        ang0 = 2.0 * math.pi * i / slices
        ang1 = 2.0 * math.pi * (i + 1) / slices
        x0 = math.cos(ang0) * radius
        y0 = math.sin(ang0) * radius
        x1 = math.cos(ang1) * radius
        y1 = math.sin(ang1) * radius
        # Triangle: center, p0, p1
        glVertex3f(0.0, 0.0, 0.0)
        glVertex3f(x0, y0, 0.0)
        glVertex3f(x1, y1, 0.0)
    glEnd()


def draw_coins():
    """Draw coin cylinders"""
    for coin in game.coins:
        if coin.active:
            glPushMatrix()
            glTranslatef(coin.pos.x, coin.pos.y, coin.pos.z)
            glRotatef(coin.rotation, 0, 0, 1)
            glColor3f(1, 1, 0)
            gluCylinder(gluNewQuadric(), coin.size, coin.size, coin.size * 0.5, 10, 10)
            glPopMatrix()


def draw_collectibles():
    """Draw collectible items with proper identifiable shapes"""
    for collectible in game.collectibles:
        if not collectible.active:
            continue
        glPushMatrix()
        glTranslatef(collectible.pos.x, collectible.pos.y, collectible.pos.z)
        glRotatef(collectible.rotation, 0, 0, 1)
        
        if collectible.type == 'key':
            # Golden KEY shape
            glColor3f(1.0, 0.85, 0.0)  # Gold color
            
            # Key head (ring part)
            glPushMatrix()
            glTranslatef(0, 0, 10)
            # Replace torus (not used in sample) with a flattened sphere
            glPushMatrix()
            glScalef(1.0, 1.0, 0.45)
            gluSphere(gluNewQuadric(), 8, 10, 10)
            glPopMatrix()
            glPopMatrix()
            
            # Key shaft
            glPushMatrix()
            glTranslatef(0, 0, -5)
            gluCylinder(gluNewQuadric(), 2, 2, 15, 8, 4)
            glPopMatrix()
            
            # Key teeth
            glPushMatrix()
            glTranslatef(-4, 0, -8)
            glutSolidCube(4)
            glTranslatef(0, 0, 5)
            glutSolidCube(3)
            glPopMatrix()
            
        elif collectible.type == 'box':
            # Treasure BOX / Chest
            glColor3f(0.6, 0.3, 0.1)  # Brown wood
            
            # Box body
            glPushMatrix()
            glScalef(1.5, 1, 1)
            glutSolidCube(18)
            glPopMatrix()
            
            # Box lid
            glColor3f(0.5, 0.25, 0.05)
            glPushMatrix()
            glTranslatef(0, 0, 12)
            glScalef(1.6, 1.1, 0.4)
            glutSolidCube(18)
            glPopMatrix()
            
            # Gold trim
            glColor3f(1.0, 0.8, 0.0)
            glPushMatrix()
            glTranslatef(0, 10, 5)
            glutSolidCube(5)  # Lock
            glPopMatrix()
            
        elif collectible.type == 'gun':
            # GUN shape
            glColor3f(0.3, 0.3, 0.35)  # Dark metal
            
            # Gun barrel
            glPushMatrix()
            glRotatef(90, 1, 0, 0)
            gluCylinder(gluNewQuadric(), 3, 3, 25, 10, 4)
            glPopMatrix()
            
            # Gun body/grip
            glColor3f(0.25, 0.25, 0.3)
            glPushMatrix()
            glTranslatef(0, -8, -8)
            glScalef(0.6, 1, 1.5)
            glutSolidCube(12)
            glPopMatrix()
            
            # Gun handle
            glColor3f(0.4, 0.25, 0.1)  # Brown grip
            glPushMatrix()
            glTranslatef(0, -8, -18)
            glScalef(0.5, 0.8, 1)
            glutSolidCube(10)
            glPopMatrix()
            
            # Gun sight
            glColor3f(0.2, 0.2, 0.2)
            glPushMatrix()
            glTranslatef(0, -5, 5)
            glutSolidCube(3)
            glPopMatrix()
        
        glPopMatrix()


def draw_pyramid(size):
    """Helper function to draw pyramid"""
    vertices = [
        (0, 0, size),
        (size, -size, -size),
        (size, size, -size),
        (-size, size, -size),
        (-size, -size, -size)
    ]
    
    faces = [
        [0, 1, 2],
        [0, 2, 3],
        [0, 3, 4],
        [0, 4, 1],
        [1, 2, 3],
        [3, 4, 1]
    ]
    
    glBegin(GL_TRIANGLES)
    for face in faces:
        for vertex in face:
            glVertex3fv(vertices[vertex])
    glEnd()


def draw_gate():
    """Draw gate to shooting gallery"""
    if game.state == SHOOTING_GALLERY or game.state != GAME_PLAYING:
        return
    
    # Calculate gate position relative to player
    gate_distance = game.next_gate_distance - game.player.distance
    if gate_distance < 0 or gate_distance > 200:
        return
    
    gate_y = gate_distance * DRAW_SCALE
    
    glPushMatrix()
    glTranslatef(0, gate_y, 0)
    
    # Gate pillars
    glColor3f(0.6, 0.5, 0.2)  # Stone/gold color
    
    # Left pillar
    glPushMatrix()
    glTranslatef(-50, 0, 0)
    glScalef(1, 1, 3)
    glutSolidCube(20)
    glPopMatrix()
    
    # Right pillar
    glPushMatrix()
    glTranslatef(50, 0, 0)
    glScalef(1, 1, 3)
    glutSolidCube(20)
    glPopMatrix()
    
    # Top beam
    glPushMatrix()
    glTranslatef(0, 0, 60)
    glScalef(5, 1, 0.5)
    glutSolidCube(20)
    glPopMatrix()
    
    # Decorative elements
    glColor3f(1.0, 0.8, 0.0)  # Gold
    glPushMatrix()
    glTranslatef(0, 0, 70)
    gluSphere(gluNewQuadric(), 8, 10, 10)
    glPopMatrix()
    
    glPopMatrix()


def draw_shooting_gallery():
    """Draw shooting gallery room and elements"""
    # Draw room walls with torch lighting effect
    glColor3f(0.25, 0.2, 0.15)  # Darker stone
    
    # Floor with some pattern
    glBegin(GL_QUADS)
    glColor3f(0.3, 0.25, 0.2)
    glVertex3f(-150, 0, 0)
    glVertex3f(150, 0, 0)
    glColor3f(0.2, 0.15, 0.1)
    glVertex3f(150, 500, 0)
    glVertex3f(-150, 500, 0)
    glEnd()
    
    # Back wall
    glBegin(GL_QUADS)
    glColor3f(0.25, 0.2, 0.15)
    glVertex3f(-150, 450, 0)
    glVertex3f(150, 450, 0)
    glVertex3f(150, 450, 100)
    glVertex3f(-150, 450, 100)
    glEnd()
    
    # Side walls
    glBegin(GL_QUADS)
    glColor3f(0.28, 0.23, 0.18)
    glVertex3f(-150, 0, 0)
    glVertex3f(-150, 500, 0)
    glVertex3f(-150, 500, 100)
    glVertex3f(-150, 0, 100)
    
    glVertex3f(150, 0, 0)
    glVertex3f(150, 500, 0)
    glVertex3f(150, 500, 100)
    glVertex3f(150, 0, 100)
    glEnd()
    
    # Draw small monkey monsters
    for monster in game.small_monsters:
        if monster.is_alive:
            glPushMatrix()
            glTranslatef(monster.pos.x, monster.pos.y, monster.pos.z)
            
            # Monkey animation - smaller and cuter than big monkeys
            anim = monster.anim_time
            arm_swing = math.sin(anim) * 40
            
            # === SMALL MONKEY BODY ===
            glPushMatrix()
            glTranslatef(0, 0, 0)
            glColor3f(0.6, 0.4, 0.2)  # Lighter brown than big monkeys
            glScalef(0.8, 0.6, 1.0)
            gluSphere(gluNewQuadric(), 10, 10, 10)
            glPopMatrix()
            
            # === SMALL MONKEY HEAD ===
            glPushMatrix()
            glTranslatef(0, 0, 12)
            glColor3f(0.65, 0.45, 0.25)
            gluSphere(gluNewQuadric(), 8, 10, 10)
            # Face
            glTranslatef(0, 6, 0)
            glColor3f(0.95, 0.8, 0.7)
            gluSphere(gluNewQuadric(), 4, 8, 8)
            glPopMatrix()
            
            # === ANGRY EYES ===
            glColor3f(1, 0, 0)
            glPushMatrix()
            glTranslatef(-3, 6, 15)
            gluSphere(gluNewQuadric(), 1.5, 6, 6)
            glPopMatrix()
            glPushMatrix()
            glTranslatef(3, 6, 15)
            gluSphere(gluNewQuadric(), 1.5, 6, 6)
            glPopMatrix()
            
            # === LEFT ARM (throwing motion) ===
            glPushMatrix()
            glTranslatef(-8, 0, 8)
            glRotatef(arm_swing + 45, 1, 0, 0)
            glColor3f(0.6, 0.4, 0.2)
            glTranslatef(0, 0, -4)
            glScalef(0.3, 0.3, 0.8)
            glutSolidCube(8)
            glPopMatrix()
            
            # === RIGHT ARM ===
            glPushMatrix()
            glTranslatef(8, 0, 8)
            glRotatef(-arm_swing + 45, 1, 0, 0)
            glColor3f(0.6, 0.4, 0.2)
            glTranslatef(0, 0, -4)
            glScalef(0.3, 0.3, 0.8)
            glutSolidCube(8)
            glPopMatrix()
            
            # === LEGS ===
            glColor3f(0.6, 0.4, 0.2)
            glPushMatrix()
            glTranslatef(-4, 0, -5)
            glutSolidCube(5)
            glPopMatrix()
            glPushMatrix()
            glTranslatef(4, 0, -5)
            glutSolidCube(5)
            glPopMatrix()
            
            glPopMatrix()
    
    # Draw projectiles with glow
    for proj in game.projectiles:
        if proj.active:
            glPushMatrix()
            glTranslatef(proj.pos.x, proj.pos.y, proj.pos.z)
            # Outer glow
            glColor3f(1, 0.3, 0)
            gluSphere(gluNewQuadric(), 8, 8, 8)
            # Inner core
            glColor3f(1, 0.8, 0)
            gluSphere(gluNewQuadric(), 5, 8, 8)
            glPopMatrix()
    
    # Draw player bullets
    for bullet in game.player_bullets:
        if bullet.active:
            glPushMatrix()
            glTranslatef(bullet.pos.x, bullet.pos.y, bullet.pos.z)
            glColor3f(0, 1, 1)  # Cyan bullet
            gluSphere(gluNewQuadric(), 4, 8, 8)
            # Trail effect
            glColor3f(0.5, 1, 1)
            glTranslatef(0, -2, 0)
            gluSphere(gluNewQuadric(), 2, 6, 6)
            glPopMatrix()
    
    # Draw hit markers (X marks)
    for x, y, z, life in game.hit_markers:
        alpha = life / 0.5
        glPushMatrix()
        glTranslatef(x, y, z)
        glColor3f(1 * alpha, 0, 0)
        glBegin(GL_LINES)
        glVertex3f(-5, 0, -5)
        glVertex3f(5, 0, 5)
        glVertex3f(-5, 0, 5)
        glVertex3f(5, 0, -5)
        glEnd()
        glPopMatrix()


def draw_crosshair():
    """Draw crosshair for shooting"""
    if game.state != SHOOTING_GALLERY:
        return
    
    glMatrixMode(GL_PROJECTION)
    glPushMatrix()
    glLoadIdentity()
    gluOrtho2D(0, WINDOW_WIDTH, 0, WINDOW_HEIGHT)
    glMatrixMode(GL_MODELVIEW)
    glPushMatrix()
    glLoadIdentity()
    
    # Muzzle flash
    if game.muzzle_flash > 0:
        glColor3f(1, 1, 0.5)
        cx = WINDOW_WIDTH // 2
        cy = WINDOW_HEIGHT // 2
        glBegin(GL_QUADS)
        glVertex2f(cx - 50, cy - 50)
        glVertex2f(cx + 50, cy - 50)
        glVertex2f(cx + 50, cy + 50)
        glVertex2f(cx - 50, cy + 50)
        glEnd()
    
    glColor3f(1, 1, 1)
    
    cx = WINDOW_WIDTH // 2
    cy = WINDOW_HEIGHT // 2
    size = 15
    
    glBegin(GL_LINES)
    # Horizontal line
    glVertex2f(cx - size, cy)
    glVertex2f(cx + size, cy)
    # Vertical line
    glVertex2f(cx, cy - size)
    glVertex2f(cx, cy + size)
    glEnd()
    
    # Outer circle
    glBegin(GL_LINE_LOOP)
    for i in range(20):
        angle = 2 * math.pi * i / 20
        glVertex2f(cx + math.cos(angle) * 25, cy + math.sin(angle) * 25)
    glEnd()
    
    # Combo indicator
    if game.combo_count > 1:
        glColor3f(1, 1, 0)
        glRasterPos2f(cx + 35, cy)
        text = f"x{game.combo_count}"
        for ch in text:
            glutBitmapCharacter(GLUT_BITMAP_HELVETICA_18, ord(ch))
    
    glPopMatrix()
    glMatrixMode(GL_PROJECTION)
    glPopMatrix()
    glMatrixMode(GL_MODELVIEW)


def draw_particles():
    """Draw particle effects"""
    glBegin(GL_POINTS)
    for particle in game.particles:
        alpha = 1.0 - (particle.age / particle.lifetime)
        glColor3f(particle.color[0] * alpha, particle.color[1] * alpha, particle.color[2] * alpha)
        glVertex3f(particle.pos.x, particle.pos.y, particle.pos.z)
    glEnd()


def draw_game_floor():
    """Draw the old stone road floor with brick/stone patterns and large gaps"""
    # Use distance (meters) converted to drawing units to create scrolling pattern
    scroll_offset = (game.player.distance * DRAW_SCALE) % 150
    
    # Main road - old cracked stone/brick pattern
    glBegin(GL_QUADS)
    glColor3f(0.35, 0.32, 0.28)  # Stone/brick gray color
    
    # Main road stretches far ahead
    glVertex3f(-100, -200, -1)
    glVertex3f(100, -200, -1)
    glVertex3f(100, 800, -1)
    glVertex3f(-100, 800, -1)
    glEnd()
    
    # Draw brick/stone pattern on road
    glColor3f(0.3, 0.27, 0.23)  # Darker stone for cracks
    glBegin(GL_LINES)
    for i in range(-3, 15):
        brick_y = i * 150 - scroll_offset
        if brick_y > -200 and brick_y < 800:
            # Horizontal brick cracks
            glVertex3f(-100, brick_y, 0.1)
            glVertex3f(100, brick_y, 0.1)
            
            # Vertical brick divisions (left lane)
            glVertex3f(-67, brick_y, 0.1)
            glVertex3f(-67, brick_y + 35, 0.1)
            
            # Vertical brick divisions (center)
            glVertex3f(0, brick_y, 0.1)
            glVertex3f(0, brick_y + 35, 0.1)
            
            # Vertical brick divisions (right lane)
            glVertex3f(67, brick_y, 0.1)
            glVertex3f(67, brick_y + 35, 0.1)
    glEnd()
    
    # Draw large road gaps (broken sections) with animated cracks
    for gap in game.road_gaps:
        if gap.active:
            # Draw gap as a dark abyss
            glColor3f(0.02, 0.02, 0.05)  # Almost black
            glBegin(GL_QUADS)
            glVertex3f(-100, gap.pos.y - gap.length/2, -10)
            glVertex3f(100, gap.pos.y - gap.length/2, -10)
            glVertex3f(100, gap.pos.y + gap.length/2, -10)
            glVertex3f(-100, gap.pos.y + gap.length/2, -10)
            glEnd()
            
            # Draw jagged broken edges
            glColor3f(0.2, 0.18, 0.15)  # Dark rocky edge
            glBegin(GL_QUADS)
            # Left edge of gap
            glVertex3f(-100, gap.pos.y - gap.length/2, -1)
            glVertex3f(-95, gap.pos.y - gap.length/2, -1)
            glVertex3f(-95, gap.pos.y - gap.length/2 - 8, -10)
            glVertex3f(-100, gap.pos.y - gap.length/2 - 8, -10)
            # Right edge of gap
            glVertex3f(100, gap.pos.y + gap.length/2, -1)
            glVertex3f(95, gap.pos.y + gap.length/2, -1)
            glVertex3f(95, gap.pos.y + gap.length/2 + 8, -10)
            glVertex3f(100, gap.pos.y + gap.length/2 + 8, -10)
            glEnd()
            
            # Draw crack lines
            glColor3f(0.15, 0.13, 0.1)
            glBegin(GL_LINES)
            glVertex3f(-100, gap.pos.y - gap.length/2, 0.1)
            glVertex3f(100, gap.pos.y - gap.length/2, 0.1)
            glVertex3f(-100, gap.pos.y + gap.length/2, 0.1)
            glVertex3f(100, gap.pos.y + gap.length/2, 0.1)
            glEnd()
    
    # Draw worn lane dividers
    glColor3f(0.7, 0.65, 0.55)  # Faded light stone
    glBegin(GL_QUADS)
    for i in range(-3, 15):
        stripe_y = i * 50 - scroll_offset
        if stripe_y > -200 and stripe_y < 800:
            # Left lane marker (faded)
            glVertex3f(-42, stripe_y, 0.1)
            glVertex3f(-38, stripe_y, 0.1)
            glVertex3f(-38, stripe_y + 30, 0.1)
            glVertex3f(-42, stripe_y + 30, 0.1)
            # Right lane marker (faded)
            glVertex3f(38, stripe_y, 0.1)
            glVertex3f(42, stripe_y, 0.1)
            glVertex3f(42, stripe_y + 30, 0.1)
            glVertex3f(38, stripe_y + 30, 0.1)
    glEnd()


def draw_sky_and_clouds():
    """Draw blue jungle sky background with day/night mode support"""
    # Disable depth test for sky so it doesn't block other objects
    glDisable(GL_DEPTH_TEST)

    if game.night_mode:
        # Night sky colors
        sky_bottom = (0.05, 0.05, 0.15)
        sky_mid = (0.08, 0.08, 0.2)
        sky_top = (0.03, 0.03, 0.1)
        cloud_color = (0.3, 0.3, 0.35)  # Gray clouds at night
    else:
        # Day sky colors
        sky_bottom = (0.4, 0.7, 1.0)
        sky_mid = (0.3, 0.6, 0.95)
        sky_top = (0.1, 0.3, 0.8)
        cloud_color = (1.0, 1.0, 0.95)  # White clouds

    glMatrixMode(GL_PROJECTION)
    glPushMatrix()
    glLoadIdentity()
    gluOrtho2D(0, WINDOW_WIDTH, 0, WINDOW_HEIGHT)
    glMatrixMode(GL_MODELVIEW)
    glPushMatrix()
    glLoadIdentity()

    glBegin(GL_QUADS)
    # Bottom (horizon)
    glColor3f(*sky_bottom)
    glVertex3f(0, 0, 0)
    glVertex3f(WINDOW_WIDTH, 0, 0)
    # Top
    glColor3f(*sky_top)
    glVertex3f(WINDOW_WIDTH, WINDOW_HEIGHT, 0)
    glVertex3f(0, WINDOW_HEIGHT, 0)
    glEnd()

    # Restore projection/modelview
    glPopMatrix()
    glMatrixMode(GL_PROJECTION)
    glPopMatrix()
    glMatrixMode(GL_MODELVIEW)

    # Draw clouds high in the sky
    for cloud in game.clouds:
        glPushMatrix()
        glTranslatef(cloud.pos.x, cloud.pos.y, cloud.pos.z)
        # Clouds change color based on day/night
        glColor3f(*cloud_color)
        
        # Main cloud body (multiple spheres)
        gluSphere(gluNewQuadric(), cloud.size, 10, 10)
        
        glTranslatef(cloud.size * 0.7, 0, -5)
        gluSphere(gluNewQuadric(), cloud.size * 0.85, 10, 10)
        
        glTranslatef(-cloud.size * 1.4, 5, 3)
        gluSphere(gluNewQuadric(), cloud.size * 0.75, 10, 10)
        
        # Additional cloud puffs
        glTranslatef(cloud.size * 0.5, -8, 10)
        glColor3f(0.95, 0.95, 0.9)  # Slightly darker white
        gluSphere(gluNewQuadric(), cloud.size * 0.6, 8, 8)
        glPopMatrix()

    # Re-enable depth test for other objects
    glEnable(GL_DEPTH_TEST)


def draw_rain():
    """Draw rain particles falling - only on level 3"""
    if game.level < 3:
        return
    glColor3f(0.7, 0.8, 1.0)  # Light blue rain color
    glBegin(GL_LINES)

    # Use combined time so rain continues during death animation
    time_val = game.game_time + getattr(game, 'death_timer', 0)

    # Draw rain streaks (fall straight down, no angle) — varying Y over time
    random.seed(int(time_val) % 100)  # Deterministic but changing
    for i in range(200):  # 200 rain drops
        # Random horizontal position and depth
        rain_x = random.uniform(-500, 500)
        rain_z = random.uniform(50, 400)
        # initial vertical offset, then move down with time_val
        rain_y = random.uniform(-300, 800)
        rain_drop_y = (rain_y - (time_val * 3.0)) % 1100 - 300

        # Draw vertical rain line (length 20)
        glVertex3f(rain_x, rain_drop_y + 20, rain_z)
        glVertex3f(rain_x, rain_drop_y, rain_z)

    glEnd()
    random.seed()  # Reset seed

def draw_player_final():
    global first_person
    glPushMatrix()
    # Move player
    glTranslatef(player_x, player_y, 0)

    # Lie down if game over
    if game_over:
        first_person = False
        glRotatef(90, 1, 0, 0)   # fall flat
    else:
        glRotatef(gun_angle, 0, 0, 1)

    
    #legs
    glColor3f(0.3, 0.3, 0.5)
    glTranslatef(20, 0, 0) 
    gluCylinder(gluNewQuadric(), 5, 15, 50, 10, 10)  # parameters are: quadric, base radius, top radius, height, slices, stacks
    glTranslatef(-40, 0, 0) 
    gluCylinder(gluNewQuadric(), 5, 15, 50, 10, 10)

# body
    glTranslatef(20, 0, 50) 
    
    glColor3f(0.2, 0.6, 1.0)
    glutSolidCube(30) 
    glTranslatef(0, 0, 30) 
    glColor3f(0.50, 0.50, 0.00)
    glutSolidCube(30) 
# #hands guns
    glTranslatef(0, 0, 0) 
    glRotatef(-90, 1, 0, 0)  # parameters are: angle, x, y, z
    glColor3f(1.0, 0.85, 0.7)
    glTranslatef(20, 0, 0) 
    gluCylinder(gluNewQuadric(), 10, 2, 50, 10, 10)  # parameters are: quadric, base radius, top radius, height, slices, stacks
    glTranslatef(-40, 0, 0) 
    gluCylinder(gluNewQuadric(), 10, 2, 50, 10, 10)


    glColor3f(0.6, 0.6, 0.6)
    glTranslatef(20, 0, 0) 
    gluCylinder(gluNewQuadric(), 10, 2, 70, 10, 10) 

    #head
    glColor3f(1.0, 0.85, 0.7)
    glTranslatef(0, -20, 0) 
    gluSphere(gluNewQuadric(), 20, 10, 10)  # parameters are: quadric, radius, slices, stacks


    glPopMatrix()




def box_init():
    global box_position
    box_position = []
    for _ in range(5):
        x = random.randint(-GRID_LENGTH+30, GRID_LENGTH-30)
        y = random.randint(-GRID_LENGTH+30, GRID_LENGTH-30)
        box_position.append([x, y])

def draw_box():
    if game_over:
        return 
    for b in box_position:
        glPushMatrix()
        glTranslatef(b[0], b[1], 0)
        glColor3f(0.396,0.263,0.129)
        glScalef(5, 5, 5)
        glutSolidCube(10)
        glPopMatrix()




def draw_bullets():
    global bullets, p_life, gorilla_health, gorilla_x, gorilla_y, game_over, throw_box, box_count, nearest_box, gorilla

    speed = 1
    new_bullets = []

    for x, y, angle in bullets:

        # Move bullet forward
        rad = angle * 3.1416 / 180
        x += speed * -sin(rad)
        y += speed * cos(rad)

        # Check if the bullet hits the gorilla (only if gorilla logic enabled)
        if gorilla:
            # Define the collision radius for the gorilla
            gorilla_radius = 30  # Adjust this based on the size of the gorilla

            # Calculate the distance between the bullet and the gorilla
            distance = ((x - gorilla_x) ** 2 + (y - gorilla_y) ** 2) ** 0.5

            # Check if the bullet hits the gorilla (distance check)
            if distance < gorilla_radius:
                print("Bullet hit the gorilla!")
                print(box_count)
                box_count = 0
                nearest_box = []
                gorilla_health -= 1  # Decrease gorilla health when hit
                # If gorilla dies, mark final fight as won
                if gorilla_health <= 0:
                    try:
                        game.state = GAME_WON
                        final_result = 'won'
                    except Exception:
                        pass
                    # disable legacy gorilla logic
                    try:
                        gorilla = False
                    except Exception:
                        pass
                # Skip this bullet (it hit the gorilla)
                continue

        # Draw the bullet (only if it hasn't hit the gorilla)
        glPushMatrix()
        glTranslatef(x, y, 70)
        glColor3f(1, 0, 0)
        glScalef(5, 5, 5)
        glutSolidCube(1)
        glPopMatrix()

        # Bullet inside walls?
        if -GRID_LENGTH < x < GRID_LENGTH and -GRID_LENGTH < y < GRID_LENGTH:
            new_bullets.append([x, y, angle])

    # Update the bullets list with the new positions, excluding those that hit the gorilla
    bullets[:] = new_bullets



def draw_gorilla():

    if gorilla==False:
        return
    glPushMatrix()
    glTranslatef(gorilla_x, gorilla_y, 0)
    # Scale up - gorilla is much bigger
    scale = 3.0  # Bigger than the player
    glScalef(scale, scale, scale)

    # === GORILLA BODY ===
    glPushMatrix()
    glTranslatef(0, 0, 15)
    glColor3f(0.15, 0.15, 0.15)  # Dark gray/black fur
    glScalef(1.4, 1.0, 1.8)  # Wide chest
    glutSolidCube(18)
    glPopMatrix()
    
    # === GORILLA HEAD ===
    glPushMatrix()
    glTranslatef(0, 0, 30)
    glColor3f(0.2, 0.2, 0.2)
    gluSphere(gluNewQuadric(), 12, 12, 12)  # Head as a sphere
    glPopMatrix()
    
    # Angry red eyes
    glColor3f(1, 0, 0)
    glPushMatrix()
    glTranslatef(-4, 3, 3)
    gluSphere(gluNewQuadric(), 2, 6, 6)
    glPopMatrix()
    glPushMatrix()
    glTranslatef(4, 3, 3)
    gluSphere(gluNewQuadric(), 2, 6, 6)
    glPopMatrix()
    
    # === MASSIVE ARMS (static pose) ===
    # Left arm
    glPushMatrix()
    glTranslatef(-15, 0, 18)
    glColor3f(0.15, 0.15, 0.15)
    glTranslatef(0, 0, -10)
    glScalef(0.7, 0.7, 1.5)
    glutSolidCube(12)
    # Arm ends with a fist
    glTranslatef(0, 0, -10)
    glColor3f(0.1, 0.1, 0.1)
    gluSphere(gluNewQuadric(), 6, 8, 8)
    glPopMatrix()

    # Right arm
    glPushMatrix()
    glTranslatef(15, 0, 18)
    glColor3f(0.15, 0.15, 0.15)
    glTranslatef(0, 0, -10)
    glScalef(0.7, 0.7, 1.5)
    glutSolidCube(12)
    # Arm ends with a fist
    glTranslatef(0, 0, -10)
    glColor3f(0.1, 0.1, 0.1)
    gluSphere(gluNewQuadric(), 6, 8, 8)
    glPopMatrix()

    # === THICK LEGS ===
    glPushMatrix()
    glTranslatef(-8, 0, 5)
    glColor3f(0.15, 0.15, 0.15)
    glScalef(1, 1, 1.5)
    glutSolidCube(10)
    glPopMatrix()
    
    glPushMatrix()
    glTranslatef(8, 0, 5)
    glColor3f(0.15, 0.15, 0.15)
    glScalef(1, 1, 1.5)
    glutSolidCube(10)
    glPopMatrix()
    
    glPopMatrix()



def update_gorilla_attack():
    global box_count, gorilla_x, gorilla_y, throw_box,  box_position, nearest_box

    if box_count >= 5:
        # Gorilla charges towards player
        if gorilla_x < player_x:
            gorilla_x += .5
        elif gorilla_x > player_x:
            gorilla_x -= .5

        if gorilla_y < player_y:
            gorilla_y += .5
        elif gorilla_y > player_y:
            gorilla_y -= .5
    else:
        if not nearest_box:  # Only calculate once if nearest box is not found
            # Gorilla goes to the nearest box
            nearest_box = min(box_position, key=lambda b: (b[0] - gorilla_x)**2 + (b[1] - gorilla_y)**2)
        
        if nearest_box:  # If a nearest box exists, gorilla moves toward it
            if gorilla_x < nearest_box[0]:
                gorilla_x += .5
            elif gorilla_x > nearest_box[0]:
                gorilla_x -= .5

            if gorilla_y < nearest_box[1]:
                gorilla_y += .5
            elif gorilla_y > nearest_box[1]:
                gorilla_y -= .5

            # When gorilla reaches the box
            if abs(gorilla_x - nearest_box[0]) < 5 and abs(gorilla_y - nearest_box[1]) < 5:
                print("Gorilla has reached the box and is ready to throw!")
                
                box_position.remove(nearest_box)  # Remove the box from the position list
                
                # Calculate the direction towards the player (angle)
                dx = player_x - nearest_box[0]
                dy = player_y - nearest_box[1]

                # Calculate angle (in degrees) from the gorilla to the player
                angle = degrees(atan2(-dx, dy)) % 360  # Angle between the box and the player

                # Add the box to the thrown_boxes list with position and angle
                # Save x, y and angle when the box is thrown
                boxes_thrown.append([nearest_box[0], nearest_box[1], angle])
                box_count += 1
                
                box_respawn()
                nearest_box = []  # Clear nearest_box after throwing
                print(boxes_thrown)
    check_gorilla_player_collision()

def check_gorilla_player_collision():
    global p_life, game_over, gorilla_x, gorilla_y, player_x, player_y, box_count

    # Define the collision radius for both the gorilla and the player
    gorilla_radius = 20  # Adjust this based on the size of the gorilla
    player_radius = 15   # Adjust this based on the size of the player

    # Calculate the distance between the gorilla and the player
    distance = ((gorilla_x - player_x) ** 2 + (gorilla_y - player_y) ** 2) ** 0.5

    # Check if the distance between the two is less than the sum of their radii
    if distance < (gorilla_radius + player_radius):
        print("Collision detected between the gorilla and the player!")
        if -GRID_LENGTH < gorilla_x+100 < GRID_LENGTH and -GRID_LENGTH < gorilla_y+100 < GRID_LENGTH:
            gorilla_x+=100
            gorilla_y+=100
        elif -GRID_LENGTH < gorilla_x+100 < GRID_LENGTH and -GRID_LENGTH < gorilla_y-100 < GRID_LENGTH:
            gorilla_x+=100
            gorilla_y-=100
        elif -GRID_LENGTH < gorilla_x-100 < GRID_LENGTH and -GRID_LENGTH < gorilla_y+100 < GRID_LENGTH:
            gorilla_x-=100
            gorilla_y+=100
        elif -GRID_LENGTH < gorilla_x-100 < GRID_LENGTH and -GRID_LENGTH < gorilla_y-100 < GRID_LENGTH: 
            gorilla_x-=100
            gorilla_y-=100           
        # Decrease the player's life
        p_life -= 1
        box_count=0
        print(f"Player hit! Remaining lives: {p_life}")
        
        # Check if the player has run out of lives
        if p_life <= 0:
            try:
                game.state = GAME_OVER
                final_result = 'lost'
            except Exception:
                pass
            print("Game Over! Player has no lives left.")
          



def update_thrown_boxes():
    global boxes_thrown, p_life, gorilla_health, game_over

    # Update position of each thrown box
    new_boxes = []
    for box in boxes_thrown:
        x, y, angle = box  # Unpack x, y, and angle for each thrown box

        # Move the box forward in the direction of its angle (like bullet movement)
        rad = angle * 3.1416 / 180  # Convert angle to radians
        x += 2 * -sin(rad)  # Move in the x-direction
        y += 2 * cos(rad)   # Move in the y-direction

        # Draw the thrown box
        glPushMatrix()
        glTranslatef(x, y, 70)  # Position the box
        glColor3f(0.396,0.263,0.129)  # Red color for the box
        glScalef(5, 5, 5)  # Scale the box
        glutSolidCube(10)  # Draw the box
        glPopMatrix()

        # Check if the box hits the player (distance check)
        if abs(x - player_x) < 10 and abs(y - player_y) < 10:
            p_life -= 1  # Decrease player life when hit by the box
            print(f"Player hit by box! Remaining lives: {p_life}")
            # After the player is hit, the box will disappear (or you can reset its position here)
            # You may reset the box's position or remove it from the list
        # If the box is out of bounds, remove it
            if p_life <= 0:
              try:
                  game.state = GAME_OVER
                  final_result = 'lost'
              except Exception:
                  pass
              print("Game Over! Player has no lives left.")
        elif not (-GRID_LENGTH < x < GRID_LENGTH and -GRID_LENGTH < y < GRID_LENGTH):
            continue  # Ignore the box if it's out of bounds
        else:
            new_boxes.append([x, y, angle])  # Keep the box in the list

    boxes_thrown[:] = new_boxes  # Update the boxes_thrown list with the new positions


def box_respawn():
    global box_position, total_box
    if len(box_position)<total_box:
        # Respawn a box when one is destroyed
        x = random.randint(-GRID_LENGTH + 30, GRID_LENGTH - 30)
        y = random.randint(-GRID_LENGTH + 30, GRID_LENGTH - 30)
        box_position.append([x, y])
    else:
        pass    

def restart_game():
    global p_life, gorilla_health, bullets, game_over
    global player_x, player_y, gun_angle
    global first_person

    first_person = False


    p_life = 10
    gorilla_health = 5
    bullets.clear()
    game_over = False

    player_x = 0
    player_y = 0
    gun_angle = 0


def setupCamera_final():
    glMatrixMode(GL_PROJECTION)
    glLoadIdentity()
    gluPerspective(fovY, 1.25, 0.1, 1500)

    glMatrixMode(GL_MODELVIEW)
    glLoadIdentity()

    if first_person:
        cam_z = 100

        rad = gun_angle * 3.1416 / 180

        # Camera IN FRONT of player
        cam_x = player_x - sin(rad) * 40
        cam_y = player_y + cos(rad) * 40

        look_x = cam_x - sin(rad) * 100
        look_y = cam_y + cos(rad) * 100
        look_z = 80

    else:
        cam_x = camera_radius * cos(camera_angle * 3.1416 / 180)
        cam_y = camera_radius * sin(camera_angle * 3.1416 / 180)
        cam_z = camera_pos[2]

        look_x, look_y, look_z = 0, 0, 0

    gluLookAt(
        cam_x, cam_y, cam_z,
        look_x, look_y, look_z,
        0, 0, 1
    )




def setup_camera():
    """Configure camera - fixed behind player, looking forward down the road"""
    glMatrixMode(GL_PROJECTION)
    glLoadIdentity()
    gluPerspective(60, WINDOW_WIDTH / WINDOW_HEIGHT, 1, 2000)
    glMatrixMode(GL_MODELVIEW)
    glLoadIdentity()
    
    # First-person view for shooting gallery
    if game.state == SHOOTING_GALLERY:
        # Camera at player eye level, looking forward with rotation
        eye_x = 0
        eye_y = 0
        eye_z = 40  # Eye height
        
        # Calculate look direction based on camera rotation
        yaw_rad = math.radians(game.camera_yaw)
        pitch_rad = math.radians(game.camera_pitch)
        
        look_x = eye_x + math.sin(yaw_rad) * math.cos(pitch_rad)
        look_y = eye_y + math.cos(yaw_rad) * math.cos(pitch_rad)
        look_z = eye_z + math.sin(pitch_rad)
        
        gluLookAt(eye_x, eye_y, eye_z,
                  look_x, look_y, look_z,
                  0, 0, 1)
        return
    
    # Player stays at Y=0, camera is behind and above
    px = game.player.pos.x
    pz = game.player.pos.z

    # Camera position: behind player (negative Y), elevated
    eye_x = px * 0.5  # Slightly follow lane changes
    # Default camera behind the player
    eye_y = -120      
    eye_z = 80 + pz   
    
    # Apply screen shake if active
    shake_x = random.uniform(-game.screen_shake * 3, game.screen_shake * 3) if game.screen_shake > 0 else 0
    shake_z = random.uniform(-game.screen_shake * 3, game.screen_shake * 3) if game.screen_shake > 0 else 0
    
    gluLookAt(eye_x + shake_x, eye_y, eye_z + shake_z,  # Camera position
              px, 100, pz + 20,      # Look ahead down the road
              0, 0, 1)               # Up vector


def draw_old_buildings():
    """Draw abandoned old building structures on both sides of the road"""
    scroll_offset = (game.player.distance * DRAW_SCALE) % 300
    
    for i in range(-2, 10):
        building_y = i * 300 - scroll_offset
        if building_y < -200 or building_y > 800:
            continue
        
        # LEFT SIDE - Abandoned building
        glPushMatrix()
        glTranslatef(-180, building_y, 0)
        
        # Building walls - weathered stone
        glColor3f(0.45, 0.4, 0.35)  # Weathered stone color
        glPushMatrix()
        glScalef(1.2, 1.3, 1.2)
        glutSolidCube(60)
        glPopMatrix()
        
        # Broken windows
        glColor3f(0.05, 0.05, 0.08)  # Dark empty windows
        for wx in [-18, 0, 18]:
            for wz in [15, 35]:
                glPushMatrix()
                glTranslatef(wx, 0, wz)
                glScalef(0.8, 0.6, 0.8)
                glutSolidCube(12)
                glPopMatrix()
        
        # Crumbling roof
        glColor3f(0.3, 0.28, 0.25)  # Dark weathered roof
        glPushMatrix()
        glTranslatef(0, 0, 45)
        glScalef(1.3, 1.4, 0.4)
        glutSolidCube(60)
        glPopMatrix()
        
        # Damage/cracks on building
        glColor3f(0.25, 0.22, 0.2)  # Darker cracks
        glBegin(GL_LINES)
        glVertex3f(-30, 0, 0)
        glVertex3f(-20, 20, 5)
        glVertex3f(0, -5, 10)
        glVertex3f(15, 25, 15)
        glVertex3f(25, 0, 5)
        glVertex3f(20, 30, 20)
        glEnd()
        
        glPopMatrix()
        
        # RIGHT SIDE - Another abandoned building
        glPushMatrix()
        glTranslatef(180, building_y, 0)
        
        # Building walls - different weathered shade
        glColor3f(0.4, 0.35, 0.3)  # Different stone color
        glPushMatrix()
        glScalef(1.1, 1.4, 1.1)
        glutSolidCube(60)
        glPopMatrix()
        
        # Broken windows with varied positions
        glColor3f(0.05, 0.05, 0.08)
        for wx in [-15, 10, 20]:
            for wz in [10, 30, 40]:
                glPushMatrix()
                glTranslatef(wx, 0, wz)
                glScalef(0.75, 0.7, 0.75)
                glutSolidCube(11)
                glPopMatrix()
        
        # Tilted/collapsed roof sections
        glColor3f(0.28, 0.26, 0.23)  # Darker broken roof
        glPushMatrix()
        glTranslatef(-10, 0, 42)
        glRotatef(15, 0, 1, 0)
        glScalef(1.2, 1.3, 0.5)
        glutSolidCube(55)
        glPopMatrix()
        
        glPopMatrix()


def draw_jungle_vines():
    """Draw trees and vegetation on both sides of the road"""
    scroll_offset = (game.player.distance * DRAW_SCALE) % 300
    random.seed(42)  # Fixed seed for consistent tree positions
    
    # Draw trees on both sides - many more for dense jungle
    for i in range(-2, 8):
        tree_y = i * 150 - scroll_offset
        if tree_y < -300 or tree_y > 900:
            continue
        
        # LEFT SIDE - Multiple trees at different depths
        for tree_num in range(3):
            tree_x = -150 - (tree_num * 80)
            tree_z_offset = tree_num * 20
            
            glPushMatrix()
            glTranslatef(tree_x, tree_y, tree_z_offset)
            
            # Tree trunk (brown cylinder)
            glColor3f(0.4, 0.25, 0.1)  # Brown trunk
            gluCylinder(gluNewQuadric(), 8, 6, 60, 8, 4)
            
            # Tree foliage (green sphere on top)
            glTranslatef(0, 0, 60)
            glColor3f(0.1, 0.5, 0.1)  # Dark green
            gluSphere(gluNewQuadric(), 35, 12, 12)
            
            # Second foliage layer
            glTranslatef(0, 0, -20)
            glColor3f(0.15, 0.55, 0.15)  # Lighter green
            gluSphere(gluNewQuadric(), 30, 10, 10)
            
            glPopMatrix()
        
        # RIGHT SIDE - Multiple trees at different depths
        for tree_num in range(3):
            tree_x = 150 + (tree_num * 80)
            tree_z_offset = tree_num * 20
            
            glPushMatrix()
            glTranslatef(tree_x, tree_y, tree_z_offset)
            
            # Tree trunk (brown cylinder)
            glColor3f(0.4, 0.25, 0.1)  # Brown trunk
            gluCylinder(gluNewQuadric(), 8, 6, 60, 8, 4)
            
            # Tree foliage (green sphere on top)
            glTranslatef(0, 0, 60)
            glColor3f(0.1, 0.5, 0.1)  # Dark green
            gluSphere(gluNewQuadric(), 35, 12, 12)
            
            # Second foliage layer
            glTranslatef(0, 0, -20)
            glColor3f(0.15, 0.55, 0.15)  # Lighter green
            gluSphere(gluNewQuadric(), 30, 10, 10)
            
            glPopMatrix()
    
    random.seed()  # Reset random seed


def draw_jungle_ground():
    """Draw jungle grass ground - fixed in world"""
    # Grass area on both sides of road
    glBegin(GL_QUADS)
    glColor3f(0.2, 0.45, 0.15)  # Green grass
    
    # Left grass
    glVertex3f(-300, -200, -2)
    glVertex3f(-100, -200, -2)
    glVertex3f(-100, 800, -2)
    glVertex3f(-300, 800, -2)
    
    # Right grass
    glVertex3f(100, -200, -2)
    glVertex3f(300, -200, -2)
    glVertex3f(300, 800, -2)
    glVertex3f(100, 800, -2)
    glEnd()


def draw_ui():
    """Draw game UI (HUD)"""
    # Save matrix states
    glMatrixMode(GL_PROJECTION)
    glPushMatrix()
    glLoadIdentity()
    gluOrtho2D(0, WINDOW_WIDTH, 0, WINDOW_HEIGHT)
    glMatrixMode(GL_MODELVIEW)
    glPushMatrix()
    glLoadIdentity()
    
    # Damage flash overlay
    if game.damage_flash > 0.5:
        glColor3f(1, 0, 0)
        glBegin(GL_QUADS)
        glVertex2f(0, 0)
        glVertex2f(WINDOW_WIDTH, 0)
        glVertex2f(WINDOW_WIDTH, WINDOW_HEIGHT)
        glVertex2f(0, WINDOW_HEIGHT)
        glEnd()
    
    glColor3f(1, 1, 1)
    glRasterPos2f(10, WINDOW_HEIGHT - 30)
    text = f"Distance: {int(game.player.distance)} m"
    for ch in text:
        glutBitmapCharacter(GLUT_BITMAP_HELVETICA_18, ord(ch))
    
    # Show lives with color based on danger
    if game.player.lives > 1:
        glColor3f(0, 1, 0)  # Green
    elif game.player.lives == 1:
        glColor3f(1, 1, 0)  # Yellow warning
    else:
        glColor3f(1, 0, 0)  # Red danger
    glRasterPos2f(10, WINDOW_HEIGHT - 60)
    text = f"Lives: {game.player.lives}"
    for ch in text:
        glutBitmapCharacter(GLUT_BITMAP_HELVETICA_18, ord(ch))
    
    glColor3f(1, 1, 0)
    glRasterPos2f(10, WINDOW_HEIGHT - 90)
    text = f"Coins: {game.player.coins}"
    for ch in text:
        glutBitmapCharacter(GLUT_BITMAP_HELVETICA_18, ord(ch))
    
    glColor3f(1, 1, 1)
    glRasterPos2f(10, WINDOW_HEIGHT - 120)
    text = f"Level: {game.level}"
    for ch in text:
        glutBitmapCharacter(GLUT_BITMAP_HELVETICA_18, ord(ch))
    
    # Speed indicator
    speed_multiplier = game.player.world_speed / 1.8
    glColor3f(0.5, 1, 1)
    glRasterPos2f(10, WINDOW_HEIGHT - 150)
    text = f"Speed: x{speed_multiplier:.1f}"
    for ch in text:
        glutBitmapCharacter(GLUT_BITMAP_HELVETICA_18, ord(ch))
    
    # Show night mode indicator
    if game.night_mode:
        glColor3f(0.5, 0.5, 1.0)  # Blue for night
        glRasterPos2f(10, WINDOW_HEIGHT - 180)
        text = "Night Mode: ON"
    else:
        glColor3f(1.0, 1.0, 0.5)  # Yellow for day
        glRasterPos2f(10, WINDOW_HEIGHT - 180)
        text = "Day Mode"
    for ch in text:
        glutBitmapCharacter(GLUT_BITMAP_HELVETICA_18, ord(ch))

    
    
    # Show monkey warning after 3 hits (only during gameplay)
    if game.obstacle_hits >= 3 and game.state not in [GAME_OVER, LEVEL_COMPLETE, GAME_WON]:
        glColor3f(1, 0.3, 0)  # Orange warning
        glRasterPos2f(WINDOW_WIDTH // 2 - 100, WINDOW_HEIGHT - 30)
        text = "MONKEYS CHASING!"
        for ch in text:
            glutBitmapCharacter(GLUT_BITMAP_HELVETICA_18, ord(ch))
    
    # Boss gorilla warning
    if game.boss.active:
        # Calculate distance to boss
        boss_distance = game.boss.pos.y - game.player.pos.y
        if boss_distance < 100:
            # Boss is close - red warning
            glColor3f(1, 0, 0)
            warning_text = "!!! GORILLA INCOMING !!!"
        else:
            # Boss is far - yellow warning
            glColor3f(1, 1, 0)
            warning_text = "Boss Gorilla Active"
        
        glRasterPos2f(WINDOW_WIDTH // 2 - 100, 50)
        for ch in warning_text:
            glutBitmapCharacter(GLUT_BITMAP_HELVETICA_18, ord(ch))
        
        # Boss distance indicator
        glColor3f(1, 0.5, 0)
        glRasterPos2f(WINDOW_WIDTH // 2 - 80, 25)
        dist_text = f"Distance: {int(-boss_distance)} m behind"
        for ch in dist_text:
            glutBitmapCharacter(GLUT_BITMAP_HELVETICA_12, ord(ch))
    
    # Show only the current level's collectible count
    hud_x = WINDOW_WIDTH - 200
    hud_y = WINDOW_HEIGHT - 30
    if game.level == 1:
        glRasterPos2f(hud_x, hud_y)
        text = f"Keys: {game.level_1_keys_collected}"
        for ch in text:
            glutBitmapCharacter(GLUT_BITMAP_HELVETICA_18, ord(ch))
    elif game.level == 2:
        glRasterPos2f(hud_x, hud_y)
        text = f"Boxes: {game.level_2_boxes_collected}"
        for ch in text:
            glutBitmapCharacter(GLUT_BITMAP_HELVETICA_18, ord(ch))
    elif game.level == 3:
        glRasterPos2f(hud_x, hud_y)
        text = f"Guns: {game.level_3_guns_collected}"
        for ch in text:
            glutBitmapCharacter(GLUT_BITMAP_HELVETICA_18, ord(ch))
    
    # Game state messages
    if game.state == GAME_OVER:
        glClearColor(1.0, 1.0, 1.0, 1.0)   # white background
        glClear(GL_COLOR_BUFFER_BIT | GL_DEPTH_BUFFER_BIT)
        glColor3f(1, 0, 0)
        glRasterPos2f(WINDOW_WIDTH // 2 - 100, WINDOW_HEIGHT // 2)
        text = "YOU DIED"
        for ch in text:
            glutBitmapCharacter(GLUT_BITMAP_HELVETICA_18, ord(ch))
        
        glColor3f(1, 0, 0)
        glRasterPos2f(WINDOW_WIDTH // 2 - 200, WINDOW_HEIGHT // 2 - 50)
        text = "Press R to restart"
        for ch in text:
            glutBitmapCharacter(GLUT_BITMAP_HELVETICA_18, ord(ch))
        

    elif game.state == LEVEL_COMPLETE:
        glColor3f(0, 1, 0)
        glRasterPos2f(WINDOW_WIDTH // 2 - 150, WINDOW_HEIGHT // 2)
        text = "LEVEL COMPLETE!"
        for ch in text:
            glutBitmapCharacter(GLUT_BITMAP_HELVETICA_18, ord(ch))
        
        glColor3f(1, 1, 1)
        glRasterPos2f(WINDOW_WIDTH // 2 - 150, WINDOW_HEIGHT // 2 - 50)
        text = "Press SPACE to continue"
        for ch in text:
            glutBitmapCharacter(GLUT_BITMAP_HELVETICA_18, ord(ch))
    elif game.state == GAME_WON:
        glClearColor(0.0, 0.6, 0.0, 1.0)   # Green victory background
        glClear(GL_COLOR_BUFFER_BIT | GL_DEPTH_BUFFER_BIT)
        
        # Victory Title
        glColor3f(1, 1, 0)
        glRasterPos2f(WINDOW_WIDTH // 2 - 150, WINDOW_HEIGHT - 100)
        text = "VICTORY! YOU DEFEATED THE GORILLA!"
        for ch in text:
            glutBitmapCharacter(GLUT_BITMAP_TIMES_ROMAN_24, ord(ch))
        
        # Decorative line
        glColor3f(1, 1, 1)
        glBegin(GL_LINES)
        glVertex2f(WINDOW_WIDTH // 2 - 200, WINDOW_HEIGHT - 120)
        glVertex2f(WINDOW_WIDTH // 2 + 200, WINDOW_HEIGHT - 120)
        glEnd()
        
        # Stats Display
        y_offset = WINDOW_HEIGHT - 200
        
        # Coins collected
        glColor3f(1, 1, 0)
        glRasterPos2f(WINDOW_WIDTH // 2 - 150, y_offset)
        text = f"Total Coins Collected: {game.player.coins}"
        for ch in text:
            glutBitmapCharacter(GLUT_BITMAP_HELVETICA_18, ord(ch))
        
        y_offset -= 50
        
        # Keys collected (Level 1)
        glColor3f(0.8, 0.8, 0.2)
        glRasterPos2f(WINDOW_WIDTH // 2 - 150, y_offset)
        text = f"Keys Found: {game.level_1_keys_collected}"
        for ch in text:
            glutBitmapCharacter(GLUT_BITMAP_HELVETICA_18, ord(ch))
        
        y_offset -= 40
        
        # Boxes collected (Level 2)
        glColor3f(0.6, 0.4, 0.2)
        glRasterPos2f(WINDOW_WIDTH // 2 - 150, y_offset)
        text = f"Treasure Boxes Opened: {game.level_2_boxes_collected}"
        for ch in text:
            glutBitmapCharacter(GLUT_BITMAP_HELVETICA_18, ord(ch))
        
        y_offset -= 40
        
        # Guns collected (Level 3)
        glColor3f(0.5, 0.5, 0.5)
        glRasterPos2f(WINDOW_WIDTH // 2 - 150, y_offset)
        text = f"Guns Collected: {game.level_3_guns_collected}"
        for ch in text:
            glutBitmapCharacter(GLUT_BITMAP_HELVETICA_18, ord(ch))
        
        y_offset -= 80
        
        # Total collectibles summary
        total_collectibles = game.level_1_keys_collected + game.level_2_boxes_collected + game.level_3_guns_collected
        glColor3f(1, 1, 1)
        glRasterPos2f(WINDOW_WIDTH // 2 - 150, y_offset)
        text = f"Total Collectibles: {total_collectibles}"
        for ch in text:
            glutBitmapCharacter(GLUT_BITMAP_HELVETICA_18, ord(ch))
        
        y_offset -= 60
        
        # Final message
        glColor3f(1, 1, 1)
        glRasterPos2f(WINDOW_WIDTH // 2 - 180, y_offset)
        text = "Press ESC to exit or R to restart"
        for ch in text:
            glutBitmapCharacter(GLUT_BITMAP_HELVETICA_18, ord(ch))
    
    # Restore matrices
    glPopMatrix()
    glMatrixMode(GL_PROJECTION)
    glPopMatrix()
    glMatrixMode(GL_MODELVIEW)




def draw_level_transition():
    """Draw a white blank screen with a centered 'Proceed to next level' button
    for the first two levels when game.state == LEVEL_COMPLETE."""
    # Disable depth test for 2D overlay
    glDisable(GL_DEPTH_TEST)
    
    # Full white background (use orthographic projection)
    glMatrixMode(GL_PROJECTION)
    glPushMatrix()
    glLoadIdentity()
    gluOrtho2D(0, WINDOW_WIDTH, 0, WINDOW_HEIGHT)
    glMatrixMode(GL_MODELVIEW)
    glPushMatrix()
    glLoadIdentity()

    # White background
    glColor3f(1.0, 1.0, 1.0)
    glBegin(GL_QUADS)
    glVertex2f(0, 0)
    glVertex2f(WINDOW_WIDTH, 0)
    glVertex2f(WINDOW_WIDTH, WINDOW_HEIGHT)
    glVertex2f(0, WINDOW_HEIGHT)
    glEnd()


    cx = WINDOW_WIDTH // 2
    cy = WINDOW_HEIGHT // 2
    label = "Proceed to next level"
    # Approximate width for larger bitmap font
    char_w = 14
    tx = int(cx - (len(label) * char_w) / 2)
    ty = int(cy - 12)

    # Ensure text appears on top of white background
    glColor3f(0.0, 0.0, 0.0)  # Black text on white background
    glRasterPos2f(tx, ty)
    for ch in label:
        glutBitmapCharacter(GLUT_BITMAP_TIMES_ROMAN_24, ord(ch))

    # Restore matrices
    glPopMatrix()
    glMatrixMode(GL_PROJECTION)
    glPopMatrix()
    glMatrixMode(GL_MODELVIEW)
    
    # Re-enable depth test
    glEnable(GL_DEPTH_TEST)

def draw_health_bars():
    """Draw health bars for both player and boss."""
    # Player Health Bar
    glPushMatrix()
    glTranslatef(20, WINDOW_HEIGHT - 30, 0)
    glColor3f(1, 0, 0)  # Red color for player health bar
    glBegin(GL_QUADS)
    glVertex2f(0, 0)
    glVertex2f(game.player.health * 20, 0)
    glVertex2f(game.player.health * 20, 10)
    glVertex2f(0, 10)
    glEnd()
    glPopMatrix()

    # Boss Health Bar
    glPushMatrix()
    glTranslatef(WINDOW_WIDTH - 150, WINDOW_HEIGHT - 30, 0)
    glColor3f(0, 1, 0)  # Green color for boss health bar
    glBegin(GL_QUADS)
    glVertex2f(0, 0)
    glVertex2f(game.boss.health * 20, 0)
    glVertex2f(game.boss.health * 20, 10)
    glVertex2f(0, 10)
    glEnd()
    glPopMatrix()


# ==================== INPUT HANDLERS ====================
def keyboardListener(key, x, y):
    """Handle keyboard input (adapted from 3D_OpenGL_Intro.py)"""
    global game
    
    # Level transition - press any key to continue
    if game.state == LEVEL_COMPLETE:
        game.next_level()
        return

    # If the final result screen is active, only accept restart (r) or exit (ESC)
    try:
        if final_fight_active and game.state in (GAME_OVER, GAME_WON):
            # debug print to help diagnose input mapping
            print(f"Final result screen key: {repr(key)}")
            if key == b'r':
                # restart
                game = GameState()
            elif key == b'\x1b':
                exit()
            return
    except Exception:
        pass
    
    if game.state == FINAL_FIGHT:
            global player_x, player_y, gun_angle


            speed = 10
            rot_speed = 5

            rad = gun_angle * 3.1416 / 180
            if game_over:
                if key == b'r':
                    restart_game()
                return
            # Move forward (relative to gun direction)
            if key == b'w':
                player_x += -speed * sin(rad)
                player_y +=  speed * cos(rad)

            # Move backward
            if key == b's':
                player_x -= -speed * sin(rad)
                player_y -=  speed * cos(rad)

            # Rotate left
            if key == b'a':
                gun_angle += rot_speed

            # Rotate right
            if key == b'd':
                gun_angle -= rot_speed
            limit = GRID_LENGTH - 50  

            player_x = max(-limit, min(limit, player_x))
            player_y = max(-limit, min(limit, player_y)) 
    
    if key == b'a':
        game.player.move_left()
    elif key == b'd':
        game.player.move_right()
    elif key == b' ':  
        game.player.jump()
    elif key == b'n':  # Toggle night/day mode
        game.night_mode = not game.night_mode
    elif key == b'r':  # Restart game
        game = GameState()
    elif key == b'\x1b':  # ESC to exit
        exit()


def specialKeyListener(key, x, y):
    """Handle special keys (arrow keys) (adapted from 3D_OpenGL_Intro.py)"""
    if game.state == SHOOTING_GALLERY:
        # In shooting gallery, use arrow keys to aim
        if key == GLUT_KEY_LEFT:
            game.camera_yaw -= 5
        elif key == GLUT_KEY_RIGHT:
            game.camera_yaw += 5
        elif key == GLUT_KEY_UP:
            game.camera_pitch = min(60, game.camera_pitch + 5)
        elif key == GLUT_KEY_DOWN:
            game.camera_pitch = max(-60, game.camera_pitch - 5)


    elif game.state==FINAL_FIGHT:
        global camera_pos, camera_angle

        cx, cy, cz = camera_pos

        # Camera height
        if key == GLUT_KEY_UP:
            if cz+10>=700:
                cz=700
            else:    
              cz += 10

        if key == GLUT_KEY_DOWN:
            if cz-10<=200:
                cz=200
            else:    
              cz -= 10

        # Camera rotation around arena
        if key == GLUT_KEY_LEFT:
            camera_angle += 3

        if key == GLUT_KEY_RIGHT:
            camera_angle -= 3

        # Recalculate camera position from angle
        cx = camera_radius * cos(camera_angle * 3.1416 / 180)
        cy = camera_radius * sin(camera_angle * 3.1416 / 180)

        camera_pos = (cx, cy, cz)
           
    else:
        # Normal gameplay controls
        if key == GLUT_KEY_LEFT:
            game.player.move_left()
        elif key == GLUT_KEY_RIGHT:
            game.player.move_right()
        elif key == GLUT_KEY_UP:
            game.player.jump()



def mouseListener(button, state, x, y):
    
    """Handle mouse input (adapted from 3D_OpenGL_Intro.py)"""

    if button == GLUT_LEFT_BUTTON and state == GLUT_DOWN:
        if game.state==FINAL_FIGHT:
            global bullets, player_x, player_y, gun_angle, first_person
            tip_offset = 60  # distance from player center to gun tip
            rad = gun_angle * 3.1416 / 180

            bx = player_x + -sin(rad) * tip_offset
            by = player_y +  cos(rad) * tip_offset

            bullets.append([bx, by, gun_angle])

        # Shooting in gallery
        if game.state == SHOOTING_GALLERY:
            # Muzzle flash effect
            game.muzzle_flash = 1.0
            
            # Fire bullet from player position
            start_pos = Vector3(0, 0, 40)
            
            # Calculate direction based on camera rotation
            yaw_rad = math.radians(game.camera_yaw)
            pitch_rad = math.radians(game.camera_pitch)
            
            dir_x = math.sin(yaw_rad) * math.cos(pitch_rad)
            dir_y = math.cos(yaw_rad) * math.cos(pitch_rad)
            dir_z = math.sin(pitch_rad)
            
            direction = Vector3(dir_x, dir_y, dir_z).normalize()
            
            bullet = Bullet(pos=start_pos, dir=direction, speed=15.0)
            game.player_bullets.append(bullet)
            return

        click_x = x
        click_y = WINDOW_HEIGHT - y

        cx = WINDOW_WIDTH // 2
        cy = WINDOW_HEIGHT // 2
        label = "Proceed to next level"
        # Approximate character width/height for the larger font used
        char_w = 14
        char_h = 30
        text_w = len(label) * char_w
        left = cx - text_w // 2
        right = cx + text_w // 2
        bottom = cy - char_h // 2
        top = cy + char_h // 2

        if game.state == LEVEL_COMPLETE and game.level < 3:
            if left <= click_x <= right and bottom <= click_y <= top:
                game.next_level()
                return
            return

        # Normal game click: jump
        game.player.jump()
    if button == GLUT_RIGHT_BUTTON and state == GLUT_DOWN:
        if game.state==FINAL_FIGHT:
          first_person = not first_person

# ==================== MAIN DISPLAY AND LOOP ====================
def idle():
    """Update game state (adapted from 3D_OpenGL_Intro.py)"""
    global game
    # Only run gorilla legacy update during final fight if the gorilla system is enabled
    global gorilla
    if game.state == FINAL_FIGHT:
        if gorilla:
            update_gorilla_attack()
    else:
        game.update()



    glutPostRedisplay()


def showScreen():
    """Main display function (adapted from 3D_OpenGL_Intro.py)"""
    glClear(GL_COLOR_BUFFER_BIT | GL_DEPTH_BUFFER_BIT)
    glLoadIdentity()
    glViewport(0, 0, WINDOW_WIDTH, WINDOW_HEIGHT)
    setup_camera()

    # If final fight finished, show result screen
    try:
        if final_fight_active and game.state in (GAME_WON, GAME_OVER):
            if game.state == GAME_WON:
                # Green victory background
                glClearColor(0.0, 0.6, 0.0, 1.0)
                glClear(GL_COLOR_BUFFER_BIT | GL_DEPTH_BUFFER_BIT)
                glLoadIdentity()
                
                # Switch to 2D orthographic projection
                glMatrixMode(GL_PROJECTION)
                glPushMatrix()
                glLoadIdentity()
                gluOrtho2D(0, WINDOW_WIDTH, 0, WINDOW_HEIGHT)
                glMatrixMode(GL_MODELVIEW)
                glPushMatrix()
                glLoadIdentity()
                
                # Victory Title
                glColor3f(1, 1, 0)
                glRasterPos2f(WINDOW_WIDTH // 2 - 200, WINDOW_HEIGHT - 100)
                text = "VICTORY! YOU DEFEATED THE GORILLA!"
                for ch in text:
                    glutBitmapCharacter(GLUT_BITMAP_TIMES_ROMAN_24, ord(ch))
                
                # Decorative line
                glColor3f(1, 1, 1)
                glBegin(GL_LINES)
                glVertex2f(WINDOW_WIDTH // 2 - 250, WINDOW_HEIGHT - 120)
                glVertex2f(WINDOW_WIDTH // 2 + 250, WINDOW_HEIGHT - 120)
                glEnd()
                
                # Stats Display
                y_offset = WINDOW_HEIGHT - 200
                
                # Coins collected
                glColor3f(1, 1, 0)
                glRasterPos2f(WINDOW_WIDTH // 2 - 150, y_offset)
                text = f"Total Coins Collected: {game.player.coins}"
                for ch in text:
                    glutBitmapCharacter(GLUT_BITMAP_HELVETICA_18, ord(ch))
                
                y_offset -= 50
                
                # Keys collected (Level 1)
                glColor3f(0.8, 0.8, 0.2)
                glRasterPos2f(WINDOW_WIDTH // 2 - 150, y_offset)
                text = f"Keys Found: {game.level_1_keys_collected}"
                for ch in text:
                    glutBitmapCharacter(GLUT_BITMAP_HELVETICA_18, ord(ch))
                
                y_offset -= 40
                
                # Boxes collected (Level 2)
                glColor3f(0.6, 0.4, 0.2)
                glRasterPos2f(WINDOW_WIDTH // 2 - 150, y_offset)
                text = f"Treasure Boxes Opened: {game.level_2_boxes_collected}"
                for ch in text:
                    glutBitmapCharacter(GLUT_BITMAP_HELVETICA_18, ord(ch))
                
                y_offset -= 40
                
                # Guns collected (Level 3)
                glColor3f(0.5, 0.5, 0.5)
                glRasterPos2f(WINDOW_WIDTH // 2 - 150, y_offset)
                text = f"Guns Collected: {game.level_3_guns_collected}"
                for ch in text:
                    glutBitmapCharacter(GLUT_BITMAP_HELVETICA_18, ord(ch))
                
                y_offset -= 80
                
                # Total collectibles summary
                total_collectibles = game.level_1_keys_collected + game.level_2_boxes_collected + game.level_3_guns_collected
                glColor3f(1, 1, 1)
                glRasterPos2f(WINDOW_WIDTH // 2 - 150, y_offset)
                text = f"Total Collectibles: {total_collectibles}"
                for ch in text:
                    glutBitmapCharacter(GLUT_BITMAP_HELVETICA_18, ord(ch))
                
                y_offset -= 60
                
                # Final message
                glColor3f(1, 1, 1)
                glRasterPos2f(WINDOW_WIDTH // 2 - 180, y_offset)
                text = "Press ESC to exit or R to restart"
                for ch in text:
                    glutBitmapCharacter(GLUT_BITMAP_HELVETICA_18, ord(ch))
                
                # Restore matrices
                glPopMatrix()
                glMatrixMode(GL_PROJECTION)
                glPopMatrix()
                glMatrixMode(GL_MODELVIEW)
            else:
                # Game Over screen for final fight - match victory layout but show loss
                glClearColor(0.4, 0.0, 0.0, 1.0)   # dark red background
                glClear(GL_COLOR_BUFFER_BIT | GL_DEPTH_BUFFER_BIT)
                glLoadIdentity()

                # Switch to 2D orthographic projection
                glMatrixMode(GL_PROJECTION)
                glPushMatrix()
                glLoadIdentity()
                gluOrtho2D(0, WINDOW_WIDTH, 0, WINDOW_HEIGHT)
                glMatrixMode(GL_MODELVIEW)
                glPushMatrix()
                glLoadIdentity()

                # Loss Title
                glColor3f(1, 1, 1)
                glRasterPos2f(WINDOW_WIDTH // 2 - 180, WINDOW_HEIGHT - 100)
                text = "You have lost the game"
                for ch in text:
                    glutBitmapCharacter(GLUT_BITMAP_TIMES_ROMAN_24, ord(ch))

                # Decorative line
                glColor3f(1, 1, 1)
                glBegin(GL_LINES)
                glVertex2f(WINDOW_WIDTH // 2 - 250, WINDOW_HEIGHT - 120)
                glVertex2f(WINDOW_WIDTH // 2 + 250, WINDOW_HEIGHT - 120)
                glEnd()

                # Stats Display (same as victory screen)
                y_offset = WINDOW_HEIGHT - 200

                glColor3f(1, 1, 0)
                glRasterPos2f(WINDOW_WIDTH // 2 - 150, y_offset)
                text = f"Total Coins Collected: {game.player.coins}"
                for ch in text:
                    glutBitmapCharacter(GLUT_BITMAP_HELVETICA_18, ord(ch))

                y_offset -= 50

                glColor3f(0.8, 0.8, 0.2)
                glRasterPos2f(WINDOW_WIDTH // 2 - 150, y_offset)
                text = f"Keys Found: {game.level_1_keys_collected}"
                for ch in text:
                    glutBitmapCharacter(GLUT_BITMAP_HELVETICA_18, ord(ch))

                y_offset -= 40

                glColor3f(0.6, 0.4, 0.2)
                glRasterPos2f(WINDOW_WIDTH // 2 - 150, y_offset)
                text = f"Treasure Boxes Opened: {game.level_2_boxes_collected}"
                for ch in text:
                    glutBitmapCharacter(GLUT_BITMAP_HELVETICA_18, ord(ch))

                y_offset -= 40

                glColor3f(0.5, 0.5, 0.5)
                glRasterPos2f(WINDOW_WIDTH // 2 - 150, y_offset)
                text = f"Guns Collected: {game.level_3_guns_collected}"
                for ch in text:
                    glutBitmapCharacter(GLUT_BITMAP_HELVETICA_18, ord(ch))

                y_offset -= 80

                total_collectibles = game.level_1_keys_collected + game.level_2_boxes_collected + game.level_3_guns_collected
                glColor3f(1, 1, 1)
                glRasterPos2f(WINDOW_WIDTH // 2 - 150, y_offset)
                text = f"Total Collectibles: {total_collectibles}"
                for ch in text:
                    glutBitmapCharacter(GLUT_BITMAP_HELVETICA_18, ord(ch))

                y_offset -= 60

                # Final message
                glColor3f(1, 1, 1)
                glRasterPos2f(WINDOW_WIDTH // 2 - 180, y_offset)
                text = "Press ESC to exit or R to restart"
                for ch in text:
                    glutBitmapCharacter(GLUT_BITMAP_HELVETICA_18, ord(ch))

                # Restore matrices
                glPopMatrix()
                glMatrixMode(GL_PROJECTION)
                glPopMatrix()
                glMatrixMode(GL_MODELVIEW)
            
            glutSwapBuffers()
            return
    except Exception:
        pass

    if game.state == LEVEL_COMPLETE and game.level < 3:
        draw_level_transition()
        glutSwapBuffers()
        return
    
    # Draw shooting gallery
    if game.state == SHOOTING_GALLERY:
        draw_shooting_gallery()
        draw_crosshair()
        draw_ui()
        glutSwapBuffers()
        return






    

    if game.state == FINAL_FIGHT :
        global GRID_LENGTH, no_box
        # Clear color and depth buffers
        glClear(GL_COLOR_BUFFER_BIT | GL_DEPTH_BUFFER_BIT)
        glLoadIdentity()  # Reset modelview matrix
        glViewport(0, 0, 1000, 800)  # Set viewport size

        setupCamera_final()  # Configure camera perspective

       


                # -------- FLOOR --------
        glBegin(GL_QUADS)
        glColor3f(0.85, 0.85, 0.85)  # Light ash floor

        glVertex3f(-GRID_LENGTH, -GRID_LENGTH, 0)
        glVertex3f(GRID_LENGTH, -GRID_LENGTH, 0)
        glVertex3f(GRID_LENGTH, GRID_LENGTH, 0)
        glVertex3f(-GRID_LENGTH, GRID_LENGTH, 0)

        glEnd()

        wall_height = 100

        glBegin(GL_QUADS)
        glColor3f(0.35, 0.35, 0.35)  # Dark ash walls

        # LEFT WALL
        glVertex3f(-GRID_LENGTH, -GRID_LENGTH, 0)
        glVertex3f(-GRID_LENGTH, GRID_LENGTH, 0)
        glVertex3f(-GRID_LENGTH, GRID_LENGTH, wall_height)
        glVertex3f(-GRID_LENGTH, -GRID_LENGTH, wall_height)

        # RIGHT WALL
        glVertex3f(GRID_LENGTH, -GRID_LENGTH, 0)
        glVertex3f(GRID_LENGTH, GRID_LENGTH, 0)
        glVertex3f(GRID_LENGTH, GRID_LENGTH, wall_height)
        glVertex3f(GRID_LENGTH, -GRID_LENGTH, wall_height)

        # BOTTOM WALL
        glVertex3f(-GRID_LENGTH, -GRID_LENGTH, 0)
        glVertex3f(GRID_LENGTH, -GRID_LENGTH, 0)
        glVertex3f(GRID_LENGTH, -GRID_LENGTH, wall_height)
        glVertex3f(-GRID_LENGTH, -GRID_LENGTH, wall_height)

        # TOP WALL
        glVertex3f(-GRID_LENGTH, GRID_LENGTH, 0)
        glVertex3f(GRID_LENGTH, GRID_LENGTH, 0)
        glVertex3f(GRID_LENGTH, GRID_LENGTH, wall_height)
        glVertex3f(-GRID_LENGTH, GRID_LENGTH, wall_height)

        glEnd()

        if no_box==False:
            box_init()
            no_box=True

        

        draw_box()
        draw_player_final()
        draw_bullets()
        draw_gorilla()
        update_thrown_boxes()
        # Draw health UI for final fight
        try:
            draw_text(20, WINDOW_HEIGHT - 30, f"Player Life: {p_life}")
            draw_text(WINDOW_WIDTH - 200, WINDOW_HEIGHT - 30, f"Gorilla Life: {gorilla_health}")
        except Exception:
            pass

        glutSwapBuffers()
        return
    
    # Draw sky and clouds first (background)
    draw_sky_and_clouds()

    # Draw jungle environment
    draw_jungle_ground()
    draw_jungle_vines()
    draw_old_buildings()

    # Draw game world
    draw_game_floor()
    draw_gate()
    draw_obstacles()
    draw_coins()
    draw_collectibles()
    draw_enemies()
    draw_boss_gorilla()  # Draw boss gorilla
    draw_player()
    draw_particles()

    # Draw rain on level 3
    draw_rain()

    # Draw UI on top
    draw_ui()
    
    glutSwapBuffers()


def main():
    """Initialize OpenGL and start game loop"""
    glutInit()
    glutInitDisplayMode(GLUT_DOUBLE | GLUT_RGB | GLUT_DEPTH)
    glutInitWindowSize(WINDOW_WIDTH, WINDOW_HEIGHT)
    glutInitWindowPosition(0, 0)
    window = glutCreateWindow(b"Temple Run - 3D")
    
    glClearColor(0.1, 0.1, 0.15, 1.0)
    glEnable(GL_DEPTH_TEST)
    
    glutDisplayFunc(showScreen)
    glutKeyboardFunc(keyboardListener)
    glutSpecialFunc(specialKeyListener)
    glutMouseFunc(mouseListener)
    glutIdleFunc(idle)
    
    glutMainLoop()


if __name__ == "__main__":
    main()


# def final_game():
#     """Render the simpler final arena (adapted from project.py) including gorilla boss."""
#     global GRID_LENGTH, no_box, gorilla, gorilla_x, gorilla_y

#     # Clear color and depth buffers
#     glClear(GL_COLOR_BUFFER_BIT | GL_DEPTH_BUFFER_BIT)
#     glLoadIdentity()  # Reset modelview matrix
#     glViewport(0, 0, 1000, 800)  # Set viewport size

#     # Ensure final-camera is configured
#     setupCamera_final()

#     # Draw simple arena floor
#     glBegin(GL_QUADS)
#     glColor3f(0.85, 0.85, 0.85)  # Light ash floor
#     glVertex3f(-GRID_LENGTH, -GRID_LENGTH, 0)
#     glVertex3f(GRID_LENGTH, -GRID_LENGTH, 0)
#     glVertex3f(GRID_LENGTH, GRID_LENGTH, 0)
#     glVertex3f(-GRID_LENGTH, GRID_LENGTH, 0)
#     glEnd()

#     wall_height = 100
#     glBegin(GL_QUADS)
#     glColor3f(0.35, 0.35, 0.35)  # Dark ash walls
#     # LEFT WALL
#     glVertex3f(-GRID_LENGTH, -GRID_LENGTH, 0)
#     glVertex3f(-GRID_LENGTH, GRID_LENGTH, 0)
#     glVertex3f(-GRID_LENGTH, GRID_LENGTH, wall_height)
#     glVertex3f(-GRID_LENGTH, -GRID_LENGTH, wall_height)
#     # RIGHT WALL
#     glVertex3f(GRID_LENGTH, -GRID_LENGTH, 0)
#     glVertex3f(GRID_LENGTH, GRID_LENGTH, 0)
#     glVertex3f(GRID_LENGTH, GRID_LENGTH, wall_height)
#     glVertex3f(GRID_LENGTH, -GRID_LENGTH, wall_height)
#     # BOTTOM WALL
#     glVertex3f(-GRID_LENGTH, -GRID_LENGTH, 0)
#     glVertex3f(GRID_LENGTH, -GRID_LENGTH, 0)
#     glVertex3f(GRID_LENGTH, -GRID_LENGTH, wall_height)
#     glVertex3f(-GRID_LENGTH, -GRID_LENGTH, wall_height)
#     # TOP WALL
#     glVertex3f(-GRID_LENGTH, GRID_LENGTH, 0)
#     glVertex3f(GRID_LENGTH, GRID_LENGTH, 0)
#     glVertex3f(GRID_LENGTH, GRID_LENGTH, wall_height)
#     glVertex3f(-GRID_LENGTH, GRID_LENGTH, wall_height)
#     glEnd()

#     # Prepare boxes once
#     if no_box == False:
#         box_init()
#         no_box = True

#     # Ensure gorilla is enabled in the final arena and positioned
#     gorilla = True
#     try:
#         gorilla_x = 0
#         gorilla_y = 500
#     except Exception:
#         pass

#     # Draw arena contents
#     draw_box()
#     draw_player_final()
#     draw_bullets()
#     draw_gorilla()
#     update_thrown_boxes()

#     glutSwapBuffers()