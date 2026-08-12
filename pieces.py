import chess
import pygame

from config import SQUARE_SIZE


PIECE_SET_OPTIONS = [
    {"name": "Neo", "suffix": "2"},
    {"name": "Classic", "suffix": ""},
    {"name": "Blue Steel", "suffix": "2", "white_tint": (218, 236, 255), "black_tint": (88, 121, 174), "lift": 28},
    {"name": "Royal Gold", "suffix": "2", "white_tint": (255, 242, 199), "black_tint": (138, 95, 45), "lift": 34},
    {"name": "Emerald", "suffix": "2", "white_tint": (224, 255, 235), "black_tint": (50, 132, 100), "lift": 30},
]

PIECE_KEYS = [
    "wp", "wr", "wn", "wb", "wq", "wk",
    "bp", "br", "bn", "bb", "bq", "bk",
]


def piece_filename(piece, suffix):
    return f"assets/images/{piece}{suffix}.png" if suffix else f"assets/images/{piece}.png"


def tint_image(image, tint, lift=0):
    if not tint:
        return image

    tinted = image.copy()
    multiplier = pygame.Surface(tinted.get_size(), pygame.SRCALPHA)
    multiplier.fill((*tint, 255))
    tinted.blit(multiplier, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)

    if lift:
        glow = pygame.Surface(tinted.get_size(), pygame.SRCALPHA)
        glow.fill((int(tint[0] * lift / 255), int(tint[1] * lift / 255), int(tint[2] * lift / 255), 0))
        tinted.blit(glow, (0, 0), special_flags=pygame.BLEND_RGBA_ADD)

    return tinted


def load_images(piece_set_index=0):
    piece_set = PIECE_SET_OPTIONS[piece_set_index % len(PIECE_SET_OPTIONS)]
    images = {}

    for piece in PIECE_KEYS:
        filename = piece_filename(piece, piece_set["suffix"])
        try:
            image = pygame.image.load(filename).convert_alpha()
        except (pygame.error, FileNotFoundError):
            image = pygame.image.load(f"assets/images/{piece}.png").convert_alpha()

        tint = piece_set.get("white_tint") if piece.startswith("w") else piece_set.get("black_tint")
        image = tint_image(image, tint, piece_set.get("lift", 0))
        images[piece] = pygame.transform.smoothscale(image, (SQUARE_SIZE, SQUARE_SIZE))

    return images


def draw_pieces(surface, chess_board, images, square_to_screen, is_3d):
    squares = sorted(chess.SQUARES, key=lambda value: square_to_screen(value)[1])
    for square in squares:
        piece = chess_board.piece_at(square)
        if not piece:
            continue

        symbol = piece.symbol()
        color = "w" if symbol.isupper() else "b"
        key = color + symbol.lower()
        col, row = square_to_screen(square)
        x = col * SQUARE_SIZE
        y = row * SQUARE_SIZE

        if is_3d:
            shadow = pygame.Surface((SQUARE_SIZE, SQUARE_SIZE), pygame.SRCALPHA)
            pygame.draw.ellipse(shadow, (0, 0, 0, 88), (14, 72, 72, 18))
            surface.blit(shadow, (x, y + 4))
            piece_size = int(SQUARE_SIZE * 0.9)
            piece_image = pygame.transform.smoothscale(images[key], (piece_size, piece_size))
            piece_x = x + (SQUARE_SIZE - piece_size) // 2
            piece_y = y + SQUARE_SIZE - piece_size - 10
            surface.blit(piece_image, (piece_x, piece_y))
            continue

        surface.blit(images[key], (x, y))
