
import pygame
import sys
import random
import math

# ==========================================
# IRON FIST: LEGENDS OF POWER
# Single-file fighting game
# ==========================================

pygame.init()

WIDTH, HEIGHT = 1000, 620
FPS = 60

screen = pygame.display.set_mode((WIDTH, HEIGHT))
pygame.display.set_caption("IRON FIST: LEGENDS OF POWER")

clock = pygame.time.Clock()

# COLORS
WHITE = (245, 245, 250)
BLACK = (8, 10, 19)
GOLD = (250, 195, 85)

# ==========================================
# HERO CHARACTERS
# ==========================================

class Hero:
    def __init__(self, name, title, color, glow,
                 speed, power, ability, ultimate):

        self.name = name
        self.title = title
        self.color = color
        self.glow = glow
        self.speed = speed
        self.power = power
        self.ability = ability
        self.ultimate = ultimate


HEROES = [
    Hero(
        "KAI", "DRAGON WARRIOR",
        (35, 135, 220), (90, 220, 255),
        5.0, 1.0, "Dragon Wave", "Sky Dragon"
    ),

    Hero(
        "BRAX", "TITAN COLOSSUS",
        (190, 55, 55), (255, 155, 75),
        3.8, 1.35, "Titan Crash", "Meteor Break"
    ),

    Hero(
        "NYX", "SHADOW PHANTOM",
        (125, 65, 190), (220, 145, 255),
        5.8, .88, "Shadow Blink", "Nightfall"
    ),

    Hero(
        "MIRA", "STORM GUARDIAN",
        (35, 160, 115), (125, 255, 190),
        4.7, 1.08, "Storm Burst", "Tempest"
    )
]


# ==========================================
# TEXT SYSTEM
# ==========================================

def draw_text(text, size, x, y, color=WHITE, center=True):

    font = pygame.font.SysFont("arial", size, bold=True)
    image = font.render(str(text), True, color)

    if center:
        rect = image.get_rect(center=(x, y))
    else:
        rect = image.get_rect(topleft=(x, y))

    screen.blit(image, rect)


# ==========================================
# FIGHTER CLASS
# ==========================================

class Fighter:

    def __init__(self, x, hero, facing=1):

        self.x = float(x)
        self.floor = 520

        self.hero = hero
        self.facing = facing

        self.health = 100
        self.meter = 0

        self.state = "idle"
        self.state_timer = 0

        self.attack_hit = False
        self.blocking = False

        self.stun = 0
        self.cooldown = 0

        self.combo = 0
        self.combo_timer = 0
        self.flash = 0

    def start_attack(self, kind):

        if self.state in (
            "ko", "hit", "punch", "kick",
            "power", "ultimate", "dash"
        ):
            return

        if self.stun or self.cooldown:
            return

        if kind == "power" and self.meter < 25:
            return

        if kind == "ultimate" and self.meter < 100:
            return

        if kind == "power":
            self.meter -= 25

        if kind == "ultimate":
            self.meter = 0

        self.state = kind

        self.state_timer = {
            "punch": 16,
            "kick": 23,
            "power": 30,
            "ultimate": 42,
            "dash": 14
        }[kind]

        self.attack_hit = False
        self.blocking = False
        self.cooldown = 8

    def take_hit(self, damage, push, attacker):

        if self.state == "ko":
            return

        if self.blocking:
            damage *= 0.2
            push *= 0.25

        self.health = max(0, self.health - damage)

        self.x += push

        self.flash = 8
        self.stun = 10 if not self.blocking else 3

        self.state = "ko" if self.health <= 0 else "hit"

        self.state_timer = 35 if self.state == "ko" else 13

        self.meter = min(100, self.meter + 12)
        attacker.meter = min(100, attacker.meter + 8)

    def update(self, keys, controls, opponent):

        self.facing = 1 if opponent.x > self.x else -1

        self.flash = max(0, self.flash - 1)
        self.cooldown = max(0, self.cooldown - 1)

        self.combo_timer = max(0, self.combo_timer - 1)

        if self.combo_timer == 0:
            self.combo = 0

        if self.stun:
            self.stun -= 1

        if self.state == "ko":
            return

        if self.state in (
            "punch", "kick", "power",
            "ultimate", "dash", "hit"
        ):

            self.state_timer -= 1

            if self.state in ("power", "ultimate", "dash"):

                if self.state_timer > 0:

                    speed = 2 if self.state == "dash" else 0.7

                    self.x += (
                        self.facing *
                        self.hero.speed *
                        speed
                    )

            if self.state_timer <= 0:
                self.state = "idle"

            return

        move = (
            int(keys[controls["right"]])
            - int(keys[controls["left"]])
        )

        self.blocking = bool(keys[controls["guard"]])

        if self.blocking:
            self.state = "block"

        elif move:
            self.x += move * self.hero.speed
            self.state = "walk"

        else:
            self.state = "idle"

        self.x = max(50, min(950, self.x))


# ==========================================
# DRAW FIGHTERS
# ==========================================

def draw_fighter(f, tick):

    h = f.hero
    x = int(f.x)
    y = f.floor
    face = f.facing

    if f.state == "ko":

        pygame.draw.line(
            screen, h.color,
            (x-42, y-25),
            (x+42, y-30),
            22
        )

        return

    bob = int(
        abs(math.sin(tick * (
            0.12 if f.state == "walk" else 0.025
        ))) * 4
    )

    cy = y - 76 + bob

    # Shadow
    pygame.draw.ellipse(
        screen, (5, 7, 13),
        (x-42, y-9, 84, 17)
    )

    # Legs
    stride = int(math.sin(tick * 0.2) * 8) if f.state == "walk" else 0

    pygame.draw.line(
        screen, (30, 32, 42),
        (x, cy+20),
        (x-17+stride, y-5),
        15
    )

    pygame.draw.line(
        screen, (30, 32, 42),
        (x, cy+20),
        (x+17-stride, y-5),
        15
    )

    # Body
    pygame.draw.polygon(
        screen, h.color,
        [
            (x-21, cy-25),
            (x+21, cy-25),
            (x+25, cy+23),
            (x-25, cy+23)
        ]
    )

    pygame.draw.line(
        screen, h.glow,
        (x-23, cy+12),
        (x+23, cy+12),
        5
    )

    # Attack animations
    if f.state in ("punch", "power", "ultimate", "dash"):

        reach = 65 if f.state in ("power", "ultimate") else 48

        end = (
            x + face * reach,
            cy - 16
        )

        pygame.draw.line(
            screen, h.color,
            (x+face*14, cy-12),
            end,
            16
        )

        pygame.draw.circle(
            screen, (235, 190, 155),
            end, 11
        )

    elif f.state == "kick":

        pygame.draw.line(
            screen, h.color,
            (x+face*12, cy-8),
            (x+face*65, cy+7),
            15
        )

    else:

        guard = f.state == "block"

        pygame.draw.line(
            screen, h.color,
            (x+face*14, cy-12),
            (x+face*27, cy-34 if guard else cy+5),
            13
        )

        pygame.draw.line(
            screen, h.color,
            (x-face*14, cy-12),
            (x-face*25, cy-31 if guard else cy+5),
            13
        )

    # Head
    pygame.draw.circle(
        screen, (226, 185, 151),
        (x, cy-44),
        18
    )

    pygame.draw.arc(
        screen, (25, 20, 28),
        (x-19, cy-64, 38, 29),
        0, 3.14, 7
    )

    # Glowing headband
    pygame.draw.line(
        screen, h.glow,
        (x-14, cy-55),
        (x+14, cy-55),
        4
    )

    # Damage flash
    if f.flash:

        pygame.draw.circle(
            screen, WHITE,
            (x, cy-44),
            23, 3
        )

    # Power aura
    if f.state in ("power", "ultimate"):

        pygame.draw.circle(
            screen, h.glow,
            (x, y-75),
            42, 3
        )


# ==========================================
# COMBAT SYSTEM
# ==========================================

def resolve_attack(a, d, effects):

    if a.attack_hit:
        return

    if a.state not in (
        "punch", "kick", "power", "ultimate"
    ):
        return

    active = a.state_timer <= (
        29 if a.state == "ultimate"
        else 21 if a.state == "power"
        else 13 if a.state == "kick"
        else 9
    )

    if not active:
        return

    reach = 300 if (
        a.hero.name == "KAI"
        and a.state in ("power", "ultimate")
    ) else 78

    if abs(a.x - d.x) > reach:
        return

    base = {
        "punch": 8,
        "kick": 13,
        "power": 22,
        "ultimate": 38
    }[a.state]

    damage = base * a.hero.power

    if a.state == "ultimate":
        damage *= 1.25

    d.take_hit(
        damage,
        a.facing * (
            18 if a.state in ("power", "ultimate") else 9
        ),
        a
    )

    a.attack_hit = True

    a.combo += 1
    a.combo_timer = 90

    effects.append({
        "x": d.x,
        "y": d.floor - 88,
        "life": 22,
        "color": a.hero.glow,
        "label": (
            "ULTIMATE!" if a.state == "ultimate"
            else "POWER HIT!" if a.state == "power"
            else "HIT!"
        )
    })


# ==========================================
# ARENA
# ==========================================

def draw_arena(tick):

    screen.fill(BLACK)

    # Background gradient
    for y in range(0, 400, 3):

        t = y / 400

        color = (
            int(10 + 18*t),
            int(13 + 10*t),
            int(28 + 20*t)
        )

        pygame.draw.rect(
            screen, color,
            (0, y, WIDTH, 3)
        )

    # City buildings
    for i in range(20):

        x = i * 54
        height = 85 + (i * 31 % 130)

        pygame.draw.rect(
            screen, (13, 18, 31),
            (x, 390-height, 42, height)
        )

    # Arena lights
    glow = pygame.Surface(
        (WIDTH, HEIGHT),
        pygame.SRCALPHA
    )

    pulse = int(22 + 13 * math.sin(tick * 0.04))

    pygame.draw.polygon(
        glow, (65, 135, 220, pulse),
        [(100,0),(235,0),(510,420),(385,420)]
    )

    pygame.draw.polygon(
        glow, (210,65,85,pulse),
        [(760,0),(900,0),(640,420),(520,420)]
    )

    screen.blit(glow, (0,0))

    # Crowd
    for i in range(80):

        x = i * 13
        ht = 18 + (i * 17 % 27)

        pygame.draw.circle(
            screen, (17,20,30),
            (x,408-ht), 7
        )

        pygame.draw.rect(
            screen, (17,20,30),
            (x-7,413-ht,14,ht)
        )

    # Floor
    pygame.draw.rect(
        screen, (20,23,34),
        (0,405,WIDTH,215)
    )

    pygame.draw.line(
        screen, (100,110,130),
        (0,405),(WIDTH,405),3
    )

    pygame.draw.polygon(
        screen, (34,36,45),
        [(0,410),(WIDTH,410),(WIDTH,HEIGHT),(0,HEIGHT)]
    )

    for i in range(1,9):

        y = 410 + i*i*3

        pygame.draw.line(
            screen, (51,54,64),
            (0,y),(WIDTH,y),1
        )

    for x in range(-500,1500,120):

        pygame.draw.line(
            screen, (51,54,64),
            (500,410),(x,HEIGHT),1
        )

    pygame.draw.ellipse(
        screen, (80,84,98),
        (330,445,340,105),2
    )


# ==========================================
# HEALTH AND POWER HUD
# ==========================================

def draw_hud(a, b, round_no, seconds):

    pygame.draw.rect(
        screen, (8,10,18),
        (22,18,410,88), border_radius=10
    )

    pygame.draw.rect(
        screen, (8,10,18),
        (568,18,410,88), border_radius=10
    )

    draw_text(a.hero.name,25,43,38,a.hero.glow,False)
    draw_text(b.hero.name,25,957,38,b.hero.glow,False)

    draw_text(a.hero.title,11,43,67,(175,185,205),False)
    draw_text(b.hero.title,11,957,67,(175,185,205),False)

    # Health bars
    pygame.draw.rect(
        screen,(55,25,35),
        (43,79,350,15),border_radius=5
    )

    pygame.draw.rect(
        screen,(55,25,35),
        (607,79,350,15),border_radius=5
    )

    w1 = int(346*a.health/100)
    w2 = int(346*b.health/100)

    if w1 > 0:
        pygame.draw.rect(
            screen,(50,210,135),
            (45,81,w1,11),border_radius=4
        )

    if w2 > 0:
        pygame.draw.rect(
            screen,(225,70,80),
            (955-w2,81,w2,11),border_radius=4
        )

    # Power meter
    pygame.draw.rect(
        screen,(35,38,50),(45,99,160,5)
    )

    pygame.draw.rect(
        screen,a.hero.glow,
        (45,99,int(160*a.meter/100),5)
    )

    pygame.draw.rect(
        screen,(35,38,50),(795,99,160,5)
    )

    pygame.draw.rect(
        screen,b.hero.glow,
        (955-int(160*b.meter/100),99,
         int(160*b.meter/100),5)
    )

    draw_text(
        "ROUND "+str(round_no),
        16,500,29,GOLD
    )

    draw_text(
        str(seconds).zfill(2),
        23,500,65
    )


# ==========================================
# CHARACTER SELECTION
# ==========================================

def draw_select(i1, i2, mode):

    screen.fill(BLACK)

    draw_text("IRON FIST",52,500,55)
    draw_text(
        "LEGENDS OF POWER",
        20,500,105,(110,175,230)
    )

    draw_text(
        "CHOOSE YOUR HERO",
        23,500,155,GOLD
    )

    for i,h in enumerate(HEROES):

        col = i % 2
        row = i // 2

        x = 260 + col*480
        y = 260 + row*145

        chosen = (
            i == i1 or
            (mode == "2P" and i == i2)
        )

        rect = pygame.Rect(
            x-180,y-48,360,112
        )

        pygame.draw.rect(
            screen,
            (25,31,48) if chosen else (15,19,31),
            rect,
            border_radius=12
        )

        pygame.draw.rect(
            screen,
            h.glow if chosen else (55,65,85),
            rect,
            3 if chosen else 1,
            border_radius=12
        )

        pygame.draw.circle(
            screen,h.color,(x-125,y+5),30
        )

        pygame.draw.circle(
            screen,h.glow,(x-125,y+5),30,3
        )

        draw_text(
            h.name,25,x-75,y-20,h.glow,False
        )

        draw_text(
            h.title,12,x-75,y+7,(200,205,220),False
        )

        draw_text(
            "POWER: "+h.ability,
            11,x-75,y+31,(155,175,200),False
        )

    draw_text(
        "P1 A/D SELECT     P2 LEFT/RIGHT SELECT",
        15,500,535,(195,205,220)
    )

    draw_text(
        "ENTER START     TAB CPU / 2 PLAYER",
        17,500,568,GOLD
    )

    draw_text(
        "MODE: "+mode,
        14,500,603,(120,190,255)
    )


# ==========================================
# PLAYER CONTROLS
# ==========================================

P1 = {
    "left": pygame.K_a,
    "right": pygame.K_d,
    "guard": pygame.K_q
}

P2 = {
    "left": pygame.K_LEFT,
    "right": pygame.K_RIGHT,
    "guard": pygame.K_RSHIFT
}


# ==========================================
# MAIN GAME
# ==========================================

def main():

    tick = 0

    mode = "CPU"
    scene = "select"

    i1 = 0
    i2 = 1

    p1 = None
    p2 = None

    round_no = 1
    timer = 99 * 60

    wins = [0,0]
    effects = []

    announcement = "FIGHT!"
    announce_timer = 0

    while True:

        dt = clock.tick(FPS)
        tick += 1

        # EVENTS
        for event in pygame.event.get():

            if event.type == pygame.QUIT:

                pygame.quit()
                sys.exit()

            if scene == "select" and event.type == pygame.KEYDOWN:

                if event.key == pygame.K_TAB:

                    mode = "2P" if mode == "CPU" else "CPU"

                if event.key == pygame.K_a:

                    i1 = (i1-1) % len(HEROES)

                if event.key == pygame.K_d:

                    i1 = (i1+1) % len(HEROES)

                if event.key == pygame.K_LEFT:

                    i2 = (i2-1) % len(HEROES)

                if event.key == pygame.K_RIGHT:

                    i2 = (i2+1) % len(HEROES)

                if event.key == pygame.K_RETURN:

                    if mode == "CPU" and i1 == i2:
                        i2 = (i1+1) % len(HEROES)

                    p1 = Fighter(330,HEROES[i1],1)
                    p2 = Fighter(670,HEROES[i2],-1)

                    wins = [0,0]
                    round_no = 1
                    timer = 99*60

                    effects = []

                    announcement = "FIGHT!"
                    announce_timer = 85

                    scene = "fight"

            elif scene == "fight" and event.type == pygame.KEYDOWN:

                attacks = [
                    (pygame.K_j,"punch"),
                    (pygame.K_k,"kick"),
                    (pygame.K_l,"power"),
                    (pygame.K_u,"ultimate"),
                    (pygame.K_i,"dash")
                ]

                for key,kind in attacks:

                    if event.key == key:
                        p1.start_attack(kind)

                if mode == "2P":

                    attacks2 = [
                        (pygame.K_KP1,"punch"),
                        (pygame.K_KP2,"kick"),
                        (pygame.K_KP3,"power"),
                        (pygame.K_KP0,"ultimate"),
                        (pygame.K_KP_PERIOD,"dash")
                    ]

                    for key,kind in attacks2:

                        if event.key == key:
                            p2.start_attack(kind)

            elif scene == "result" and event.type == pygame.KEYDOWN:

                if event.key == pygame.K_ESCAPE:

                    scene = "select"

                elif event.key == pygame.K_RETURN:

                    if wins[0] >= 2 or wins[1] >= 2:

                        wins = [0,0]
                        round_no = 1

                    else:

                        round_no += 1

                    p1 = Fighter(330,HEROES[i1],1)
                    p2 = Fighter(670,HEROES[i2],-1)

                    timer = 99*60
                    effects = []

                    announcement = "ROUND "+str(round_no)
                    announce_timer = 75

                    scene = "fight"

        keys = pygame.key.get_pressed()

        # ==================================
        # CHARACTER SELECT SCREEN
        # ==================================

        if scene == "select":

            draw_select(i1,i2,mode)

        # ==================================
        # FIGHTING SCREEN
        # ==================================

        elif scene == "fight":

            draw_arena(tick)

            # CPU AI
            if mode == "CPU" and p2.state not in (
                "ko","hit","punch","kick",
                "power","ultimate","dash"
            ):

                if abs(p1.x-p2.x) > 105:

                    p2.x += (
                        -1 if p2.x > p1.x else 1
                    ) * p2.hero.speed * .75

                    p2.state = "walk"
                    p2.blocking = False

                elif random.random() < .035:

                    p2.start_attack(
                        random.choice(["punch","kick","power"])
                    )

                elif random.random() < .025:

                    p2.state = "block"
                    p2.blocking = True

                else:

                    p2.state = "idle"
                    p2.blocking = False

            # Player updates
            p1.update(keys,P1,p2)

            if mode == "2P":

                p2.update(keys,P2,p1)

            else:

                p2.facing = 1 if p1.x > p2.x else -1

                if p2.state in (
                    "punch","kick","power",
                    "ultimate","dash","hit"
                ):

                    p2.state_timer -= 1

                    if p2.state_timer <= 0:
                        p2.state = "idle"

                if p2.stun:
                    p2.stun -= 1

                p2.cooldown = max(0,p2.cooldown-1)

            # Combat
            resolve_attack(p1,p2,effects)
            resolve_attack(p2,p1,effects)

            # Prevent overlapping
            if abs(p1.x-p2.x) < 48:

                mid = (p1.x+p2.x)/2

                p1.x = mid-24
                p2.x = mid+24

            p1.x = max(50,min(950,p1.x))
            p2.x = max(50,min(950,p2.x))

            # Draw characters
            draw_fighter(p1,tick)
            draw_fighter(p2,tick)

            # HUD
            draw_hud(p1,p2,round_no,timer//60)

            # Effects
            for e in effects[:]:

                e["life"] -= 1
                e["y"] -= 1

                draw_text(
                    e["label"],
                    17,
                    int(e["x"]),
                    int(e["y"]),
                    e["color"]
                )

                if e["life"] <= 0:
                    effects.remove(e)

            # Announcements
            if announce_timer > 0:

                draw_text(
                    announcement,
                    42,500,260,
                    (255,220,145)
                )

                announce_timer -= 1

            timer = max(0,timer-1)

            # Round ending
            if (
                p1.health <= 0 or
                p2.health <= 0 or
                timer == 0
            ):

                if p1.health > p2.health:

                    wins[0] += 1
                    announcement = "PLAYER 1 WINS THE ROUND!"

                elif p2.health > p1.health:

                    wins[1] += 1
                    announcement = "PLAYER 2 WINS THE ROUND!"

                else:

                    announcement = "DRAW!"

                scene = "result"

        # ==================================
        # RESULT SCREEN
        # ==================================

        elif scene == "result":

            draw_arena(tick)

            draw_fighter(p1,tick)
            draw_fighter(p2,tick)

            draw_hud(p1,p2,round_no,0)

            if wins[0] >= 2:

                title = "PLAYER 1 WINS THE MATCH!"

            elif wins[1] >= 2:

                title = "PLAYER 2 WINS THE MATCH!"

            else:

                title = announcement

            draw_text(
                title,34,500,260,
                (255,220,145)
            )

            draw_text(
                f"SCORE {wins[0]} - {wins[1]}",
                23,500,320
            )

            draw_text(
                "ENTER: NEXT ROUND / REMATCH",
                17,500,390,GOLD
            )

            draw_text(
                "ESC: CHARACTER SELECT",
                15,500,425,(190,205,225)
            )

        pygame.display.flip()


# ==========================================
# START GAME
# ==========================================

if __name__ == "__main__":
    main()
