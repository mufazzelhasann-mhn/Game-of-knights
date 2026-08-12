import chess
import math
import pygame

from config import (
    BOARD_SIZE,
    COLS,
    CYAN,
    GOLD,
    GREEN,
    INK,
    ROWS,
    SHADOW,
    SQUARE_SIZE,
    WHITE,
)
from utils import draw_text


def shade_color(color, amount):
    return tuple(max(0, min(255, value + amount)) for value in color)


def animated_color(color, row, col, pulse):
    wave = math.sin(pygame.time.get_ticks() * 0.004 + row * 0.7 + col * 0.45)
    return shade_color(color, int(wave * pulse))


def draw_theme_animation(surface, theme):
    if not theme.get("animated"):
        return

    accent = theme.get("accent", CYAN)
    overlay = pygame.Surface((BOARD_SIZE, BOARD_SIZE), pygame.SRCALPHA)
    phase = (pygame.time.get_ticks() * 0.12) % (BOARD_SIZE + 260) - 260
    for offset in range(-BOARD_SIZE, BOARD_SIZE * 2, 220):
        start = (int(phase + offset), 0)
        end = (int(phase + offset + BOARD_SIZE // 2), BOARD_SIZE)
        pygame.draw.line(overlay, (*accent, 32), start, end, 5)
        pygame.draw.line(overlay, (*WHITE, 18), (start[0] + 18, 0), (end[0] + 18, BOARD_SIZE), 2)
    surface.blit(overlay, (0, 0))


def square_to_screen(square, board_flipped):
    file_index = chess.square_file(square)
    rank_index = chess.square_rank(square)

    if board_flipped:
        return 7 - file_index, rank_index

    return file_index, 7 - rank_index


def screen_to_square(pos, board_flipped):
    x, y = pos
    if x < 0 or x >= BOARD_SIZE or y < 0 or y >= BOARD_SIZE:
        return None

    col = x // SQUARE_SIZE
    row = y // SQUARE_SIZE

    if board_flipped:
        file_index = 7 - col
        rank_index = row
    else:
        file_index = col
        rank_index = 7 - row

    return chess.square(file_index, rank_index)


def draw_board(surface, theme, is_3d):
    if is_3d:
        pygame.draw.rect(surface, SHADOW, (16, 18, BOARD_SIZE, BOARD_SIZE), border_radius=6)

    pulse = theme.get("pulse", 0) if theme.get("animated") else 0
    for row in range(ROWS):
        for col in range(COLS):
            base_color = theme["light"] if (row + col) % 2 == 0 else theme["dark"]
            if pulse:
                base_color = animated_color(base_color, row, col, pulse)
            color = shade_color(base_color, 8 if is_3d and row < 4 else 0)
            rect = (col * SQUARE_SIZE, row * SQUARE_SIZE, SQUARE_SIZE, SQUARE_SIZE)
            pygame.draw.rect(surface, color, rect)

            if is_3d:
                pygame.draw.line(
                    surface,
                    shade_color(base_color, -38),
                    (col * SQUARE_SIZE, (row + 1) * SQUARE_SIZE - 1),
                    ((col + 1) * SQUARE_SIZE, (row + 1) * SQUARE_SIZE - 1),
                    2,
                )
                pygame.draw.line(
                    surface,
                    shade_color(base_color, 28),
                    (col * SQUARE_SIZE, row * SQUARE_SIZE),
                    ((col + 1) * SQUARE_SIZE, row * SQUARE_SIZE),
                    1,
                )

    draw_theme_animation(surface, theme)

    if is_3d:
        pygame.draw.rect(surface, shade_color(theme["dark"], -45), (0, BOARD_SIZE - 12, BOARD_SIZE, 12))
        pygame.draw.rect(surface, shade_color(theme["dark"], -60), (BOARD_SIZE - 12, 0, 12, BOARD_SIZE))


def draw_coordinates(surface, board_flipped, font):
    for square in chess.SQUARES:
        file_index = chess.square_file(square)
        rank_index = chess.square_rank(square)
        col, row = square_to_screen(square, board_flipped)

        text = ""
        if (not board_flipped and file_index == 0) or (board_flipped and file_index == 7):
            text += str(rank_index + 1)
        if (not board_flipped and rank_index == 0) or (board_flipped and rank_index == 7):
            text += chess.FILE_NAMES[file_index]

        if text:
            color = WHITE if (row + col) % 2 else INK
            draw_text(surface, text, font, color, (col * SQUARE_SIZE + 6, row * SQUARE_SIZE + 5))


def draw_help_move(surface, help_move, board_flipped):
    if not help_move:
        return

    from_col, from_row = square_to_screen(help_move.from_square, board_flipped)
    to_col, to_row = square_to_screen(help_move.to_square, board_flipped)
    from_rect = pygame.Rect(from_col * SQUARE_SIZE + 8, from_row * SQUARE_SIZE + 8, SQUARE_SIZE - 16, SQUARE_SIZE - 16)
    to_rect = pygame.Rect(to_col * SQUARE_SIZE + 8, to_row * SQUARE_SIZE + 8, SQUARE_SIZE - 16, SQUARE_SIZE - 16)

    pygame.draw.rect(surface, CYAN, from_rect, 5, border_radius=8)
    pygame.draw.rect(surface, CYAN, to_rect, 5, border_radius=8)
    pygame.draw.line(surface, CYAN, from_rect.center, to_rect.center, 6)
    pygame.draw.circle(surface, CYAN, to_rect.center, 13)


def draw_selection(surface, chess_board, selected_square, last_ai_move, highlight_legal_moves, legal_targets, board_flipped):
    if last_ai_move:
        for square in (last_ai_move.from_square, last_ai_move.to_square):
            col, row = square_to_screen(square, board_flipped)
            overlay = pygame.Surface((SQUARE_SIZE, SQUARE_SIZE), pygame.SRCALPHA)
            overlay.fill((*GOLD, 70))
            surface.blit(overlay, (col * SQUARE_SIZE, row * SQUARE_SIZE))

    if selected_square is None:
        return

    col, row = square_to_screen(selected_square, board_flipped)
    pygame.draw.rect(
        surface,
        GREEN,
        (col * SQUARE_SIZE + 4, row * SQUARE_SIZE + 4, SQUARE_SIZE - 8, SQUARE_SIZE - 8),
        5,
        border_radius=4,
    )

    if not highlight_legal_moves:
        return

    for target in legal_targets:
        target_col, target_row = square_to_screen(target, board_flipped)
        center = (
            target_col * SQUARE_SIZE + SQUARE_SIZE // 2,
            target_row * SQUARE_SIZE + SQUARE_SIZE // 2,
        )
        if chess_board.piece_at(target):
            pygame.draw.circle(surface, GREEN, center, 36, 6)
        else:
            pygame.draw.circle(surface, GREEN, center, 13)
