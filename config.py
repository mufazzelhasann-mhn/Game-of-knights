BOARD_SIZE = 800
PANEL_WIDTH = 260
BOARD_X = PANEL_WIDTH
RIGHT_PANEL_X = BOARD_X + BOARD_SIZE
WIDTH = BOARD_SIZE + PANEL_WIDTH * 2
HEIGHT = BOARD_SIZE
ROWS = 8
COLS = 8
SQUARE_SIZE = BOARD_SIZE // COLS
FPS = 60

WHITE = (245, 247, 250)
INK = (31, 41, 55)
MUTED = (107, 114, 128)
PANEL = (249, 250, 251)
BORDER = (209, 213, 219)
BUTTON = (255, 255, 255)
BUTTON_HOVER = (243, 244, 246)
ACCENT = (37, 99, 235)
GREEN = (22, 163, 74)
RED = (220, 38, 38)
BLUE = (37, 99, 235)
GOLD = (234, 179, 8)
CYAN = (6, 182, 212)
SHADOW = (15, 23, 42)

VIEW_MODES = ["2D", "3D", "Auto"]

UI_THEMES = [
    {
        "name": "Light",
        "background": WHITE,
        "panel": PANEL,
        "surface": WHITE,
        "ink": INK,
        "muted": MUTED,
        "border": BORDER,
        "button": BUTTON,
        "button_hover": BUTTON_HOVER,
        "accent": ACCENT,
        "danger": RED,
        "info": BLUE,
        "hint": CYAN,
    },
    {
        "name": "Dark",
        "background": (17, 24, 39),
        "panel": (31, 41, 55),
        "surface": (55, 65, 81),
        "ink": (243, 244, 246),
        "muted": (156, 163, 175),
        "border": (75, 85, 99),
        "button": (55, 65, 81),
        "button_hover": (75, 85, 99),
        "accent": (96, 165, 250),
        "danger": (248, 113, 113),
        "info": (147, 197, 253),
        "hint": (34, 211, 238),
    },
]

BOARD_THEMES = [
    {"name": "Classic", "light": (240, 217, 181), "dark": (181, 136, 99)},
    {"name": "Ocean", "light": (218, 232, 252), "dark": (74, 112, 165)},
    {"name": "Forest", "light": (233, 245, 218), "dark": (91, 140, 90)},
    {"name": "Graphite", "light": (226, 232, 240), "dark": (100, 116, 139)},
    {"name": "Rose", "light": (255, 228, 230), "dark": (190, 92, 118)},
    {"name": "Aurora", "light": (221, 252, 231), "dark": (24, 117, 127), "accent": (45, 212, 191), "animated": True, "pulse": 12},
    {"name": "Volcano", "light": (255, 237, 213), "dark": (153, 52, 42), "accent": (248, 113, 113), "animated": True, "pulse": 10},
    {"name": "Royal", "light": (237, 233, 254), "dark": (88, 80, 141), "accent": (216, 180, 254), "animated": True, "pulse": 11},
    {"name": "Glacier", "light": (224, 242, 254), "dark": (55, 130, 169), "accent": (125, 211, 252), "animated": True, "pulse": 13},
    {"name": "Neon", "light": (229, 231, 235), "dark": (30, 41, 59), "accent": (34, 211, 238), "animated": True, "pulse": 14},
    {"name": "Marble", "light": (250, 250, 249), "dark": (120, 113, 108), "accent": (168, 162, 158), "animated": True, "pulse": 8},
    {"name": "Sunset", "light": (254, 243, 199), "dark": (194, 65, 12), "accent": (251, 146, 60), "animated": True, "pulse": 12},
]
