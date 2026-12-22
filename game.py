
import tkinter as tk
import random
import math
import threading
import queue
import time

# Windows audio support (optional)
try:
    import winsound
    SOUND_AVAILABLE = True
except ImportError:
    SOUND_AVAILABLE = False


# ==========================================
# RETRO ARCADE SPACE SHOOTER
# Python 3.15 + Tkinter
# ==========================================

WIDTH = 900
HEIGHT = 650
FPS_DELAY = 16

BG = "#08051B"
WHITE = "#FFFFFF"
CYAN = "#35F4FF"
PINK = "#FF3D9A"
YELLOW = "#FFE66D"
PURPLE = "#A855F7"
GREEN = "#53FF8B"
RED = "#FF4545"

root = tk.Tk()
root.title("GALAXY STRIKER - RETRO ARCADE")
root.attributes("-fullscreen", True)
root.bind("<Escape>", lambda event: root.attributes("-fullscreen", False))
root.geometry(f"{WIDTH}x{HEIGHT}")
root.resizable(False, False)
root.configure(bg=BG)

canvas = tk.Canvas(
    root,
    width=WIDTH,
    height=HEIGHT,
    bg=BG,
    highlightthickness=0
)
canvas.pack()

# ==========================================
# AUDIO SYSTEM
# ==========================================

sound_queue = queue.Queue()
music_enabled = True
sound_enabled = True
sound_stop = threading.Event()

MELODY = [
    (523, 130), (659, 130), (784, 180),
    (659, 130), (880, 180), (784, 180),
    (659, 130), (523, 180), (392, 180),
    (523, 130), (659, 130), (784, 180),
    (1046, 250), (784, 180), (659, 180),
    (523, 250), (392, 180), (440, 180)
]


def audio_worker():
    if not SOUND_AVAILABLE:
        return

    melody_index = 0

    while not sound_stop.is_set():
        if sound_enabled and not sound_queue.empty():
            try:
                frequency, duration = sound_queue.get_nowait()
                winsound.Beep(frequency, duration)
            except Exception:
                pass

        elif music_enabled:
            frequency, duration = MELODY[melody_index]
            melody_index = (melody_index + 1) % len(MELODY)

            try:
                winsound.Beep(frequency, duration)
            except Exception:
                pass

        else:
            time.sleep(0.05)


def play_sound(name):
    if not SOUND_AVAILABLE or not sound_enabled:
        return

    effects = {
        "shoot": (1000, 45),
        "hit": (180, 100),
        "explosion": (120, 180),
        "boss": (300, 250),
        "level": (900, 250),
        "click": (700, 50),
        "gameover": (180, 400)
    }

    if name in effects:
        try:
            sound_queue.put_nowait(effects[name])
        except Exception:
            pass


if SOUND_AVAILABLE:
    threading.Thread(
        target=audio_worker,
        daemon=True
    ).start()


# ==========================================
# GAME VARIABLES
# ==========================================

state = "menu"
keys = set()

score = 0
lives = 3
level = 1
kills = 0

player_x = WIDTH // 2
player_y = HEIGHT - 90

player_speed = 7
shoot_cooldown = 0
damage_cooldown = 0

bullets = []
enemies = []
enemy_bullets = []
particles = []
stars = []

boss = None
boss_bullets = []

enemy_timer = 0
boss_shoot_timer = 0

high_score = 0


# ==========================================
# BACKGROUND STARS
# ==========================================

def create_stars():
    stars.clear()

    for _ in range(110):
        stars.append({
            "x": random.randint(0, WIDTH),
            "y": random.randint(0, HEIGHT),
            "speed": random.uniform(0.5, 3),
            "size": random.choice([1, 2, 3]),
            "color": random.choice([
                WHITE, CYAN, PURPLE
            ])
        })


def draw_stars():
    for star in stars:
        x = star["x"]
        y = star["y"]
        size = star["size"]

        canvas.create_rectangle(
            x, y, x + size, y + size,
            fill=star["color"],
            outline="",
            tags="dynamic"
        )


def update_stars():
    for star in stars:
        star["y"] += star["speed"]

        if star["y"] > HEIGHT:
            star["y"] = 0
            star["x"] = random.randint(0, WIDTH)


# ==========================================
# PIXEL-STYLE PLAYER
# ==========================================

def draw_player():
    x = player_x
    y = player_y

    # Engine flames
    canvas.create_polygon(
        x - 8, y + 22,
        x, y + 45 + random.randint(0, 8),
        x + 8, y + 22,
        fill=YELLOW,
        outline="",
        tags="dynamic"
    )

    # Wings
    canvas.create_polygon(
        x, y - 32,
        x - 34, y + 24,
        x - 20, y + 20,
        x, y + 8,
        x + 20, y + 20,
        x + 34, y + 24,
        fill=CYAN,
        outline=WHITE,
        width=2,
        tags="dynamic"
    )

    # Main body
    canvas.create_polygon(
        x, y - 42,
        x - 13, y + 22,
        x, y + 14,
        x + 13, y + 22,
        fill="#317BFF",
        outline=WHITE,
        width=2,
        tags="dynamic"
    )

    # Cockpit
    canvas.create_oval(
        x - 6, y - 15,
        x + 6, y + 3,
        fill=PINK,
        outline=WHITE,
        tags="dynamic"
    )


# ==========================================
# ENEMY SPRITES
# ==========================================

def draw_enemy(enemy):
    x = enemy["x"]
    y = enemy["y"]
    kind = enemy["type"]

    if kind == 1:
        color = RED

        canvas.create_polygon(
            x, y - 20,
            x - 27, y - 3,
            x - 20, y + 20,
            x + 20, y + 20,
            x + 27, y - 3,
            fill=color,
            outline=YELLOW,
            width=2,
            tags="dynamic"
        )

    elif kind == 2:
        color = PURPLE

        canvas.create_polygon(
            x, y + 22,
            x - 30, y - 12,
            x - 10, y - 20,
            x, y - 9,
            x + 10, y - 20,
            x + 30, y - 12,
            fill=color,
            outline=CYAN,
            width=2,
            tags="dynamic"
        )

    else:
        color = GREEN

        canvas.create_rectangle(
            x - 23, y - 17,
            x + 23, y + 17,
            fill=color,
            outline=WHITE,
            width=2,
            tags="dynamic"
        )

    # Enemy eyes
    canvas.create_oval(
        x - 12, y - 5,
        x - 5, y + 2,
        fill=WHITE,
        tags="dynamic"
    )

    canvas.create_oval(
        x + 5, y - 5,
        x + 12, y + 2,
        fill=WHITE,
        tags="dynamic"
    )


def spawn_enemy():
    enemies.append({
        "x": random.randint(40, WIDTH - 40),
        "y": -35,
        "speed": random.uniform(2, 3.5) + level * 0.3,
        "type": random.randint(1, 3),
        "size": 28
    })


# ==========================================
# LASER SYSTEM
# ==========================================

def shoot():
    bullets.append({
        "x": player_x,
        "y": player_y - 35
    })

    play_sound("shoot")


def update_bullets():
    for bullet in bullets[:]:
        bullet["y"] -= 12

        if bullet["y"] < 0:
            bullets.remove(bullet)


def draw_bullets():
    for bullet in bullets:
        x = bullet["x"]
        y = bullet["y"]

        canvas.create_rectangle(
            x - 4, y - 13,
            x + 4, y + 13,
            fill=YELLOW,
            outline=WHITE,
            tags="dynamic"
        )

        canvas.create_line(
            x, y + 12,
            x, y + 27,
            fill=PINK,
            width=3,
            tags="dynamic"
        )


# ==========================================
# EXPLOSION PARTICLES
# ==========================================

def create_explosion(x, y, color):
    for _ in range(18):
        angle = random.uniform(0, math.pi * 2)
        speed = random.uniform(2, 6)

        particles.append({
            "x": x,
            "y": y,
            "dx": math.cos(angle) * speed,
            "dy": math.sin(angle) * speed,
            "life": random.randint(12, 25),
            "color": color
        })


def update_particles():
    for particle in particles[:]:
        particle["x"] += particle["dx"]
        particle["y"] += particle["dy"]
        particle["life"] -= 1

        if particle["life"] <= 0:
            particles.remove(particle)


def draw_particles():
    for particle in particles:
        x = particle["x"]
        y = particle["y"]
        size = max(2, particle["life"] // 5)

        canvas.create_rectangle(
            x - size, y - size,
            x + size, y + size,
            fill=particle["color"],
            outline="",
            tags="dynamic"
        )


# ==========================================
# COLLISION DETECTION
# ==========================================

def distance(x1, y1, x2, y2):
    return math.sqrt(
        (x1 - x2) ** 2 + (y1 - y2) ** 2
    )


def bullet_enemy_collision():
    global score, kills

    for bullet in bullets[:]:
        for enemy in enemies[:]:

            if distance(
                bullet["x"], bullet["y"],
                enemy["x"], enemy["y"]
            ) < 32:

                if bullet in bullets:
                    bullets.remove(bullet)

                if enemy in enemies:
                    enemies.remove(enemy)

                create_explosion(
                    enemy["x"],
                    enemy["y"],
                    PINK
                )

                score += 10
                kills += 1

                play_sound("explosion")
                break


def player_enemy_collision():
    global lives, damage_cooldown

    if damage_cooldown > 0:
        return

    for enemy in enemies[:]:

        if distance(
            player_x, player_y,
            enemy["x"], enemy["y"]
        ) < 43:

            enemies.remove(enemy)

            create_explosion(
                enemy["x"],
                enemy["y"],
                RED
            )

            take_damage()
            break


def take_damage():
    global lives, damage_cooldown

    lives -= 1
    damage_cooldown = 90

    create_explosion(
        player_x,
        player_y,
        CYAN
    )

    play_sound("hit")


# ==========================================
# BOSS BATTLE
# ==========================================

def spawn_boss():
    global boss

    boss = {
        "x": WIDTH // 2,
        "y": 105,
        "hp": 20 + level * 10,
        "max_hp": 20 + level * 10,
        "direction": 1,
        "speed": 3 + level * 0.2
    }

    play_sound("boss")


def draw_boss():
    if boss is None:
        return

    x = boss["x"]
    y = boss["y"]

    # Outer body
    canvas.create_polygon(
        x, y - 45,
        x - 85, y - 10,
        x - 65, y + 35,
        x, y + 20,
        x + 65, y + 35,
        x + 85, y - 10,
        fill="#861DCE",
        outline=PINK,
        width=4,
        tags="dynamic"
    )

    # Wings
    canvas.create_polygon(
        x - 45, y,
        x - 110, y + 30,
        x - 75, y - 25,
        fill=RED,
        outline=YELLOW,
        tags="dynamic"
    )

    canvas.create_polygon(
        x + 45, y,
        x + 110, y + 30,
        x + 75, y - 25,
        fill=RED,
        outline=YELLOW,
        tags="dynamic"
    )

    # Eyes
    canvas.create_oval(
        x - 30, y - 10,
        x - 10, y + 10,
        fill=YELLOW,
        outline=WHITE,
        tags="dynamic"
    )

    canvas.create_oval(
        x + 10, y - 10,
        x + 30, y + 10,
        fill=YELLOW,
        outline=WHITE,
        tags="dynamic"
    )

    # Boss health bar
    bar_width = 300
    bar_x = WIDTH // 2 - bar_width // 2
    bar_y = 35

    canvas.create_text(
        WIDTH // 2, 17,
        text="BOSS HEALTH",
        fill=PINK,
        font=("Courier", 12, "bold"),
        tags="dynamic"
    )

    canvas.create_rectangle(
        bar_x, bar_y,
        bar_x + bar_width, bar_y + 13,
        fill="#30103F",
        outline=WHITE,
        tags="dynamic"
    )

    current_width = bar_width * (
        boss["hp"] / boss["max_hp"]
    )

    canvas.create_rectangle(
        bar_x, bar_y,
        bar_x + current_width, bar_y + 13,
        fill=RED,
        outline="",
        tags="dynamic"
    )


def update_boss():
    global boss_shoot_timer, boss

    if boss is None:
        return

    boss["x"] += boss["direction"] * boss["speed"]

    if boss["x"] > WIDTH - 120:
        boss["direction"] = -1

    if boss["x"] < 120:
        boss["direction"] = 1

    boss_shoot_timer += 1

    if boss_shoot_timer >= 55:
        boss_bullets.append({
            "x": boss["x"],
            "y": boss["y"] + 30,
            "speed": 6 + level * 0.3
        })

        boss_shoot_timer = 0

    for bullet in boss_bullets[:]:
        bullet["y"] += bullet["speed"]

        if bullet["y"] > HEIGHT:
            boss_bullets.remove(bullet)
            continue

        if distance(
            bullet["x"], bullet["y"],
            player_x, player_y
        ) < 27:

            boss_bullets.remove(bullet)
            take_damage()

    # Player bullets hit boss
    for bullet in bullets[:]:

        if distance(
            bullet["x"], bullet["y"],
            boss["x"], boss["y"]
        ) < 95:

            bullets.remove(bullet)
            boss["hp"] -= 1

            create_explosion(
                bullet["x"],
                bullet["y"],
                YELLOW
            )

    if boss["hp"] <= 0:
        defeat_boss()


def defeat_boss():
    global boss, score, level, kills
    global boss_bullets

    if boss is None:
        return

    create_explosion(
        boss["x"],
        boss["y"],
        PURPLE
    )

    score += 500
    level += 1
    kills = 0

    boss = None
    boss_bullets.clear()

    play_sound("level")


# ==========================================
# ENEMY UPDATES
# ==========================================

def update_enemies():
    global lives

    for enemy in enemies[:]:
        enemy["y"] += enemy["speed"]

        if enemy["y"] > HEIGHT + 30:
            enemies.remove(enemy)
            take_damage()


def draw_enemies():
    for enemy in enemies:
        draw_enemy(enemy)


def draw_boss_bullets():
    for bullet in boss_bullets:
        x = bullet["x"]
        y = bullet["y"]

        canvas.create_oval(
            x - 7, y - 7,
            x + 7, y + 7,
            fill=RED,
            outline=YELLOW,
            width=2,
            tags="dynamic"
        )


# ==========================================
# HUD
# ==========================================

def draw_hud():
    canvas.create_rectangle(
        0, 0, WIDTH, 65,
        fill="#120D30",
        outline=CYAN,
        width=2,
        tags="dynamic"
    )

    canvas.create_text(
        115, 30,
        text=f"SCORE: {score}",
        fill=YELLOW,
        font=("Courier", 16, "bold"),
        tags="dynamic"
    )

    canvas.create_text(
        WIDTH // 2, 30,
        text=f"LEVEL {level}",
        fill=CYAN,
        font=("Courier", 16, "bold"),
        tags="dynamic"
    )

    canvas.create_text(
        WIDTH - 115, 30,
        text=f"LIVES: {lives}",
        fill=PINK,
        font=("Courier", 16, "bold"),
        tags="dynamic"
    )


# ==========================================
# MAIN MENU
# ==========================================

def draw_button(y, label, tag):
    canvas.create_rectangle(
        WIDTH // 2 - 125, y - 23,
        WIDTH // 2 + 125, y + 23,
        fill="#21104B",
        outline=CYAN,
        width=2,
        tags=("dynamic", tag)
    )

    canvas.create_text(
        WIDTH // 2, y,
        text=label,
        fill=WHITE,
        font=("Courier", 16, "bold"),
        tags=("dynamic", tag)
    )


def show_menu():
    canvas.delete("all")
    canvas.delete("dynamic")

    draw_stars()

    canvas.create_text(
        WIDTH // 2 + 3, 157,
        text="GALAXY STRIKER",
        fill=PINK,
        font=("Courier", 43, "bold"),
        tags="dynamic"
    )

    canvas.create_text(
        WIDTH // 2, 207,
        text="RETRO ARCADE EDITION",
        fill=CYAN,
        font=("Courier", 16, "bold"),
        tags="dynamic"
    )

    draw_button(315, "▶  PLAY GAME", "play")
    draw_button(385, "HOW TO PLAY", "instructions")
    draw_button(455, "QUIT GAME", "quit")

    canvas.create_text(
        WIDTH // 2, 555,
        text="INSERT COIN  •  DEFEND THE GALAXY",
        fill=YELLOW,
        font=("Courier", 12, "bold"),
        tags="dynamic"
    )

    canvas.create_text(
        WIDTH // 2, 590,
        text="MOVE: WASD / ARROWS     SHOOT: SPACE     PAUSE: P",
        fill=WHITE,
        font=("Courier", 9),
        tags="dynamic"
    )


def show_instructions():
    canvas.delete("dynamic")

    canvas.create_rectangle(
        120, 130, 780, 510,
        fill="#120D30",
        outline=CYAN,
        width=3,
        tags="dynamic"
    )

    canvas.create_text(
        WIDTH // 2, 175,
        text="HOW TO PLAY",
        fill=YELLOW,
        font=("Courier", 28, "bold"),
        tags="dynamic"
    )

    instructions = (
        "ARROW KEYS / WASD  - MOVE SHIP\n\n"
        "SPACE               - SHOOT LASERS\n\n"
        "P                   - PAUSE GAME\n\n"
        "M                   - TOGGLE SOUND\n\n"
        "DESTROY ENEMIES TO EARN POINTS.\n\n"
        "DEFEAT THE BOSS TO ADVANCE LEVELS.\n\n"
        "YOU HAVE THREE LIVES. GOOD LUCK!"
    )

    canvas.create_text(
        WIDTH // 2, 330,
        text=instructions,
        fill=WHITE,
        font=("Courier", 14, "bold"),
        justify="center",
        tags="dynamic"
    )

    draw_button(555, "BACK TO MENU", "back")


# ==========================================
# GAME OVER
# ==========================================

def show_game_over():
    global high_score

    high_score = max(high_score, score)

    canvas.create_rectangle(
        150, 185, 750, 465,
        fill="#170A30",
        outline=PINK,
        width=4,
        tags="dynamic"
    )

    canvas.create_text(
        WIDTH // 2, 250,
        text="GAME OVER",
        fill=RED,
        font=("Courier", 42, "bold"),
        tags="dynamic"
    )

    canvas.create_text(
        WIDTH // 2, 320,
        text=f"FINAL SCORE: {score}",
        fill=YELLOW,
        font=("Courier", 22, "bold"),
        tags="dynamic"
    )

    canvas.create_text(
        WIDTH // 2, 365,
        text=f"BEST SCORE: {high_score}",
        fill=CYAN,
        font=("Courier", 17, "bold"),
        tags="dynamic"
    )

    draw_button(420, "R - PLAY AGAIN", "restart")


# ==========================================
# GAME CONTROL
# ==========================================

def start_game():
    global state, score, lives, level, kills
    global player_x, player_y
    global shoot_cooldown, damage_cooldown
    global enemy_timer, boss_shoot_timer
    global boss

    score = 0
    lives = 3
    level = 1
    kills = 0

    player_x = WIDTH // 2
    player_y = HEIGHT - 90

    shoot_cooldown = 0
    damage_cooldown = 0
    enemy_timer = 0
    boss_shoot_timer = 0

    bullets.clear()
    enemies.clear()
    enemy_bullets.clear()
    boss_bullets.clear()
    particles.clear()

    boss = None
    keys.clear()

    state = "playing"


def toggle_pause():
    global state

    if state == "playing":
        state = "paused"
    elif state == "paused":
        state = "playing"


def show_pause():
    canvas.create_rectangle(
        230, 235, 670, 405,
        fill="#170A30",
        outline=CYAN,
        width=3,
        tags="dynamic"
    )

    canvas.create_text(
        WIDTH // 2, 290,
        text="PAUSED",
        fill=YELLOW,
        font=("Courier", 36, "bold"),
        tags="dynamic"
    )

    canvas.create_text(
        WIDTH // 2, 355,
        text="PRESS P TO CONTINUE",
        fill=WHITE,
        font=("Courier", 15),
        tags="dynamic"
    )


# ==========================================
# INPUT
# ==========================================

def key_down(event):
    global music_enabled, sound_enabled

    key = event.keysym.lower()

    keys.add(key)

    if key == "p":
        toggle_pause()

    elif key == "m":
        sound_enabled = not sound_enabled
        music_enabled = not music_enabled

    elif key == "return":
        if state == "menu":
            start_game()

    elif key == "r":
        if state == "game_over":
            start_game()


def key_up(event):
    keys.discard(event.keysym.lower())


def mouse_click(event):
    x = event.x
    y = event.y

    if state == "menu":

        if 285 <= y <= 340:
            if 325 <= x <= 575:
                play_sound("click")
                start_game()

        elif 355 <= y <= 410:
            if 325 <= x <= 575:
                play_sound("click")
                state_change_instructions()

        elif 425 <= y <= 480:
            if 325 <= x <= 575:
                root.destroy()

    elif state == "instructions":
        if 530 <= y <= 580:
            state_change_menu()

    elif state == "game_over":
        if 395 <= y <= 450:
            start_game()


def state_change_instructions():
    global state
    state = "instructions"
    show_instructions()


def state_change_menu():
    global state
    state = "menu"
    show_menu()


root.bind("<KeyPress>", key_down)
root.bind("<KeyRelease>", key_up)
canvas.bind("<Button-1>", mouse_click)


# ==========================================
# PLAYER MOVEMENT
# ==========================================

def update_player():
    global player_x, player_y

    if "left" in keys or "a" in keys:
        player_x -= player_speed

    if "right" in keys or "d" in keys:
        player_x += player_speed

    if "up" in keys or "w" in keys:
        player_y -= player_speed

    if "down" in keys or "s" in keys:
        player_y += player_speed

    player_x = max(40, min(WIDTH - 40, player_x))
    player_y = max(100, min(HEIGHT - 50, player_y))


# ==========================================
# DRAW GAME
# ==========================================

def draw_game():
    canvas.delete("dynamic")

    draw_stars()
    draw_hud()

    # Player flashing after damage
    if damage_cooldown <= 0 or damage_cooldown % 10 < 5:
        draw_player()

    draw_bullets()
    draw_enemies()
    draw_boss_bullets()
    draw_particles()
    draw_boss()

    if boss is not None:
        canvas.create_text(
            WIDTH // 2, 75,
            text="WARNING! BOSS APPROACHING!",
            fill=RED,
            font=("Courier", 14, "bold"),
            tags="dynamic"
        )


# ==========================================
# MAIN GAME LOOP
# ==========================================

def game_loop():
    global shoot_cooldown, damage_cooldown
    global enemy_timer, state

    if state == "playing":

        update_stars()
        update_player()
        update_bullets()
        update_particles()

        if shoot_cooldown > 0:
            shoot_cooldown -= 1

        if "space" in keys and shoot_cooldown == 0:
            shoot()
            shoot_cooldown = 12

        if damage_cooldown > 0:
            damage_cooldown -= 1

        if boss is None:

            enemy_timer += 1

            if enemy_timer >= max(15, 50 - level * 3):
                spawn_enemy()
                enemy_timer = 0

            update_enemies()
            bullet_enemy_collision()
            player_enemy_collision()

            # Boss appears after enough enemy defeats
            if kills >= 8 + (level - 1) * 3:
                enemies.clear()
                spawn_boss()

        else:
            update_boss()

        draw_game()

        if lives <= 0:
            state = "game_over"
            play_sound("gameover")
            show_game_over()

    elif state == "menu":
        update_stars()
        show_menu()

    elif state == "instructions":
        update_stars()
        draw_stars()

    elif state == "paused":
        draw_game()
        show_pause()

    root.after(FPS_DELAY, game_loop)


# ==========================================
# START APPLICATION
# ==========================================

create_stars()
show_menu()
game_loop()


def close_game():
    sound_stop.set()
    root.destroy()


root.protocol("WM_DELETE_WINDOW", close_game)
root.mainloop()
