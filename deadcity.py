
#!/usr/bin/env python3
import curses
import random
import json
import os
import time

# ============================================================
# DEAD CITY: LAST SURVIVOR
# A top-down zombie survival game for iSH
# ============================================================

SAVE_FILE = "deadcity_save.json"

WORLD_W = 100
WORLD_H = 42

WEAPONS = {
    "PISTOL":   {"damage": 24, "ammo": 12, "range": 9,  "symbol": "!"},
    "SHOTGUN":  {"damage": 55, "ammo": 6,  "range": 5,  "symbol": "S"},
    "RIFLE":    {"damage": 35, "ammo": 30, "range": 13, "symbol": "R"},
    "SMG":      {"damage": 19, "ammo": 24, "range": 10, "symbol": "M"},
    "REVOLVER":{"damage": 42, "ammo": 6,  "range": 10, "symbol": "V"}
}

# COLORS
GREEN = 1
RED = 2
YELLOW = 3
CYAN = 4
WHITE = 5
MAGENTA = 6
BLUE = 7

def color_setup():
    curses.start_color()
    curses.use_default_colors()
    curses.init_pair(GREEN, curses.COLOR_GREEN, -1)
    curses.init_pair(RED, curses.COLOR_RED, -1)
    curses.init_pair(YELLOW, curses.COLOR_YELLOW, -1)
    curses.init_pair(CYAN, curses.COLOR_CYAN, -1)
    curses.init_pair(WHITE, curses.COLOR_WHITE, -1)
    curses.init_pair(MAGENTA, curses.COLOR_MAGENTA, -1)
    curses.init_pair(BLUE, curses.COLOR_BLUE, -1)

def safe_add(screen, y, x, char, attr=0):
    h, w = screen.getmaxyx()
    if 0 <= y < h and 0 <= x < w:
        try:
            screen.addch(y, x, char, attr)
        except curses.error:
            pass

def safe_text(screen, y, x, text, attr=0):
    h, w = screen.getmaxyx()
    if 0 <= y < h and 0 <= x < w:
        try:
            screen.addstr(y, x, str(text)[:max(0, w-x-1)], attr)
        except curses.error:
            pass

def load_save():
    try:
        with open(SAVE_FILE, "r") as f:
            return json.load(f)
    except:
        return {"best_days": 0, "best_kills": 0}

def save_game(days, kills):
    data = load_save()
    data["best_days"] = max(days, data.get("best_days", 0))
    data["best_kills"] = max(kills, data.get("best_kills", 0))
    try:
        with open(SAVE_FILE, "w") as f:
            json.dump(data, f, indent=4)
    except:
        pass

# ============================================================
# WORLD GENERATION
# ============================================================

class World:
    def __init__(self):
        self.map = [
            [" " for x in range(WORLD_W)]
            for y in range(WORLD_H)
        ]

        self.buildings = []
        self.safe_tiles = set()
        self.vehicle_spot = (20, 8)

        self.generate_city()

    def generate_city(self):
        # Outer city walls
        for x in range(WORLD_W):
            self.map[0][x] = "#"
            self.map[WORLD_H-1][x] = "#"

        for y in range(WORLD_H):
            self.map[y][0] = "#"
            self.map[y][WORLD_W-1] = "#"

        # Main streets
        for y in [10, 21, 32]:
            for x in range(1, WORLD_W-1):
                self.map[y][x] = "="

        for x in [25, 50, 75]:
            for y in range(1, WORLD_H-1):
                self.map[y][x] = "|"

        # Buildings
        self.add_building(4, 3, 18, 8, True)
        self.add_building(30, 3, 44, 8)
        self.add_building(56, 3, 70, 8)
        self.add_building(80, 3, 95, 8)

        self.add_building(4, 13, 18, 19)
        self.add_building(30, 13, 44, 19)
        self.add_building(56, 13, 70, 19)
        self.add_building(80, 13, 95, 19)

        self.add_building(4, 24, 18, 30)
        self.add_building(30, 24, 44, 30)
        self.add_building(56, 24, 70, 30)
        self.add_building(80, 24, 95, 30)

        # Barricades and abandoned roadblocks
        for x in [8, 9, 10, 40, 41, 65, 66, 90]:
            self.map[10][x] = "+"

        for x in [15, 35, 60, 85]:
            self.map[21][x] = "+"

        for x in [20, 45, 70]:
            self.map[32][x] = "+"

    def add_building(self, x1, y1, x2, y2, safe=False):
        interior = set()

        for y in range(y1, y2+1):
            for x in range(x1, x2+1):
                if x == x1 or x == x2 or y == y1 or y == y2:
                    self.map[y][x] = "#"
                else:
                    self.map[y][x] = "."
                    interior.add((y, x))

        # Front entrance
        door_x = (x1+x2)//2
        self.map[y2][door_x] = "D"

        if safe:
            self.safe_tiles.update(interior)

        self.buildings.append({
            "interior": interior,
            "safe": safe
        })

    def inside_building(self, y, x):
        return self.map[y][x] == "."

    def is_safe(self, y, x):
        return (y, x) in self.safe_tiles

    def blocked(self, y, x):
        if not (0 < y < WORLD_H-1 and 0 < x < WORLD_W-1):
            return True

        return self.map[y][x] in ("#", "+")

# ============================================================
# GAME OBJECTS
# ============================================================

class Zombie:
    def __init__(self, y, x):
        self.y = y
        self.x = x
        self.hp = random.randint(45, 75)
        self.damage = random.randint(3, 8)
        self.attack_timer = 0
        self.alive = True

    def move(self, player, world):
        if not self.alive:
            return

        dy = player.y-self.y
        dx = player.x-self.x

        if abs(dy)+abs(dx) < 13:
            choices = []

            if abs(dy) > abs(dx):
                choices = [(1 if dy > 0 else -1, 0),
                           (0, 1 if dx > 0 else -1)]
            else:
                choices = [(0, 1 if dx > 0 else -1),
                           (1 if dy > 0 else -1, 0)]

            for my, mx in choices:
                ny = self.y+my
                nx = self.x+mx

                # Zombies cannot enter buildings
                if world.blocked(ny, nx):
                    continue
                if world.inside_building(ny, nx):
                    continue

                self.y = ny
                self.x = nx
                break

        else:
            if random.random() < 0.25:
                my, mx = random.choice([
                    (1,0), (-1,0), (0,1), (0,-1)
                ])
                ny, nx = self.y+my, self.x+mx
                if not world.blocked(ny, nx):
                    if not world.inside_building(ny, nx):
                        self.y, self.x = ny, nx

class Vehicle:
    def __init__(self, y, x):
        self.y = y
        self.x = x
        self.fuel = 100
        self.damage = 0
        self.occupied = False

    def drive(self, dy, dx, world, zombies):
        if self.fuel <= 0 or self.damage >= 100:
            return False

        ny = self.y+dy
        nx = self.x+dx

        if world.blocked(ny, nx):
            self.damage += 5
            return False

        if world.inside_building(ny, nx):
            return False

        self.y = ny
        self.x = nx
        self.fuel = max(0, self.fuel-0.15)

        for z in zombies:
            if z.alive and (z.y, z.x) == (ny, nx):
                z.alive = False

        return True

# ============================================================
# MAIN GAME
# ============================================================

class DeadCity:
    def __init__(self):
        self.world = World()

        self.player = type("Player", (), {})()
        self.player.y = 11
        self.player.x = 20
        self.player.hp = 100
        self.player.hunger = 100
        self.player.days = 1
        self.player.kills = 0
        self.player.ammo = 0
        self.player.facing = (0, 1)

        self.inventory = {
            "Pistol": False,
            "Shotgun": False,
            "Rifle": False,
            "SMG": False,
            "Revolver": False
        }

        self.weapon = None
        self.zombies = []
        self.loot = {}
        self.vehicle = Vehicle(11, 22)

        self.message = "WELCOME TO DEAD CITY."
        self.message_timer = 30
        self.tick = 0
        self.game_over = False
        self.running = True

        self.spawn_initial()

    def spawn_initial(self):
        # Initial zombie population
        for i in range(18):
            self.spawn_zombie()

        # Random weapons
        for i in range(13):
            self.spawn_loot()

        # Supplies
        for i in range(12):
            self.spawn_supply()

    def random_street(self):
        for attempt in range(500):
            y = random.randint(2, WORLD_H-3)
            x = random.randint(2, WORLD_W-3)

            if self.world.map[y][x] == " " or self.world.map[y][x] in ("=", "|"):
                if (y, x) != (self.player.y, self.player.x):
                    return y, x

        return 2, 2

    def spawn_zombie(self):
        y, x = self.random_street()
        self.zombies.append(Zombie(y, x))

    def spawn_loot(self):
        y, x = self.random_street()
        kind = random.choice(list(WEAPONS.keys()))
        self.loot[(y, x)] = kind

    def spawn_supply(self):
        y, x = self.random_street()
        self.loot[(y, x)] = random.choice([
            "MEDKIT", "AMMO", "FOOD", "FUEL"
        ])

    def set_message(self, message):
        self.message = message
        self.message_timer = 25

    # --------------------------------------------------------
    # PLAYER MOVEMENT
    # --------------------------------------------------------

    def move_player(self, dy, dx):
        self.player.facing = (dy, dx)

        if self.vehicle.occupied:
            if self.vehicle.drive(dy, dx, self.world, self.zombies):
                self.player.y = self.vehicle.y
                self.player.x = self.vehicle.x
                self.set_message("ENGINE RUNNING. WATCH THE ROAD!")
            else:
                self.set_message("ROAD BLOCKED OR VEHICLE DAMAGED!")
            return

        ny = self.player.y+dy
        nx = self.player.x+dx

        if self.world.blocked(ny, nx):
            self.set_message("BLOCKED!")
            return

        if any(z.alive and (z.y, z.x) == (ny, nx)
               for z in self.zombies):
            self.set_message("A ZOMBIE IS IN YOUR WAY!")
            return

        self.player.y = ny
        self.player.x = nx

        if self.world.is_safe(ny, nx):
            self.set_message("SAFEHOUSE: YOU ARE PROTECTED.")

    # --------------------------------------------------------
    # LOOT
    # --------------------------------------------------------

    def pickup(self):
        pos = (self.player.y, self.player.x)

        if pos not in self.loot:
            self.set_message("NOTHING HERE.")
            return

        item = self.loot.pop(pos)

        if item in WEAPONS:
            self.weapon = item
            self.player.ammo = WEAPONS[item]["ammo"]
            self.inventory[item.title()] = True
            self.set_message("WEAPON FOUND: "+item)

        elif item == "MEDKIT":
            self.player.hp = min(100, self.player.hp+40)
            self.set_message("MEDKIT USED: +40 HEALTH")

        elif item == "AMMO":
            self.player.ammo += 15
            self.set_message("AMMO COLLECTED: +15")

        elif item == "FOOD":
            self.player.hunger = min(100, self.player.hunger+30)
            self.set_message("FOOD COLLECTED.")

        elif item == "FUEL":
            self.vehicle.fuel = min(100, self.vehicle.fuel+25)
            self.set_message("VEHICLE FUEL COLLECTED.")

    # --------------------------------------------------------
    # COMBAT
    # --------------------------------------------------------

    def shoot(self):
        if self.vehicle.occupied:
            self.set_message("EXIT VEHICLE TO USE WEAPONS.")
            return

        if not self.weapon:
            self.set_message("YOU HAVE NO WEAPON!")
            return

        if self.player.ammo <= 0:
            self.set_message("OUT OF AMMO! PRESS R TO RELOAD.")
            return

        self.player.ammo -= 1
        dy, dx = self.player.facing
        max_range = WEAPONS[self.weapon]["range"]
        damage = WEAPONS[self.weapon]["damage"]

        for distance in range(1, max_range+1):
            y = self.player.y+dy*distance
            x = self.player.x+dx*distance

            if self.world.blocked(y, x):
                break

            for z in self.zombies:
                if z.alive and (z.y, z.x) == (y, x):
                    z.hp -= damage
                    self.set_message("HIT! ZOMBIE DAMAGED.")

                    if z.hp <= 0:
                        z.alive = False
                        self.player.kills += 1
                        self.set_message("ZOMBIE ELIMINATED!")

                    return

        self.set_message("SHOT FIRED.")

    def melee(self):
        dy, dx = self.player.facing
        ty = self.player.y+dy
        tx = self.player.x+dx

        for z in self.zombies:
            if z.alive and (z.y, z.x) == (ty, tx):
                z.hp -= 20
                self.set_message("MELEE HIT!")

                if z.hp <= 0:
                    z.alive = False
                    self.player.kills += 1
                    self.set_message("ZOMBIE ELIMINATED!")

                return

        self.set_message("YOU SWUNG AT NOTHING!")

    def reload(self):
        if not self.weapon:
            self.set_message("NO WEAPON EQUIPPED.")
        else:
            self.player.ammo = WEAPONS[self.weapon]["ammo"]
            self.set_message("WEAPON RELOADED.")

    # --------------------------------------------------------
    # VEHICLE
    # --------------------------------------------------------

    def vehicle_action(self):
        if self.vehicle.occupied:
            self.vehicle.occupied = False
            self.player.y = self.vehicle.y
            self.player.x = self.vehicle.x
            self.set_message("YOU EXITED THE VEHICLE.")
            return

        distance = abs(self.player.y-self.vehicle.y) + \
                   abs(self.player.x-self.vehicle.x)

        if distance <= 1:
            self.vehicle.occupied = True
            self.player.y = self.vehicle.y
            self.player.x = self.vehicle.x
            self.set_message("VEHICLE STARTED! DRIVE!")
        else:
            self.set_message("GET CLOSER TO THE VEHICLE.")

    # --------------------------------------------------------
    # ZOMBIE AI
    # --------------------------------------------------------

    def zombie_turn(self):
        if self.world.is_safe(self.player.y, self.player.x):
            return

        if self.vehicle.occupied:
            return

        for z in self.zombies:
            if not z.alive:
                continue

            distance = abs(z.y-self.player.y) + abs(z.x-self.player.x)

            if distance <= 1:
                self.player.hp -= z.damage
                self.set_message("ZOMBIE ATTACK! -" + str(z.damage))

            else:
                z.move(self.player, self.world)

    # --------------------------------------------------------
    # TIME AND SURVIVAL
    # --------------------------------------------------------

    def survival_tick(self):
        self.tick += 1

        if self.tick % 150 == 0:
            self.player.hunger = max(0, self.player.hunger-1)

        if self.player.hunger == 0 and self.tick % 20 == 0:
            self.player.hp -= 1

        if self.tick % 500 == 0:
            self.player.days += 1
            self.spawn_zombie()
            self.spawn_loot()
            self.set_message("A NEW DAY BEGINS. MORE ZOMBIES!")

        if self.tick % 5 == 0:
            self.zombie_turn()

        if self.tick % 90 == 0 and len(self.zombies) < 35:
            self.spawn_zombie()

        if self.message_timer > 0:
            self.message_timer -= 1

        if self.player.hp <= 0:
            self.player.hp = 0
            self.game_over = True
            save_game(self.player.days, self.player.kills)

    # --------------------------------------------------------
    # INPUT
    # --------------------------------------------------------

    def handle_key(self, key):
        moves = {
            curses.KEY_UP: (-1, 0),
            curses.KEY_DOWN: (1, 0),
            curses.KEY_LEFT: (0, -1),
            curses.KEY_RIGHT: (0, 1),
            ord("w"): (-1, 0),
            ord("s"): (1, 0),
            ord("a"): (0, -1),
            ord("d"): (0, 1)
        }

        if key in moves:
            dy, dx = moves[key]
            self.move_player(dy, dx)

        elif key in (ord("e"), ord("E")):
            self.vehicle_action()

        elif key in (ord("f"), ord("F")):
            self.shoot()

        elif key in (ord("r"), ord("R")):
            self.reload()

        elif key == ord(" "):
            self.melee()

        elif key in (ord("g"), ord("G")):
            self.pickup()

        elif key in (ord("q"), ord("Q")):
            self.running = False

    # --------------------------------------------------------
    # RENDERING
    # --------------------------------------------------------

    def tile_display(self, y, x):
        tile = self.world.map[y][x]

        if tile == "#":
            return "#", curses.color_pair(WHITE) | curses.A_BOLD
        if tile == "+":
            return "+", curses.color_pair(RED) | curses.A_BOLD
        if tile == "D":
            return "D", curses.color_pair(YELLOW)
        if tile == ".":
            if self.world.is_safe(y, x):
                return ".", curses.color_pair(GREEN)
            return ".", curses.color_pair(WHITE)
        if tile == "=" or tile == "|":
            return tile, curses.color_pair(CYAN)

        return " ", 0

    def draw(self, screen, cache):
        h, w = screen.getmaxyx()

        if h < 14 or w < 35:
            safe_text(screen, h//2, 1, "ENLARGE YOUR TERMINAL",
                      curses.color_pair(RED))
            screen.noutrefresh()
            curses.doupdate()
            return cache

        # Camera follows player
        view_h = h-6
        view_w = w-2

        camera_y = max(0, min(
            WORLD_H-view_h,
            self.player.y-view_h//2
        ))

        camera_x = max(0, min(
            WORLD_W-view_w,
            self.player.x-view_w//2
        ))

        new_cache = {}

        # HUD
        weapon_name = self.weapon or "NONE"

        hud = (
            f" DEAD CITY | HP:{self.player.hp:3} "
            f"FOOD:{self.player.hunger:3} "
            f"DAY:{self.player.days} "
            f"KILLS:{self.player.kills} "
        )

        hud2 = (
            f" WEAPON:{weapon_name} "
            f"AMMO:{self.player.ammo} "
            f"FUEL:{int(self.vehicle.fuel)} "
            f"CAR DMG:{self.vehicle.damage}% "
        )

        new_cache[(0, 0)] = (hud[:w-1], curses.color_pair(GREEN) | curses.A_BOLD)
        new_cache[(1, 0)] = (hud2[:w-1], curses.color_pair(CYAN) | curses.A_BOLD)

        for sy in range(view_h):
            wy = camera_y+sy
            for sx in range(view_w):
                wx = camera_x+sx

                char, attr = self.tile_display(wy, wx)

                if (wy, wx) in self.loot:
                    item = self.loot[(wy, wx)]
                    if item in WEAPONS:
                        char, attr = "G", curses.color_pair(YELLOW) | curses.A_BOLD
                    elif item == "MEDKIT":
                        char, attr = "+", curses.color_pair(GREEN) | curses.A_BOLD
                    elif item == "AMMO":
                        char, attr = "A", curses.color_pair(CYAN)
                    elif item == "FOOD":
                        char, attr = "F", curses.color_pair(YELLOW)
                    elif item == "FUEL":
                        char, attr = "U", curses.color_pair(MAGENTA)

                if (wy, wx) == (self.vehicle.y, self.vehicle.x):
                    char = "V"
                    attr = curses.color_pair(YELLOW) | curses.A_BOLD

                for z in self.zombies:
                    if z.alive and (z.y, z.x) == (wy, wx):
                        char = "Z"
                        attr = curses.color_pair(RED) | curses.A_BOLD
                        break

                if (wy, wx) == (self.player.y, self.player.x):
                    char = "@" if not self.vehicle.occupied else "V"
                    attr = curses.color_pair(GREEN) | curses.A_BOLD

                new_cache[(sy+2, sx+1)] = (char, attr)

        # Status and controls
        safe = self.world.is_safe(self.player.y, self.player.x)
        zone = "SAFEHOUSE" if safe else "DANGER ZONE"

        status = self.message if self.message_timer > 0 else zone
        new_cache[(h-3, 1)] = (
            status[:w-2],
            curses.color_pair(GREEN if safe else YELLOW) | curses.A_BOLD
        )

        controls = "WASD/ARROWS MOVE | G LOOT | F FIRE | SPACE MELEE"
        new_cache[(h-2, 1)] = (
            controls[:w-2], curses.color_pair(CYAN)
        )

        controls2 = "E VEHICLE | R RELOAD | Q QUIT"
        new_cache[(h-1, 1)] = (
            controls2[:w-2], curses.color_pair(WHITE)
        )

        # Update only changed screen areas
        for (y, x), (text, attr) in new_cache.items():
            if cache.get((y, x)) != (text, attr):
                safe_text(screen, y, x, text, attr)

        # Clear old characters that disappeared
        for (y, x), old in cache.items():
            if (y, x) not in new_cache:
                if y < h and x < w:
                    safe_add(screen, y, x, " ")

        screen.noutrefresh()
        curses.doupdate()

        return new_cache

# ============================================================
# TITLE SCREEN
# ============================================================

def title_screen(screen):
    screen.clear()
    h, w = screen.getmaxyx()

    lines = [
        "############################################",
        "#                                          #",
        "#          D E A D   C I T Y               #",
        "#                                          #",
        "#            LAST SURVIVOR                #",
        "#                                          #",
        "############################################"
    ]

    start = max(1, h//2-7)

    for i, line in enumerate(lines):
        x = max(0, (w-len(line))//2)
        safe_text(screen, start+i, x, line,
                  curses.color_pair(RED) | curses.A_BOLD)

    instructions = [
        "THE CITY HAS FALLEN.",
        "THE STREETS BELONG TO THE DEAD.",
        "",
        "FIND WEAPONS. FIND SHELTER.",
        "FIND A VEHICLE. SURVIVE.",
        "",
        "WASD / ARROWS TO MOVE",
        "G = PICK UP LOOT",
        "E = ENTER / EXIT VEHICLE",
        "F = FIRE | R = RELOAD",
        "SPACE = MELEE",
        "",
        "PRESS ENTER TO START"
    ]

    for i, line in enumerate(instructions):
        x = max(0, (w-len(line))//2)
        color = GREEN if i == len(instructions)-1 else CYAN
        safe_text(screen, start+9+i, x, line,
                  curses.color_pair(color) | curses.A_BOLD)

    screen.refresh()

    while True:
        key = screen.getch()
        if key in (10, 13, curses.KEY_ENTER, ord(" ")):
            return True
        if key in (ord("q"), ord("Q")):
            return False

def game_over_screen(screen, game):
    screen.clear()
    h, w = screen.getmaxyx()

    messages = [
        "YOU DID NOT SURVIVE.",
        "",
        f"DAYS SURVIVED: {game.player.days}",
        f"ZOMBIES ELIMINATED: {game.player.kills}",
        "",
        "THE CITY CLAIMS ANOTHER SURVIVOR.",
        "",
        "PRESS R TO PLAY AGAIN",
        "PRESS Q TO QUIT"
    ]

    for i, line in enumerate(messages):
        x = max(0, (w-len(line))//2)
        safe_text(screen, h//2-5+i, x, line,
                  curses.color_pair(RED) | curses.A_BOLD)

    screen.refresh()

    while True:
        key = screen.getch()
        if key in (ord("r"), ord("R")):
            return True
        if key in (ord("q"), ord("Q"), 27):
            return False

# ============================================================
# MAIN LOOP
# ============================================================

def main(screen):
    curses.curs_set(0)
    screen.keypad(True)
    screen.nodelay(False)
    color_setup()

    while True:
        if not title_screen(screen):
            break

        game = DeadCity()
        cache = {}

        screen.nodelay(True)
        screen.timeout(80)

        while game.running and not game.game_over:
            key = screen.getch()

            if key != -1:
                game.handle_key(key)

            game.survival_tick()
            cache = game.draw(screen, cache)

        screen.nodelay(False)

        if game.game_over:
            if not game_over_screen(screen, game):
                break
        else:
            save_game(game.player.days, game.player.kills)
            break

if __name__ == "__main__":
    try:
        curses.wrapper(main)
    except KeyboardInterrupt:
        pass
