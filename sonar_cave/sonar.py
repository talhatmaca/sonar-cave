import tkinter as tk
import math
import random

WIDTH = 1080
HEIGHT = 760
HUD_H = 76
FPS = 60
TICK_MS = 1000 // FPS

BG_COLOR = "#020409"
HUD_BG = "#060b16"
PANEL_BG = "#0c1526"
PANEL_BORDER = "#1e3a5f"
HUD_TEXT = "#e6f8ff"
MUTED_TEXT = "#7998b8"

WALL_GLOW = "#00f0ff"
WALL_INNER = "#091822"
TRAP_GLOW = "#ff1e4d"
EXIT_GLOW = "#5dff7a"
ENERGY_GLOW = "#ffd426"
BOOST_GLOW = "#38bdf8"
DASH_GLOW = "#22d3ee"
EMP_GLOW = "#a855f7"
NOISE_GLOW = "#ff7b00"
ENEMY_GLOW = "#ff2a1a"
ENEMY_ANGRY_GLOW = "#ff0099"
BOSS_GLOW = "#ff004c"
BOSS_ANGRY_GLOW = "#c026d3"
PLAYER_CORE = "#f4fdff"

VISION_RANGE = 320
FOV_HALF_ANGLE = math.radians(52)
BOSS_TRIGGER_DIST = 420

BOOST_DURATION = 3.0
BOOST_MAX_FRAMES = int(FPS * BOOST_DURATION)
DASH_COOLDOWN_FRAMES = int(FPS * 2.5)
EMP_COOLDOWN_FRAMES = int(FPS * 5.5)
EMP_ENERGY_COST = 35.0
EMP_STUN_FRAMES = int(FPS * 1.0)


def lerp_hex(c1, c2, t):
    t = max(0.0, min(1.0, t))
    r1, g1, b1 = int(c1[1:3], 16), int(c1[3:5], 16), int(c1[5:7], 16)
    r2, g2, b2 = int(c2[1:3], 16), int(c2[3:5], 16), int(c2[5:7], 16)
    return f"#{int(r1 + (r2 - r1) * t):02x}{int(g1 + (g2 - g1) * t):02x}{int(b1 + (b2 - b1) * t):02x}"


def segment_intersects_rect(x1, y1, x2, y2, rx, ry, rw, rh):
    t0, t1 = 0.0, 1.0
    dx, dy = x2 - x1, y2 - y1
    for p, q in (
        (-dx, x1 - rx),
        (dx, rx + rw - x1),
        (-dy, y1 - ry),
        (dy, ry + rh - y1),
    ):
        if p == 0:
            if q < 0:
                return False
        else:
            r = q / p
            if p < 0:
                if r > t1:
                    return False
                if r > t0:
                    t0 = r
            else:
                if r < t0:
                    return False
                if r < t1:
                    t1 = r
    return t0 <= t1


class SonarWave:
    def __init__(self, x, y, max_radius=410, speed=11.5, tint="#00f0ff", is_emp=False):
        self.x = x
        self.y = y
        self.radius = 10
        self.max_radius = max_radius
        self.speed = speed
        self.tint = tint
        self.is_emp = is_emp
        self.alive = True

    def update(self):
        self.radius += self.speed
        if self.radius >= self.max_radius:
            self.alive = False

    def color(self):
        ratio = max(0.0, 1.0 - self.radius / self.max_radius)
        return lerp_hex(BG_COLOR, self.tint, ratio)


class EchoFlash:
    def __init__(self, x, y, color="#00f0ff", life=18):
        self.x = x
        self.y = y
        self.color = color
        self.life = life
        self.max_life = life
        self.r = 4.0

    def update(self):
        self.life -= 1
        self.r += 1.45

    @property
    def alive(self):
        return self.life > 0


class TrailGhost:
    def __init__(self, x, y, r, color, life=16):
        self.x, self.y, self.r = x, y, r
        self.color = color
        self.life = life
        self.max_life = life

    def update(self):
        self.life -= 1

    @property
    def alive(self):
        return self.life > 0


class Particle:
    def __init__(self, x, y, vx, vy, life, color, size=3):
        self.x = x
        self.y = y
        self.vx = vx
        self.vy = vy
        self.life = life
        self.max_life = life
        self.color = color
        self.size = size

    def update(self):
        self.x += self.vx
        self.y += self.vy
        self.vx *= 0.94
        self.vy *= 0.94
        self.life -= 1

    @property
    def alive(self):
        return self.life > 0


class Revealable:
    def __init__(self, reveal_time=95):
        self.reveal = 0.0
        self.reveal_time = reveal_time

    def trigger(self, strength=1.0):
        self.reveal = max(self.reveal, min(1.0, strength))

    def tick(self):
        if self.reveal > 0:
            self.reveal = max(0.0, self.reveal - (1.0 / self.reveal_time))

    def glow_color(self, base_hex):
        if self.reveal <= 0.02:
            return None
        return lerp_hex(BG_COLOR, base_hex, self.reveal ** 0.85)


class RectObj(Revealable):
    def __init__(self, x, y, w, h, kind="wall", vx=0, vy=0, bounds=None, reveal_time=95):
        super().__init__(reveal_time)
        self.x, self.y, self.w, self.h = x, y, w, h
        self.kind = kind
        self.vx, self.vy = vx, vy
        self.bounds = bounds
        self.seed = random.randint(0, 9999)

    def center(self):
        return self.x + self.w / 2, self.y + self.h / 2

    def update(self):
        self.tick()
        if self.kind == "moving_wall":
            self.x += self.vx
            self.y += self.vy
            if self.bounds:
                min_x, min_y, max_x, max_y = self.bounds
                if self.x < min_x or self.x + self.w > max_x:
                    self.vx *= -1
                if self.y < min_y or self.y + self.h > max_y:
                    self.vy *= -1

    def intersects_circle(self, cx, cy, r):
        nx = max(self.x, min(cx, self.x + self.w))
        ny = max(self.y, min(cy, self.y + self.h))
        return (cx - nx) ** 2 + (cy - ny) ** 2 <= r * r

    def hit_wave(self, wx, wy, wr, band=20):
        cx, cy = self.center()
        pts = [
            (self.x, self.y), (self.x + self.w, self.y),
            (self.x, self.y + self.h), (self.x + self.w, self.y + self.h),
            (cx, cy), (cx, self.y), (cx, self.y + self.h),
            (self.x, cy), (self.x + self.w, cy)
        ]
        return any(abs(math.hypot(px - wx, py - wy) - wr) <= band for px, py in pts)


class Crystal(Revealable):
    def __init__(self, x, y, r=11):
        super().__init__(110)
        self.x, self.y, self.r = x, y, r
        self.collected = False
        self.phase = random.uniform(0, math.tau)

    def hit_wave(self, wx, wy, wr, band=20):
        return abs(math.hypot(self.x - wx, self.y - wy) - wr) <= band + self.r


class StalkerMonster(Revealable):
    def __init__(self, x, y, target_x, target_y, speed=2.35, max_hp_time=1400, is_boss=False):
        super().__init__(125 if is_boss else 105)
        self.x, self.y = x, y
        self.is_boss = is_boss
        self.r = 34 if is_boss else 17
        self.speed = speed
        self.look_angle = math.atan2(target_y - y, target_x - x)
        self.target = (target_x, target_y)
        self.angry_timer = 0
        self.stun_timer = 0
        self.chase_timer = 240 if is_boss else 170
        self.life = 999999 if is_boss else max_hp_time
        self.phase = random.uniform(0, math.tau)

    @property
    def is_stunned(self):
        return (not self.is_boss) and self.stun_timer > 0

    @property
    def is_angry(self):
        return (not self.is_stunned) and self.angry_timer > 0

    def stun(self, frames):
        if self.is_boss:
            self.trigger(1.0)
            return
        self.stun_timer = max(self.stun_timer, frames)
        self.angry_timer = 0
        self.chase_timer = 0
        self.trigger(1.0)

    def has_line_of_sight(self, px, py, walls):
        if self.is_stunned:
            return False
        vision_r = VISION_RANGE * (1.35 if self.is_boss else 1.0)
        fov_half = FOV_HALF_ANGLE * (1.25 if self.is_boss else 1.0)
        dx, dy = px - self.x, py - self.y
        dist = math.hypot(dx, dy)
        if dist > vision_r:
            return False
        angle_to_player = math.atan2(dy, dx)
        diff = abs(math.atan2(math.sin(angle_to_player - self.look_angle),
                              math.cos(angle_to_player - self.look_angle)))
        if diff > fov_half and dist > (120 if self.is_boss else 75):
            return False
        for w in walls:
            if w.kind == "exit":
                continue
            if segment_intersects_rect(self.x, self.y, px, py, w.x, w.y, w.w, w.h):
                return False
        return True

    def hear(self, sx, sy, noise):
        if self.is_stunned:
            return
        self.target = (sx, sy)
        self.chase_timer = int(210 + noise * 1.6)
        self.trigger(0.95)

    def update(self, px, py, walls):
        self.tick()
        if self.stun_timer > 0:
            self.stun_timer -= 1
            self.phase += 0.55
            return

        self.phase += 0.28 if self.is_angry else 0.16
        if not self.is_boss:
            self.life -= 1

        can_see = self.has_line_of_sight(px, py, walls)
        if can_see:
            self.angry_timer = 55 if self.is_boss else 45
            self.target = (px, py)
            self.trigger(1.0)
        elif self.angry_timer > 0:
            self.angry_timer -= 1

        if self.is_angry:
            tx, ty = px, py
            spd = self.speed * (1.38 if self.is_boss else 1.48)
        elif self.chase_timer > 0:
            self.chase_timer -= 1
            tx, ty = self.target
            spd = self.speed * 1.05
        else:
            tx = self.x + math.cos(self.look_angle) * 110
            ty = self.y + math.sin(self.look_angle) * 110
            spd = self.speed * 0.68

        dx, dy = tx - self.x, ty - self.y
        d = math.hypot(dx, dy)
        if d > 1:
            desired_angle = math.atan2(dy, dx)
            turn_rate = 0.22 if self.is_angry else 0.08
            delta_a = math.atan2(math.sin(desired_angle - self.look_angle),
                                 math.cos(desired_angle - self.look_angle))
            self.look_angle += max(-turn_rate, min(turn_rate, delta_a))

            vx, vy = (dx / d) * spd, (dy / d) * spd
            old_x = self.x
            self.x += vx
            if any(w.intersects_circle(self.x, self.y, self.r) for w in walls):
                self.x = old_x
                perp = 1 if math.sin(self.phase) >= 0 else -1
                self.y += perp * spd * 0.92
                if not self.is_angry:
                    self.look_angle += 0.6

            old_y = self.y
            self.y += vy
            if any(w.intersects_circle(self.x, self.y, self.r) for w in walls):
                self.y = old_y
                perp = 1 if math.cos(self.phase) >= 0 else -1
                self.x += perp * spd * 0.92
                if not self.is_angry:
                    self.look_angle += 0.6

    def hit_wave(self, wx, wy, wr, band=24):
        return abs(math.hypot(self.x - wx, self.y - wy) - wr) <= band + self.r


class DarkSonarCave:
    def __init__(self, root):
        self.root = root
        self.root.title("SONAR CAVE // Brutal Sector 3")
        self.root.resizable(False, False)
        self.root.configure(bg=BG_COLOR)

        self.hud_canvas = tk.Canvas(
            root, width=WIDTH, height=HUD_H,
            bg=HUD_BG, highlightthickness=0
        )
        self.hud_canvas.pack(fill="x")

        self.canvas_h = HEIGHT - HUD_H
        self.canvas = tk.Canvas(
            root, width=WIDTH, height=self.canvas_h,
            bg=BG_COLOR, highlightthickness=0
        )
        self.canvas.pack()

        self.keys = set()
        self.ui_buttons = []
        self.root.bind("<KeyPress>", self.on_down)
        self.root.bind("<KeyRelease>", self.on_up)
        self.canvas.bind("<Button-1>", self.on_click)

        self.world_w = 1850
        self.world_h = 1250
        self.cam_x = 0.0
        self.cam_y = 0.0
        self.shake = 0.0
        self.tick_count = 0
        self.boss_alert_timer = 0
        self.emp_banner_timer = 0
        self.boosting_now = False
        self.dash_cooldown = 0
        self.emp_cooldown = 0
        self.invuln_frames = 0
        self.flashes = []
        self.trails = []

        self.level = 1
        self.max_level = 3
        self.state = "menu"
        self.death_reason = ""
        self.load_level(1)
        self.state = "menu"
        self.loop()

    def load_level(self, lvl):
        self.level = lvl
        self.state = "playing"
        self.death_reason = ""
        self.lives = 1
        self.energy = 100.0
        self.boost_left = BOOST_MAX_FRAMES
        self.boost_locked = False
        self.boosting_now = False
        self.dash_cooldown = 0
        self.emp_cooldown = 0
        self.invuln_frames = 0
        self.noise = 0.0
        self.cooldown = 0
        self.space_press_count = 0
        self.boss_spawned = False
        self.boss_alert_timer = 0
        self.emp_banner_timer = 0
        self.vx = 0.0
        self.vy = 0.0
        self.facing = 0.0
        self.monsters_spawned = 0
        self.waves = []
        self.flashes = []
        self.trails = []
        self.particles = []
        self.walls = []
        self.traps = []
        self.crystals = []
        self.monsters = []

        t = 28
        self.walls.extend([
            RectObj(0, 0, self.world_w, t),
            RectObj(0, self.world_h - t, self.world_w, t),
            RectObj(0, 0, t, self.world_h),
            RectObj(self.world_w - t, 0, t, self.world_h),
        ])

        if lvl == 1:
            self.px, self.py = 130, 140
            self.exit = RectObj(self.world_w - 170, self.world_h - 170, 74, 74, kind="exit", reveal_time=130)
            self.walls.extend([
                RectObj(280, 28, 34, 780),
                RectObj(560, 290, 34, 930),
                RectObj(860, 28, 34, 760),
                RectObj(1180, 340, 34, 880),
                RectObj(1480, 28, 34, 730),
                RectObj(594, 290, 170, 34),
                RectObj(1214, 720, 180, 34),
            ])
            self.traps.extend([
                RectObj(390, 420, 66, 66, kind="trap"),
                RectObj(680, 880, 72, 66, kind="trap"),
                RectObj(1010, 240, 68, 68, kind="trap"),
                RectObj(1310, 960, 70, 70, kind="trap"),
            ])
        elif lvl == 2:
            self.px, self.py = 130, self.world_h // 2
            self.exit = RectObj(self.world_w - 160, 150, 74, 74, kind="exit", reveal_time=130)
            self.walls.extend([
                RectObj(360, 28, 34, 460),
                RectObj(360, 730, 34, 490),
                RectObj(1040, 28, 34, 380),
                RectObj(1040, 810, 34, 410),
                RectObj(670, 240, 42, 220, kind="moving_wall", vy=3.2, bounds=(670, 50, 720, self.world_h - 50)),
                RectObj(1350, 420, 42, 230, kind="moving_wall", vy=-3.5, bounds=(1350, 50, 1400, self.world_h - 50)),
                RectObj(780, 600, 190, 38, kind="moving_wall", vx=3.0, bounds=(430, 600, 1020, 650)),
            ])
            self.traps.extend([
                RectObj(510, 300, 68, 68, kind="trap"),
                RectObj(510, 890, 68, 68, kind="trap"),
                RectObj(1170, 560, 72, 72, kind="trap"),
                RectObj(1540, 860, 70, 70, kind="trap"),
            ])
            self.crystals.extend([
                Crystal(480, self.world_h // 2),
                Crystal(860, 170),
                Crystal(860, self.world_h - 170),
                Crystal(1220, 210),
                Crystal(1620, 520),
            ])
        else:
            # LEVEL 3 — Brutal Mod
            self.px, self.py = 130, self.world_h - 140
            self.exit = RectObj(self.world_w - 150, 140, 74, 74, kind="exit", reveal_time=130)
            self.walls.extend([
                RectObj(340, 340, 360, 36),
                RectObj(340, 340, 36, 480),
                RectObj(664, 560, 36, 360),
                RectObj(930, 28, 36, 520),
                RectObj(930, 770, 36, 450),
                RectObj(1300, 390, 320, 36),
                RectObj(1300, 390, 36, 410),
                RectObj(1560, 28, 36, 230),
                RectObj(760, 190, 44, 210, kind="moving_wall", vy=4.1, bounds=(760, 50, 815, self.world_h - 60)),
                RectObj(1140, 640, 44, 220, kind="moving_wall", vy=-4.3, bounds=(1140, 50, 1195, self.world_h - 60)),
            ])
            self.traps.extend([
                RectObj(390, 960, 72, 72, kind="trap"),
                RectObj(520, 520, 72, 72, kind="trap"),
                RectObj(810, 640, 72, 72, kind="trap"),
                RectObj(1100, 240, 72, 72, kind="trap"),
                RectObj(1100, 940, 72, 72, kind="trap"),
                RectObj(1480, 620, 72, 72, kind="trap"),
                RectObj(1650, 310, 72, 72, kind="trap"),
            ])
            self.crystals.extend([
                Crystal(220, 220),
                Crystal(720, 980),
                Crystal(1560, 990),
            ])

        m0 = StalkerMonster(self.world_w - 420, 260, self.px, self.py, speed=2.25 if lvl < 3 else 2.95, is_boss=False)
        self.monsters.append(m0)
        if lvl == 3:
            m1 = StalkerMonster(760, 920, self.px, self.py, speed=2.9, is_boss=False)
            self.monsters.append(m1)

        self.cam_x = max(0.0, min(self.world_w - WIDTH, self.px - WIDTH / 2))
        self.cam_y = max(0.0, min(self.world_h - self.canvas_h, self.py - self.canvas_h / 2))

    def on_click(self, e):
        for x1, y1, x2, y2, action in self.ui_buttons:
            if x1 <= e.x <= x2 and y1 <= e.y <= y2:
                action()
                return

    def on_down(self, e):
        k = e.keysym.lower()
        self.keys.add(k)
        if k == "r":
            self.load_level(1 if self.state == "win" else self.level)
        elif k in ("p", "escape"):
            if self.state == "playing":
                self.state = "paused"
            elif self.state == "paused":
                self.state = "playing"
        elif k == "space":
            if self.state == "menu":
                self.load_level(1)
            elif self.state == "playing":
                self.emit_sonar()
        elif k == "e" and self.state == "playing":
            self.trigger_dash()
        elif k == "q" and self.state == "playing":
            self.emit_emp()

    def on_up(self, e):
        self.keys.discard(e.keysym.lower())

    def emit_emp(self):
        if self.emp_cooldown > 0 or self.energy < EMP_ENERGY_COST:
            return
        self.energy = max(0.0, self.energy - EMP_ENERGY_COST)
        self.emp_cooldown = EMP_COOLDOWN_FRAMES
        self.emp_banner_timer = 60
        self.shake = max(self.shake, 9.5)

        self.waves.append(SonarWave(self.px, self.py, max_radius=460, speed=15.0, tint=EMP_GLOW, is_emp=True))
        self.waves.append(SonarWave(self.px, self.py, max_radius=310, speed=11.0, tint="#e879f9", is_emp=True))
        self.spawn_burst(self.px, self.py, EMP_GLOW, count=24, speed=6.2)

        hit_any = False
        for m in self.monsters:
            if math.hypot(m.x - self.px, m.y - self.py) <= 470:
                if not m.is_boss:
                    m.stun(EMP_STUN_FRAMES)
                    self.spawn_burst(m.x, m.y, "#e879f9", count=18, speed=5.0)
                    hit_any = True
                else:
                    m.trigger(1.0)
        if hit_any:
            self.flashes.append(EchoFlash(self.px, self.py, EMP_GLOW, life=24))

    def trigger_dash(self):
        if self.dash_cooldown > 0:
            return
        dx, dy = math.cos(self.facing), math.sin(self.facing)
        for _ in range(11):
            nx = self.px + dx * 10.5
            if not any(w.intersects_circle(nx, self.py, 12) for w in self.walls):
                self.px = nx
            ny = self.py + dy * 10.5
            if not any(w.intersects_circle(self.px, ny, 12) for w in self.walls):
                self.py = ny
            self.trails.append(TrailGhost(self.px, self.py, 11, DASH_GLOW, life=14))

        self.dash_cooldown = DASH_COOLDOWN_FRAMES
        self.invuln_frames = 16
        self.shake = max(self.shake, 5.5)
        self.spawn_burst(self.px, self.py, DASH_GLOW, count=16, speed=5.2)

    def spawn_burst(self, x, y, color, count=14, speed=4.2):
        for _ in range(count):
            ang = random.uniform(0, math.tau)
            spd = random.uniform(0.8, speed)
            self.particles.append(Particle(
                x, y, math.cos(ang) * spd, math.sin(ang) * spd,
                random.randint(14, 28), color, random.uniform(2.2, 4.8)
            ))

    def find_spawn_spot(self):
        for _ in range(30):
            angle = random.uniform(0, math.tau)
            dist = random.uniform(430, 740)
            sx = max(70, min(self.world_w - 70, self.px + math.cos(angle) * dist))
            sy = max(70, min(self.world_h - 70, self.py + math.sin(angle) * dist))
            if not any(w.intersects_circle(sx, sy, 22) for w in self.walls):
                return sx, sy
        return max(70, min(self.world_w - 70, self.px + 450)), max(70, min(self.world_h - 70, self.py))

    def spawn_monster(self, count=1):
        base_speed = 2.35 + (self.level - 1) * 0.45 + min(1.2, self.monsters_spawned * 0.09)
        for _ in range(count):
            if len(self.monsters) >= (18 if self.level == 3 else 14):
                self.monsters.pop(0)
            sx, sy = self.find_spawn_spot()
            m = StalkerMonster(sx, sy, self.px, self.py, speed=base_speed, is_boss=False)
            m.trigger(0.85)
            self.monsters.append(m)
            self.monsters_spawned += 1
            self.spawn_burst(sx, sy, ENEMY_GLOW, count=12, speed=3.5)

    def spawn_exit_boss(self):
        ex, ey = self.exit.center()
        ang = math.atan2(self.py - ey, self.px - ex)
        bx = max(90, min(self.world_w - 90, ex + math.cos(ang) * 95))
        by = max(90, min(self.world_h - 90, ey + math.sin(ang) * 95))
        boss_speed = 2.55 + (self.level - 1) * 0.48
        boss = StalkerMonster(bx, by, self.px, self.py, speed=boss_speed, is_boss=True)
        boss.trigger(1.0)
        self.monsters.append(boss)
        self.boss_spawned = True
        self.boss_alert_timer = 165
        self.shake = 14.0
        self.waves.append(SonarWave(bx, by, max_radius=540, speed=13.0, tint=BOSS_GLOW))
        self.spawn_burst(bx, by, BOSS_ANGRY_GLOW, count=36, speed=7.0)

    def emit_sonar(self, free=False, radius=420):
        if self.cooldown > 0:
            return
        if not free and self.energy < 6:
            return
        if not free:
            self.energy = max(0.0, self.energy - 6.0)
            self.noise = min(100.0, self.noise + (42.0 if self.level == 3 else 32.0))
            self.space_press_count += 1
            if self.space_press_count >= (1 if self.level == 3 else 2):
                spawn_count = 2 if (self.level == 3 and self.noise >= 65) else 1
                self.spawn_monster(count=spawn_count)
                self.shake = max(self.shake, 4.0)

        self.cooldown = 14
        self.waves.append(SonarWave(self.px, self.py, max_radius=radius, speed=12.5, tint=WALL_GLOW))
        self.waves.append(SonarWave(self.px, self.py, max_radius=int(radius * 0.68), speed=9.5, tint="#8bfaff"))
        self.spawn_burst(self.px, self.py, WALL_GLOW, count=9, speed=2.8)

        for m in self.monsters:
            m.hear(self.px, self.py, self.noise)

    def update_player(self):
        ix = int("d" in self.keys or "right" in self.keys) - int("a" in self.keys or "left" in self.keys)
        iy = int("s" in self.keys or "down" in self.keys) - int("w" in self.keys or "up" in self.keys)
        shift_held = ("shift_l" in self.keys or "shift_r" in self.keys)

        if not shift_held:
            self.boost_locked = False

        boosting = shift_held and (not self.boost_locked) and self.boost_left > 0 and (ix or iy)
        self.boosting_now = boosting
        if boosting:
            self.boost_left = max(0, self.boost_left - 1)
            if self.boost_left == 0:
                self.boost_locked = True
            target_speed = 7.4
            self.noise = min(100.0, self.noise + 0.4)
        else:
            target_speed = 4.5
            if not shift_held:
                self.boost_left = min(BOOST_MAX_FRAMES, self.boost_left + 0.45)

        if ix or iy:
            n = math.hypot(ix, iy)
            tx, ty = (ix / n) * target_speed, (iy / n) * target_speed
            self.facing = math.atan2(iy, ix)
        else:
            tx, ty = 0.0, 0.0

        accel = 0.28 if (ix or iy) else 0.20
        self.vx += (tx - self.vx) * accel
        self.vy += (ty - self.vy) * accel

        r = 12
        old_x = self.px
        self.px += self.vx
        for w in self.walls:
            if w.intersects_circle(self.px, self.py, r):
                self.px = old_x
                self.vx = 0
                w.trigger(0.35)
                break

        old_y = self.py
        self.py += self.vy
        for w in self.walls:
            if w.intersects_circle(self.px, self.py, r):
                self.py = old_y
                self.vy = 0
                w.trigger(0.35)
                break

        speed_now = math.hypot(self.vx, self.vy)
        if speed_now > 1.8 and self.tick_count % (2 if boosting else 6) == 0:
            col = "#7bf8ff" if boosting else "#193a4a"
            if boosting:
                self.trails.append(TrailGhost(self.px, self.py, 10, BOOST_GLOW, life=12))
            self.particles.append(Particle(
                self.px - math.cos(self.facing) * 12,
                self.py - math.sin(self.facing) * 12,
                random.uniform(-0.8, 0.8), random.uniform(-0.8, 0.8),
                14, col, 3.0 if boosting else 2.0
            ))

    def die(self, reason):
        if self.state != "playing":
            return
        self.lives = 0
        self.death_reason = reason
        self.state = "gameover"
        self.shake = 18.0
        self.spawn_burst(self.px, self.py, TRAP_GLOW, count=36, speed=7.5)

    def update(self):
        self.tick_count += 1
        if self.state != "playing":
            return

        if self.cooldown > 0:
            self.cooldown -= 1
        if self.dash_cooldown > 0:
            self.dash_cooldown -= 1
        if self.emp_cooldown > 0:
            self.emp_cooldown -= 1
        if self.invuln_frames > 0:
            self.invuln_frames -= 1
        if self.boss_alert_timer > 0:
            self.boss_alert_timer -= 1
        if self.emp_banner_timer > 0:
            self.emp_banner_timer -= 1
        self.shake *= 0.85
        self.noise = max(0.0, self.noise - 0.38)
        self.energy = min(100.0, self.energy + 0.09)

        self.update_player()

        ex, ey = self.exit.center()
        boss_dist = 560 if self.level == 3 else BOSS_TRIGGER_DIST
        if not self.boss_spawned and math.hypot(self.px - ex, self.py - ey) <= boss_dist:
            self.spawn_exit_boss()

        for wave in self.waves:
            wave.update()
            for obj in self.walls + self.traps + [self.exit]:
                if obj.hit_wave(wave.x, wave.y, wave.radius):
                    if obj.reveal < 0.25:
                        cx, cy = obj.center() if hasattr(obj, "center") else (self.px, self.py)
                        tint = EXIT_GLOW if obj.kind == "exit" else (TRAP_GLOW if obj.kind == "trap" else WALL_GLOW)
                        self.flashes.append(EchoFlash(cx, cy, tint, life=16))
                    obj.trigger(1.0)
            for c in self.crystals:
                if not c.collected and c.hit_wave(wave.x, wave.y, wave.radius):
                    c.trigger(1.0)
            for m in self.monsters:
                if m.hit_wave(wave.x, wave.y, wave.radius):
                    m.trigger(1.0)
                    if wave.is_emp:
                        if not m.is_boss:
                            m.stun(EMP_STUN_FRAMES)
                    elif not m.is_stunned:
                        m.target = (self.px, self.py)
                        m.chase_timer = max(m.chase_timer, 150)
        self.waves = [w for w in self.waves if w.alive]

        for fl in self.flashes:
            fl.update()
        self.flashes = [fl for fl in self.flashes if fl.alive]

        for tr in self.trails:
            tr.update()
        self.trails = [tr for tr in self.trails if tr.alive]

        for p in self.particles:
            p.update()
        self.particles = [p for p in self.particles if p.alive]

        for w in self.walls:
            w.update()
            if w.kind == "moving_wall" and w.intersects_circle(self.px, self.py, 12):
                self.die("Hareketli duvara ezildin")
                return

        for t in self.traps:
            t.tick()
            if t.intersects_circle(self.px, self.py, 12):
                t.trigger(1.0)
                self.die("Testereli tuzağa bastın")
                return

        for c in self.crystals:
            c.tick()
            c.phase += 0.08
            if not c.collected and math.hypot(self.px - c.x, self.py - c.y) <= 12 + c.r:
                c.collected = True
                self.energy = min(100.0, self.energy + 35.0)
                self.boost_left = BOOST_MAX_FRAMES
                self.boost_locked = False
                self.spawn_burst(c.x, c.y, ENERGY_GLOW, count=18, speed=4.8)

        alive_monsters = []
        for m in self.monsters:
            m.update(self.px, self.py, self.walls)
            if math.hypot(self.px - m.x, self.py - m.y) <= 12 + m.r:
                m.trigger(1.0)
                if self.invuln_frames > 0 or m.is_stunned:
                    alive_monsters.append(m)
                    continue
                if m.is_boss:
                    self.die("Bölüm sonu canavarına yakalandın")
                else:
                    self.die("Sinirli canavara yakalandın" if m.is_angry else "Canavara yakalandın")
                return
            if m.life > 0:
                alive_monsters.append(m)
        self.monsters = alive_monsters

        self.exit.tick()
        if self.exit.intersects_circle(self.px, self.py, 12):
            if self.level < self.max_level:
                self.load_level(self.level + 1)
            else:
                self.state = "win"

        target_x = max(0.0, min(self.world_w - WIDTH, self.px - WIDTH / 2))
        target_y = max(0.0, min(self.world_h - self.canvas_h, self.py - self.canvas_h / 2))
        self.cam_x += (target_x - self.cam_x) * 0.13
        self.cam_y += (target_y - self.cam_y) * 0.13

    def draw_bar(self, canvas, x, y, w, h, ratio, fill_color, label, value_text):
        ratio = max(0.0, min(1.0, ratio))
        canvas.create_text(x, y - 3, text=label, fill=MUTED_TEXT, font=("Segoe UI", 8, "bold"), anchor="sw")
        canvas.create_text(x + w, y - 3, text=value_text, fill=HUD_TEXT, font=("Segoe UI", 8, "bold"), anchor="se")
        canvas.create_rectangle(x, y, x + w, y + h, fill="#0f1b2e", outline="#27476e", width=1)
        if ratio > 0:
            canvas.create_rectangle(x + 1, y + 1, x + 1 + (w - 2) * ratio, y + h - 1,
                                    fill=fill_color, outline="")

    def draw_hud(self, any_angry, boss_alive):
        h = self.hud_canvas
        h.delete("all")
        h.create_line(0, HUD_H - 1, WIDTH, HUD_H - 1, fill=PANEL_BORDER, width=2)

        h.create_rectangle(10, 13, 114, 63, fill=PANEL_BG, outline=WALL_GLOW, width=1.5)
        h.create_text(62, 28, text="SEKTÖR", fill=MUTED_TEXT, font=("Segoe UI", 8, "bold"))
        h.create_text(62, 49, text=f"LVL {self.level}/{self.max_level}", fill=WALL_GLOW, font=("Segoe UI", 10, "bold"))

        st_color = ENEMY_ANGRY_GLOW if any_angry else EXIT_GLOW
        st_text = "SİNİRLİ" if any_angry else "GİZLİ"
        h.create_rectangle(122, 13, 206, 63, fill=PANEL_BG, outline=st_color, width=1.5)
        h.create_text(164, 28, text="DURUM", fill=MUTED_TEXT, font=("Segoe UI", 8, "bold"))
        h.create_text(164, 49, text=st_text, fill=st_color, font=("Segoe UI", 10, "bold"))

        boss_col = BOSS_ANGRY_GLOW if boss_alive else (EXIT_GLOW if self.boss_spawned else MUTED_TEXT)
        boss_txt = "AKTİF" if boss_alive else ("GEÇİLDİ" if self.boss_spawned else "BEKLİYOR")
        h.create_rectangle(214, 13, 344, 63, fill=PANEL_BG, outline=PANEL_BORDER, width=1.2)
        h.create_text(224, 29, text=f"AVCI: {len(self.monsters)}", fill=ENEMY_GLOW, font=("Segoe UI", 9, "bold"), anchor="w")
        h.create_text(224, 49, text=f"BOSS: {boss_txt}", fill=boss_col, font=("Segoe UI", 9, "bold"), anchor="w")

        boost_sec = self.boost_left / FPS
        dash_ratio = 1.0 - (self.dash_cooldown / DASH_COOLDOWN_FRAMES)
        dash_txt = "HAZIR" if self.dash_cooldown == 0 else f"{self.dash_cooldown / FPS:.1f}s"

        emp_ready = self.emp_cooldown == 0 and self.energy >= EMP_ENERGY_COST
        emp_ratio = 1.0 - (self.emp_cooldown / EMP_COOLDOWN_FRAMES)
        emp_txt = "HAZIR" if emp_ready else (f"{self.emp_cooldown / FPS:.1f}s" if self.emp_cooldown > 0 else "35 EN")

        self.draw_bar(h, 356, 36, 102, 14, self.energy / 100.0, ENERGY_GLOW, "ENERJİ", f"{int(self.energy)}%")
        self.draw_bar(h, 466, 36, 102, 14, self.boost_left / BOOST_MAX_FRAMES, BOOST_GLOW, "3S HIZ", f"{boost_sec:.1f}s")
        self.draw_bar(h, 576, 36, 94, 14, dash_ratio, DASH_GLOW, "ATIL [E]", dash_txt)
        self.draw_bar(h, 678, 36, 94, 14, emp_ratio, EMP_GLOW, "EMP [Q]", emp_txt)
        self.draw_bar(h, 780, 36, 86, 14, self.noise / 100.0, NOISE_GLOW, "GÜRÜLTÜ", f"{int(self.noise)}%")

        h.create_rectangle(876, 13, WIDTH - 10, 63, fill=PANEL_BG, outline=PANEL_BORDER, width=1.2)
        h.create_text(973, 29, text="SPACE: Sonar  Q: EMP", fill=HUD_TEXT, font=("Segoe UI", 8, "bold"))
        h.create_text(973, 49, text="E: Atıl  SHIFT: Hız  P: Dur", fill=MUTED_TEXT, font=("Segoe UI", 8))

    def draw_minimap(self, c, boss_alive):
        mw, mh = 176, 118
        mx0, my0 = WIDTH - mw - 18, 16
        c.create_rectangle(mx0, my0, mx0 + mw, my0 + mh, fill="#050b16", outline="#25486e", width=1.6)
        c.create_line(mx0, my0 + 20, mx0 + mw, my0 + 20, fill="#132942", width=1)
        c.create_text(mx0 + 10, my0 + 10, text="TACTICAL RADAR", fill="#7cc6e8", font=("Segoe UI", 8, "bold"), anchor="w")

        sweep_y = my0 + 22 + ((self.tick_count * 1.4) % (mh - 24))
        c.create_line(mx0 + 2, sweep_y, mx0 + mw - 2, sweep_y, fill="#0e3a52", width=1)

        def to_map(x, y):
            return mx0 + 4 + (x / self.world_w) * (mw - 8), my0 + 24 + (y / self.world_h) * (mh - 28)

        ex, ey = to_map(*self.exit.center())
        c.create_rectangle(ex - 4, ey - 4, ex + 4, ey + 4, fill=EXIT_GLOW, outline="#d9ffe0", width=1)

        for m in self.monsters:
            mmx, mmy = to_map(m.x, m.y)
            if m.is_stunned:
                col = EMP_GLOW
            elif m.is_boss:
                col = BOSS_ANGRY_GLOW if m.is_angry else BOSS_GLOW
            else:
                col = ENEMY_ANGRY_GLOW if m.is_angry else ENEMY_GLOW
            if m.is_boss:
                c.create_oval(mmx - 6, mmy - 6, mmx + 6, mmy + 6, fill=col, outline="#ffffff", width=1.2)
            elif m.reveal > 0.1 or m.is_angry or m.is_stunned:
                c.create_oval(mmx - 3, mmy - 3, mmx + 3, mmy + 3, fill=col, outline="")

        pmx, pmy = to_map(self.px, self.py)
        c.create_oval(pmx - 4, pmy - 4, pmx + 4, pmy + 4, fill=PLAYER_CORE, outline=WALL_GLOW, width=1.4)

        ly = my0 + mh + 14
        c.create_rectangle(mx0, ly - 8, mx0 + mw, ly + 8, fill="#060d1a", outline="#162d47", width=1)
        c.create_oval(mx0 + 10, ly - 3, mx0 + 16, ly + 3, fill=PLAYER_CORE, outline="")
        c.create_text(mx0 + 20, ly, text="Sen", fill=HUD_TEXT, font=("Segoe UI", 7), anchor="w")
        c.create_oval(mx0 + 58, ly - 3, mx0 + 64, ly + 3, fill=ENEMY_GLOW, outline="")
        c.create_text(mx0 + 68, ly, text="Avcı", fill=HUD_TEXT, font=("Segoe UI", 7), anchor="w")
        c.create_rectangle(mx0 + 108, ly - 3, mx0 + 114, ly + 3, fill=EXIT_GLOW, outline="")
        c.create_text(mx0 + 118, ly, text="Çıkış", fill=HUD_TEXT, font=("Segoe UI", 7), anchor="w")

    def draw_cave_grid(self, c, ox, oy):
        step = 120
        start_x = int(ox // step) * step
        start_y = int(oy // step) * step
        for gx in range(start_x, int(ox + WIDTH) + step, step):
            sx = gx - ox
            c.create_line(sx, 0, sx, self.canvas_h, fill="#050c17", width=1)
        for gy in range(start_y, int(oy + self.canvas_h) + step, step):
            sy = gy - oy
            c.create_line(0, sy, WIDTH, sy, fill="#050c17", width=1)

        if not self.waves:
            return
        for gx in range(start_x, int(ox + WIDTH) + step, step):
            for gy in range(start_y, int(oy + self.canvas_h) + step, step):
                near = max(
                    (max(0.0, 1.0 - abs(math.hypot(gx - w.x, gy - w.y) - w.radius) / 75.0)
                     for w in self.waves),
                    default=0.0
                )
                if near > 0.15:
                    col = lerp_hex(BG_COLOR, "#144666", near * 0.9)
                    sx, sy = gx - ox, gy - oy
                    c.create_line(sx - 4, sy, sx + 4, sy, fill=col, width=1)
                    c.create_line(sx, sy - 4, sx, sy + 4, fill=col, width=1)

    def draw_vision_cone(self, c, mx, my, look_angle, fov_half, cone_len, angry, stunned, is_boss):
        edge_col = EMP_GLOW if stunned else ("#ff2ec4" if angry else ("#9d174d" if is_boss else "#7c2d12"))
        ray_col = "#c084fc" if stunned else ("#ff66d9" if angry else ("#6b1633" if is_boss else "#4a1b12"))

        pts = []
        segs = 18
        for s in range(segs + 1):
            ang = (look_angle - fov_half) + (2 * fov_half * s / segs)
            pts.extend([mx + math.cos(ang) * cone_len, my + math.sin(ang) * cone_len])
        for i in range(0, len(pts) - 2, 2):
            c.create_line(pts[i], pts[i + 1], pts[i + 2], pts[i + 3], fill=edge_col, width=1.6 if angry else 1.1)

        a_left = look_angle - fov_half
        a_right = look_angle + fov_half
        c.create_line(mx, my, mx + math.cos(a_left) * cone_len, my + math.sin(a_left) * cone_len,
                      fill=edge_col, width=1.6 if angry else 1.2)
        c.create_line(mx, my, mx + math.cos(a_right) * cone_len, my + math.sin(a_right) * cone_len,
                      fill=edge_col, width=1.6 if angry else 1.2)

        for frac in (0.35, 0.7):
            r_sub = cone_len * frac
            sub_pts = []
            for s in range(0, segs + 1, 2):
                ang = (look_angle - fov_half) + (2 * fov_half * s / segs)
                sub_pts.extend([mx + math.cos(ang) * r_sub, my + math.sin(ang) * r_sub])
            for i in range(0, len(sub_pts) - 2, 2):
                c.create_line(sub_pts[i], sub_pts[i + 1], sub_pts[i + 2], sub_pts[i + 3], fill=ray_col, width=1)

    def draw_alarm_frame(self, c, color):
        w, h = WIDTH, self.canvas_h
        pulse = 0.55 + 0.45 * math.sin(self.tick_count * 0.18)
        outer = lerp_hex(BG_COLOR, color, pulse)
        c.create_rectangle(2, 2, w - 2, h - 2, outline=outer, width=2)

        b = 28
        corners = [
            (6, 6, 1, 1),
            (w - 6, 6, -1, 1),
            (6, h - 6, 1, -1),
            (w - 6, h - 6, -1, -1),
        ]
        for x, y, dx, dy in corners:
            c.create_line(x, y, x + dx * b, y, fill=color, width=4)
            c.create_line(x, y, x, y + dy * b, fill=color, width=4)

    def draw_wall_modern(self, c, w, ox, oy, col):
        x1, y1, x2, y2 = w.x - ox, w.y - oy, w.x + w.w - ox, w.y + w.h - oy
        is_moving = w.kind == "moving_wall"
        fill = "#240b16" if is_moving else WALL_INNER
        outline_col = "#ff3b6b" if is_moving else col

        c.create_rectangle(x1, y1, x2, y2, fill=fill, outline=outline_col, width=2.4)

        rng = random.Random(w.seed)
        vertical = (y2 - y1) > (x2 - x1) * 1.4
        if vertical:
            for py in range(int(y1 + 22), int(y2 - 14), 56):
                c.create_line(x1 + 2, py, x2 - 2, py, fill="#04090f", width=2)
                if rng.random() < 0.7:
                    cx = rng.randint(int(x1 + 5), max(int(x1 + 6), int(x2 - 5)))
                    c.create_line(cx, py, cx + rng.choice((-6, 6)), py + 16, fill="#1b3a4b", width=1.2)
            for py in range(int(y1 + 12), int(y2 - 8), 44):
                c.create_oval(x1 + 4, py - 1.5, x1 + 7, py + 1.5, fill="#64748b", outline="")
                c.create_oval(x2 - 7, py - 1.5, x2 - 4, py + 1.5, fill="#64748b", outline="")
        else:
            for px in range(int(x1 + 22), int(x2 - 14), 56):
                c.create_line(px, y1 + 2, px, y2 - 2, fill="#04090f", width=2)
                if rng.random() < 0.7:
                    cy = rng.randint(int(y1 + 5), max(int(y1 + 6), int(y2 - 5)))
                    c.create_line(px, cy, px + 16, cy + rng.choice((-6, 6)), fill="#1b3a4b", width=1.2)
            for px in range(int(x1 + 12), int(x2 - 8), 44):
                c.create_oval(px - 1.5, y1 + 5, px + 1.5, y1 + 8, fill="#64748b", outline="")

        if is_moving:
            step = 18
            for offset in range(-int(max(x2 - x1, y2 - y1)), int(max(x2 - x1, y2 - y1)), step):
                ax1 = max(x1 + 2, x1 + offset)
                ay1 = y1 + 2
                ax2 = min(x2 - 2, x1 + offset + (y2 - y1) * 0.5)
                ay2 = y2 - 2
                if ax1 < x2 - 2 and ax2 > x1 + 2:
                    c.create_line(ax1, ay1, ax2, ay2, fill="#ff7b00", width=2)

    def draw_trap_modern(self, c, t, ox, oy, col):
        x1, y1, x2, y2 = t.x - ox, t.y - oy, t.x + t.w - ox, t.y + t.h - oy
        cx, cy = (x1 + x2) / 2, (y1 + y2) / 2
        w, h = x2 - x1, y2 - y1
        rot = self.tick_count * 0.16

        c.create_rectangle(x1, y1, x2, y2, fill="#190308", outline=col, width=2.2)
        c.create_line(x1 + 3, y1 + 3, x2 - 3, y2 - 3, fill="#4c0519", width=2)
        c.create_line(x2 - 3, y1 + 3, x1 + 3, y2 - 3, fill="#4c0519", width=2)

        for i in range(-2, 3):
            sx = cx + i * 13
            c.create_line(sx - 5, y1 + 2, sx + 5, y1 + 7, fill="#f59e0b" if i % 2 == 0 else "#18181b", width=3)
            c.create_line(sx - 5, y2 - 7, sx + 5, y2 - 2, fill="#f59e0b" if i % 2 == 0 else "#18181b", width=3)

        r_outer = min(w, h) * 0.45
        r_valley = r_outer * 0.70
        teeth = 14
        pts = []
        for i in range(teeth * 2):
            ang = rot + i * math.pi / teeth
            rad = r_outer if i % 2 == 0 else r_valley
            pts.extend([cx + math.cos(ang) * rad, cy + math.sin(ang) * rad])
        c.create_polygon(pts, fill="#334155", outline="#e2e8f0", width=1.3)

        pulse = 0.65 + 0.35 * math.sin(self.tick_count * 0.25)
        c.create_oval(cx - r_valley * 0.72, cy - r_valley * 0.72,
                      cx + r_valley * 0.72, cy + r_valley * 0.72,
                      fill="#14040a", outline=col, width=1.6)
        c.create_oval(cx - 8, cy - 8, cx + 8, cy + 8, fill="#64748b", outline="#090205", width=1.5)
        c.create_oval(cx - 3.5 * pulse, cy - 3.5 * pulse, cx + 3.5 * pulse, cy + 3.5 * pulse,
                      fill="#ff003c", outline="")

    def draw_horror_monster(self, c, m, mx, my, fill, outline, angry, stunned, base_col):
        pulse = math.sin(m.phase)
        r = m.r + pulse * (4.5 if m.is_boss else (3.4 if angry else 1.6))
        leg_count = 12 if m.is_boss else 8

        for i in range(leg_count):
            side = -1 if i % 2 == 0 else 1
            tier = i // 2
            spread = (tier - (leg_count // 4) + 0.5) * (0.36 if m.is_boss else 0.48)
            stride = 0.0 if stunned else math.sin(m.phase * 1.5 + i * 1.25) * (10.0 if angry else 5.5)
            base_ang = m.look_angle + math.pi * 0.5 * side + spread
            joint_len = r * (1.28 if m.is_boss else 1.18)
            tip_len = r * (2.15 if m.is_boss else 1.92)

            jx = mx + math.cos(base_ang) * joint_len
            jy = my + math.sin(base_ang) * joint_len + stride * 0.35
            hook_ang = base_ang + side * 0.42 + math.cos(m.look_angle) * 0.1
            tx = mx + math.cos(hook_ang) * tip_len + math.cos(m.look_angle) * stride
            ty = my + math.sin(hook_ang) * tip_len + math.sin(m.look_angle) * stride

            c.create_line(mx, my, jx, jy, fill="#1f0308", width=5.0 if m.is_boss else 3.4)
            c.create_line(jx, jy, tx, ty, fill=EMP_GLOW if stunned else ("#ff0055" if angry else "#5c0b16"),
                          width=3.2 if m.is_boss else 2.2)
            c.create_oval(jx - 2.6, jy - 2.6, jx + 2.6, jy + 2.6, fill="#2d0610", outline=outline, width=1)
            c.create_oval(tx - 2.6, ty - 2.6, tx + 2.6, ty + 2.6,
                          fill="#e879f9" if stunned else ("#ffea00" if angry else "#ff1e42"), outline="")

        aura_r = r + (17 if m.is_boss else 9) + pulse * 2.5
        c.create_oval(mx - aura_r, my - aura_r, mx + aura_r, my + aura_r,
                      outline=EMP_GLOW if stunned else ("#ffea00" if angry else "#7f1d1d"),
                      dash=(5, 3) if (angry or stunned) else (2, 5), width=2.0 if angry else 1.4)

        if m.is_boss:
            spikes = 10
            for s in range(spikes):
                sa = m.phase * 0.15 + s * (math.tau / spikes)
                sx1 = mx + math.cos(sa) * (r * 0.9)
                sy1 = my + math.sin(sa) * (r * 0.9)
                sx2 = mx + math.cos(sa) * (r + 16 + math.sin(m.phase + s) * 4)
                sy2 = my + math.sin(sa) * (r + 16 + math.sin(m.phase + s) * 4)
                c.create_line(sx1, sy1, sx2, sy2, fill="#ff0055" if angry else "#991b1b", width=3.2)

        c.create_oval(mx - r - 3, my - r + 3, mx + r + 3, my + r + 5, fill="#060103", outline="")
        c.create_oval(mx - r, my - r, mx + r, my + r, fill=fill, outline=outline, width=3.4 if m.is_boss else 2.4)

        for k in (-2, -1, 0, 1, 2):
            ang = m.look_angle + k * 0.28 + math.sin(m.phase + k) * 0.05
            c.create_line(mx - math.cos(ang) * r * 0.92, my - math.sin(ang) * r * 0.92,
                          mx + math.cos(ang) * r * 0.35, my + math.sin(ang) * r * 0.35,
                          fill="#180207", width=2)

        jaw_open = 0.20 if stunned else (0.72 if angry else 0.42)
        jaw_len = r * (1.42 if m.is_boss else 1.28)
        for side in (-1, 1):
            a_base = m.look_angle + side * jaw_open
            a_tip = m.look_angle + side * (jaw_open * 0.25)
            jx = mx + math.cos(a_base) * (r * 0.95)
            jy = my + math.sin(a_base) * (r * 0.95)
            tx = mx + math.cos(a_tip) * jaw_len
            ty = my + math.sin(a_tip) * jaw_len
            c.create_line(mx + math.cos(m.look_angle + side * 0.22) * r * 0.45,
                          my + math.sin(m.look_angle + side * 0.22) * r * 0.45,
                          jx, jy, tx, ty,
                          fill="#e879f9" if stunned else ("#ff2a55" if angry else "#e2e8f0"),
                          width=3.6 if m.is_boss else 2.5)

        eye_col = "#e879f9" if stunned else ("#ffea00" if angry else "#ff002b")
        off_x = 12 if m.is_boss else 6.2
        er = 8.0 if m.is_boss else 4.6
        for side in (-1, 1):
            ex = mx + math.cos(m.look_angle) * (r * 0.35) - math.sin(m.look_angle) * side * off_x
            ey = my + math.sin(m.look_angle) * (r * 0.35) + math.cos(m.look_angle) * side * off_x
            c.create_oval(ex - er, ey - er, ex + er, ey + er, fill="#ffe4e6", outline="#1c0409", width=1.5)
            c.create_oval(ex - er * 0.58, ey - er * 0.58, ex + er * 0.58, ey + er * 0.58, fill=eye_col, outline="")
            c.create_line(ex, ey - er * 0.78, ex, ey + er * 0.78, fill="#090205", width=2.2)

        cx_e = mx + math.cos(m.look_angle) * (r * 0.52)
        cy_e = my + math.sin(m.look_angle) * (r * 0.52)
        cer = er * (1.15 if m.is_boss else 0.9)
        c.create_oval(cx_e - cer, cy_e - cer, cx_e + cer, cy_e + cer, fill="#fff1f2", outline="#1c0409", width=1.4)
        c.create_oval(cx_e - cer * 0.6, cy_e - cer * 0.6, cx_e + cer * 0.6, cy_e + cer * 0.6, fill=eye_col, outline="")
        c.create_line(cx_e, cy_e - cer * 0.85, cx_e, cy_e + cer * 0.85, fill="#090205", width=2.4)

        if stunned:
            c.create_text(mx, my - r - 28, text=f"⚡ {m.stun_timer / FPS:.1f}s",
                          fill="#e879f9", font=("Segoe UI", 10, "bold"))
        elif m.is_boss:
            c.create_text(mx, my - r - 28, text="☠ APEX BOSS",
                          fill="#ffea00" if angry else BOSS_GLOW, font=("Segoe UI", 10, "bold"))

    def draw_button(self, c, x1, y1, x2, y2, text, outline, fill, text_col, action):
        c.create_rectangle(x1, y1, x2, y2, fill=fill, outline=outline, width=1.8)
        c.create_text((x1 + x2) / 2, (y1 + y2) / 2, text=text, fill=text_col, font=("Segoe UI", 11, "bold"))
        self.ui_buttons.append((x1, y1, x2, y2, action))

    def draw(self):
        c = self.canvas
        c.delete("all")
        self.ui_buttons = []

        ox = self.cam_x + random.uniform(-self.shake, self.shake)
        oy = self.cam_y + random.uniform(-self.shake, self.shake)

        self.draw_cave_grid(c, ox, oy)

        for fl in self.flashes:
            col = lerp_hex(BG_COLOR, fl.color, fl.life / fl.max_life)
            c.create_oval(fl.x - fl.r - ox, fl.y - fl.r - oy, fl.x + fl.r - ox, fl.y + fl.r - oy,
                          outline=col, width=1.5)

        for tr in self.trails:
            col = lerp_hex(BG_COLOR, tr.color, (tr.life / tr.max_life) * 0.65)
            c.create_oval(tr.x - tr.r - ox, tr.y - tr.r - oy, tr.x + tr.r - ox, tr.y + tr.r - oy,
                          outline=col, width=1.5)

        for w in self.waves:
            col = w.color()
            c.create_oval(w.x - w.radius - ox, w.y - w.radius - oy,
                          w.x + w.radius - ox, w.y + w.radius - oy,
                          outline=col, width=4.0 if w.is_emp else 2.5)

        for w in self.walls:
            col = w.glow_color(WALL_GLOW)
            if col:
                self.draw_wall_modern(c, w, ox, oy, col)

        for t in self.traps:
            col = t.glow_color(TRAP_GLOW)
            if col:
                self.draw_trap_modern(c, t, ox, oy, col)

        ecol = self.exit.glow_color(EXIT_GLOW)
        if ecol:
            ex = self.exit
            cx, cy = ex.x + ex.w / 2 - ox, ex.y + ex.h / 2 - oy
            rot = self.tick_count * 0.05
            c.create_oval(cx - 46, cy - 46, cx + 46, cy + 46, outline=ecol, width=1.5)
            c.create_line(cx + math.cos(rot) * 34, cy + math.sin(rot) * 34,
                          cx - math.cos(rot) * 34, cy - math.sin(rot) * 34, fill=ecol, width=1.5)
            c.create_rectangle(ex.x - ox, ex.y - oy, ex.x + ex.w - ox, ex.y + ex.h - oy,
                               fill="#071a0e", outline=ecol, width=3)
            c.create_text(cx, cy, text="ÇIKIŞ", fill=ecol, font=("Segoe UI", 10, "bold"))

        for cr in self.crystals:
            if not cr.collected:
                col = cr.glow_color(ENERGY_GLOW)
                if col:
                    bob = math.sin(cr.phase) * 3
                    cx, cy = cr.x - ox, cr.y + bob - oy
                    r = cr.r
                    c.create_polygon(cx, cy - r, cx + r, cy, cx, cy + r, cx - r, cy,
                                     fill=col, outline="#fff7cc", width=1.5)
                    c.create_polygon(cx, cy - r * 0.5, cx + r * 0.5, cy, cx, cy + r * 0.5, cx - r * 0.5, cy,
                                     fill="", outline="#ffffff", width=1)

        any_angry = False
        boss_alive = False
        closest_threat = None
        closest_dist = 999999.0

        px_screen, py_screen = self.px - ox, self.py - oy

        for m in self.monsters:
            if m.is_boss:
                boss_alive = True
            dist = math.hypot(m.x - self.px, m.y - self.py)
            angry = m.is_angry
            stunned = m.is_stunned
            if angry:
                any_angry = True
                if dist < closest_dist:
                    closest_dist = dist
                    closest_threat = m
            if stunned:
                base_col = EMP_GLOW
            else:
                base_col = (BOSS_ANGRY_GLOW if angry else BOSS_GLOW) if m.is_boss else (ENEMY_ANGRY_GLOW if angry else ENEMY_GLOW)
            col = m.glow_color(base_col)
            if col or angry or stunned or m.is_boss or dist < 110:
                mx, my = m.x - ox, m.y - oy
                fov_half = FOV_HALF_ANGLE * (1.25 if m.is_boss else 1.0)
                vision_r = VISION_RANGE * (1.35 if m.is_boss else 1.0)
                cone_len = vision_r * 0.65

                self.draw_vision_cone(c, mx, my, m.look_angle, fov_half, cone_len, angry, stunned, m.is_boss)

                prox = max(0.0, 1.0 - dist / 110) * 0.5
                fill = col if col else lerp_hex(BG_COLOR, base_col, max(prox, 0.55 if (angry or stunned) else (0.28 if m.is_boss else 0)))
                outline = "#e879f9" if stunned else ("#ffea00" if angry else base_col)
                self.draw_horror_monster(c, m, mx, my, fill, outline, angry, stunned, base_col)

        if closest_threat is not None:
            tx_s, ty_s = closest_threat.x - ox, closest_threat.y - oy
            c.create_line(px_screen, py_screen, tx_s, ty_s,
                          fill=BOSS_ANGRY_GLOW if closest_threat.is_boss else ENEMY_ANGRY_GLOW,
                          dash=(6, 6), width=1.8)

        for p in self.particles:
            alpha = p.life / p.max_life
            col = lerp_hex(BG_COLOR, p.color, alpha)
            c.create_oval(p.x - p.size - ox, p.y - p.size - oy,
                          p.x + p.size - ox, p.y + p.size - oy, fill=col, outline="")

        ring_col = EMP_GLOW if self.emp_banner_timer > 35 else (DASH_GLOW if self.invuln_frames > 0 else (BOOST_GLOW if self.boosting_now else "#10283a"))
        c.create_oval(px_screen - 22, py_screen - 22, px_screen + 22, py_screen + 22,
                      outline=ring_col, width=2.4 if (self.boosting_now or self.invuln_frames > 0) else 1)
        c.create_oval(px_screen - 12, py_screen - 12, px_screen + 12, py_screen + 12,
                      fill=PLAYER_CORE, outline=WALL_GLOW, width=2)
        tx = px_screen + math.cos(self.facing) * 19
        ty = py_screen + math.sin(self.facing) * 19
        c.create_line(px_screen, py_screen, tx, ty, fill=WALL_GLOW, width=2.5)

        ex_c, ey_c = self.exit.center()
        ang = math.atan2(ey_c - self.py, ex_c - self.px)
        dx_p = px_screen + math.cos(ang) * 36
        dy_p = py_screen + math.sin(ang) * 36
        c.create_oval(dx_p - 3.8, dy_p - 3.8, dx_p + 3.8, dy_p + 3.8, fill=EXIT_GLOW, outline="")

        if any_angry:
            pulse_border = BOSS_ANGRY_GLOW if (closest_threat and closest_threat.is_boss) else ENEMY_ANGRY_GLOW
            self.draw_alarm_frame(c, pulse_border)

        self.draw_minimap(c, boss_alive)

        if self.emp_banner_timer > 0:
            c.create_rectangle(WIDTH // 2 - 210, 18, WIDTH // 2 + 210, 58,
                               fill="#1a0933", outline=EMP_GLOW, width=2)
            c.create_text(WIDTH // 2, 38, text="⚡ EMP SONAR — AVCILAR SERSEMLEDİ!",
                          fill="#e879f9", font=("Segoe UI", 12, "bold"))
        elif self.boss_alert_timer > 0:
            c.create_rectangle(WIDTH // 2 - 210, 18, WIDTH // 2 + 210, 58,
                               fill="#180624", outline=BOSS_ANGRY_GLOW, width=2)
            c.create_text(WIDTH // 2, 38, text="BÖLÜM SONU CANAVARI UYANDI!",
                          fill="#ff66ff", font=("Segoe UI", 12, "bold"))

        self.draw_hud(any_angry, boss_alive)

        if self.state == "menu":
            c.create_rectangle(0, 0, WIDTH, self.canvas_h, fill="#03060f", stipple="gray50")
            cx, cy = WIDTH // 2, self.canvas_h // 2
            c.create_rectangle(cx - 340, cy - 190, cx + 340, cy + 190,
                               fill="#070d1c", outline=WALL_GLOW, width=2)
            c.create_text(cx, cy - 135, text="SONAR CAVE", fill=WALL_GLOW, font=("Segoe UI", 28, "bold"))
            c.create_text(cx, cy - 95, text="Karanlık mağarada yankıyla yol bul, çıkışa yaklaşınca Boss'u atlat.",
                          fill=MUTED_TEXT, font=("Segoe UI", 11))

            self.draw_button(c, cx - 120, cy - 55, cx + 120, cy - 5,
                             "OYUNA BAŞLA", EXIT_GLOW, "#0b2518", EXIT_GLOW, lambda: self.load_level(1))

            for idx, lvl in enumerate((1, 2, 3)):
                bx1 = cx - 220 + idx * 150
                self.draw_button(c, bx1, cy + 20, bx1 + 130, cy + 62,
                                 f"LEVEL {lvl}", PANEL_BORDER, PANEL_BG, HUD_TEXT,
                                 lambda l=lvl: self.load_level(l))

            c.create_text(cx, cy + 115, text="WASD/Ok: Hareket  •  SHIFT: 3s Hız  •  E: Atıl  •  Q: EMP  •  SPACE: Sonar",
                          fill=HUD_TEXT, font=("Segoe UI", 9, "bold"))
            c.create_text(cx, cy + 148, text="İpucu: Q ile EMP dalgası avcıları 1s sersemletir; Boss etkilenmez.",
                          fill="#e879f9", font=("Segoe UI", 9))

        elif self.state == "paused":
            cx, cy = WIDTH // 2, self.canvas_h // 2
            c.create_rectangle(cx - 240, cy - 115, cx + 240, cy + 115,
                               fill="#070d1c", outline=BOOST_GLOW, width=2)
            c.create_text(cx, cy - 62, text="DURAKLATILDI", fill=BOOST_GLOW, font=("Segoe UI", 22, "bold"))
            self.draw_button(c, cx - 170, cy - 10, cx - 10, cy + 36,
                             "DEVAM ET", EXIT_GLOW, "#0b2518", EXIT_GLOW, lambda: setattr(self, "state", "playing"))
            self.draw_button(c, cx + 10, cy - 10, cx + 170, cy + 36,
                             "ANA MENÜ", PANEL_BORDER, PANEL_BG, HUD_TEXT, lambda: setattr(self, "state", "menu"))
            c.create_text(cx, cy + 76, text="[P] veya [ESC] ile devam edebilirsin", fill=MUTED_TEXT, font=("Segoe UI", 9))

        elif self.state in ("gameover", "win"):
            cx, cy = WIDTH // 2, self.canvas_h // 2
            col = EXIT_GLOW if self.state == "win" else TRAP_GLOW
            c.create_rectangle(cx - 290, cy - 115, cx + 290, cy + 115,
                               fill="#070c18", outline=col, width=2.5)
            title = "MAĞARADAN ÇIKTIN!" if self.state == "win" else "YANDIN!"
            subtitle = "Tüm sektörleri başarıyla geçtin." if self.state == "win" else self.death_reason
            c.create_text(cx, cy - 58, text=title, fill=col, font=("Segoe UI", 22, "bold"))
            c.create_text(cx, cy - 16, text=subtitle, fill=HUD_TEXT, font=("Segoe UI", 12))
            self.draw_button(c, cx - 180, cy + 28, cx - 10, cy + 74,
                             "TEKRAR (R)", col, "#140912" if self.state == "gameover" else "#0b2518", col,
                             lambda: self.load_level(1 if self.state == "win" else self.level))
            self.draw_button(c, cx + 10, cy + 28, cx + 180, cy + 74,
                             "ANA MENÜ", PANEL_BORDER, PANEL_BG, HUD_TEXT, lambda: setattr(self, "state", "menu"))

    def loop(self):
        self.update()
        self.draw()
        self.root.after(TICK_MS, self.loop)


if __name__ == "__main__":
    root = tk.Tk()
    DarkSonarCave(root)
    root.mainloop()