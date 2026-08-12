import json
import os
import random
import subprocess
import sys
import threading
import time
from pathlib import Path

import chess
import pygame

from ai import DIFFICULTIES, ai_move, suggestion_ai_move
from board import (
    draw_board as draw_chess_board,
    draw_coordinates,
    draw_help_move,
    draw_selection,
    screen_to_square as screen_to_chess_square,
    square_to_screen as chess_square_to_screen,
)
from config import (
    BOARD_SIZE,
    BOARD_THEMES,
    FPS,
    HEIGHT,
    PANEL_WIDTH,
    SQUARE_SIZE,
    UI_THEMES,
    VIEW_MODES,
    WIDTH,
)
from openai_chat import chat_with_opponent
from pieces import PIECE_SET_OPTIONS, draw_pieces, load_images
from utils import Button, draw_text, load_sounds


MUSIC_LIBRARY_FILE = Path(__file__).with_name("music_library.json")
MATCH_HISTORY_FILE = Path(__file__).with_name("match_history.json")
MENU_BACKGROUND_FILE = Path(__file__).parent / "assets" / "images" / "background.png"
MUSIC_END_EVENT = pygame.USEREVENT + 1
MAX_SONGS = 20
HISTORY_DAYS = 7
COLLAPSED_PANEL_WIDTH = 42
MUSIC_LIST_VISIBLE_ROWS = 2
CAPTURE_ICON_SIZE = 24
CAPTURE_SIDEBAR_ICON_SIZE = 42
CHAT_MAX_CHARS = 140
UI_THEME_MODES = ["Light", "Dark", "Auto"]
LEVEL_ICON_KEYS = ["wp", "wn", "wb", "wr", "wq", "wk"]
LEVEL_OPTIONS = [
    {"name": difficulty["name"], "kind": "ai", "difficulty": index}
    for index, difficulty in enumerate(DIFFICULTIES)
] + [{"name": "Two Player", "kind": "human", "difficulty": None}]


pygame.init()
try:
    pygame.mixer.init()
except pygame.error:
    pass

if pygame.mixer.get_init():
    pygame.mixer.music.set_endevent(MUSIC_END_EVENT)

screen = pygame.display.set_mode((WIDTH, HEIGHT))
pygame.display.set_caption("Chess AI")
clock = pygame.time.Clock()

font_tiny = pygame.font.SysFont(None, 20)
font_small = pygame.font.SysFont(None, 24)
font_medium = pygame.font.SysFont(None, 32)
font_large = pygame.font.SysFont(None, 48)
font_title = pygame.font.SysFont(None, 72)

images = {}
captured_images = {}
captured_sidebar_images = {}
level_images = {}


def rebuild_piece_surfaces(piece_set_index=0):
    global images, captured_images, captured_sidebar_images, level_images

    images = load_images(piece_set_index)
    captured_images = {
        key: pygame.transform.smoothscale(image, (CAPTURE_ICON_SIZE, CAPTURE_ICON_SIZE))
        for key, image in images.items()
    }
    captured_sidebar_images = {
        key: pygame.transform.smoothscale(image, (CAPTURE_SIDEBAR_ICON_SIZE, CAPTURE_SIDEBAR_ICON_SIZE))
        for key, image in images.items()
    }
    level_images = {
        key: pygame.transform.smoothscale(images[key], (88, 88))
        for key in LEVEL_ICON_KEYS
    }


rebuild_piece_surfaces()


def load_menu_background():
    try:
        return pygame.image.load(MENU_BACKGROUND_FILE).convert_alpha()
    except (pygame.error, FileNotFoundError):
        return None


menu_background = load_menu_background()
sounds = load_sounds()


def piece_image_key(piece):
    symbol = piece.symbol()
    color = "w" if symbol.isupper() else "b"
    return color + symbol.lower()


def clip_text(text, font, max_width):
    if font.size(text)[0] <= max_width:
        return text

    suffix = "..."
    clipped = text
    while clipped and font.size(clipped + suffix)[0] > max_width:
        clipped = clipped[:-1]
    return clipped + suffix if clipped else suffix


def wrap_text(text, font, max_width, max_lines=None):
    words = text.split()
    if not words:
        return [""]

    lines = []
    current = words[0]
    for word in words[1:]:
        candidate = f"{current} {word}"
        if font.size(candidate)[0] <= max_width:
            current = candidate
        else:
            lines.append(current)
            current = word
            if max_lines and len(lines) == max_lines:
                break

    if not max_lines or len(lines) < max_lines:
        lines.append(current)

    if max_lines and len(lines) > max_lines:
        lines = lines[:max_lines]

    if max_lines and len(lines) == max_lines:
        lines[-1] = clip_text(lines[-1], font, max_width)
    return lines


def draw_slider_icon(surface, rect, color):
    knob_offsets = (22, 10, 28)
    for index, y_offset in enumerate((12, 21, 30)):
        y = rect.y + y_offset
        pygame.draw.line(surface, color, (rect.x + 10, y), (rect.right - 10, y), 3)
        pygame.draw.circle(surface, color, (rect.x + knob_offsets[index], y), 5)


def draw_soft_panel(surface, rect, colors, alpha=218):
    panel = pygame.Surface(rect.size, pygame.SRCALPHA)
    panel.fill((*colors["surface"], alpha))
    surface.blit(panel, rect.topleft)
    pygame.draw.rect(surface, colors["border"], rect, 1, border_radius=8)


def draw_clipped_text(surface, text, font, color, pos, max_width):
    draw_text(surface, clip_text(text, font, max_width), font, color, pos)


SYSTEM_THEME_CACHE = {"checked_at": 0.0, "dark": False}


def system_prefers_dark():
    now = time.monotonic()
    if now - SYSTEM_THEME_CACHE["checked_at"] < 5:
        return SYSTEM_THEME_CACHE["dark"]

    dark = False
    if sys.platform == "darwin":
        try:
            result = subprocess.run(
                ["defaults", "read", "-g", "AppleInterfaceStyle"],
                capture_output=True,
                text=True,
                timeout=0.25,
                check=False,
            )
            dark = "Dark" in result.stdout
        except (OSError, subprocess.SubprocessError):
            dark = False

    SYSTEM_THEME_CACHE["checked_at"] = now
    SYSTEM_THEME_CACHE["dark"] = dark
    return dark


def format_time(milliseconds):
    seconds = max(0, int(milliseconds // 1000))
    minutes, seconds = divmod(seconds, 60)
    return f"{minutes:02d}:{seconds:02d}"


class ChessGame:
    def __init__(self):
        self.state = "menu"
        self.board = chess.Board()
        self.selected_square = None
        self.level_index = 0
        self.difficulty_index = 0
        self.theme_index = 0
        self.piece_set_index = 0
        self.ui_theme_mode_index = 0
        self.player_color_choice = chess.WHITE
        self.player_color = chess.WHITE
        self.board_flipped = False
        self.highlight_legal_moves = True
        self.view_mode_index = 0
        self.sound_enabled = True
        self.active_panel = "settings"
        self.menu_settings_open = False
        self.message = "Choose your level"
        self.last_ai_move = None
        self.help_move = None
        self.help_thinking = False
        self.ai_thinking = False
        self.move_log = []
        self.buttons = []
        self.chat_messages = [("AI", "I am ready when you are.")]
        self.chat_input = ""
        self.chat_active = False
        self.chat_thinking = False
        self.chat_input_rect = pygame.Rect(0, 0, 0, 0)
        self.music_library = self.load_music_library()
        self.music_index = 0
        self.music_playing = False
        self.music_paused = False
        self.music_status = "Add songs to start." if not self.music_library else "Music ready."
        self.music_slider_rect = pygame.Rect(0, 0, 0, 0)
        self.music_scrubbing = False
        self.music_track_length_ms = 0
        self.music_start_offset_ms = 0
        self.move_history_scroll = 0
        self.move_history_rect = pygame.Rect(0, 0, 0, 0)
        self.capture_pages = {}
        self.clock_enabled = False
        self.clock_minutes = 5
        self.clock_times = {chess.WHITE: self.clock_duration_seconds(), chess.BLACK: self.clock_duration_seconds()}
        self.clock_last_tick = None
        self.left_sidebar_open = True
        self.right_sidebar_open = True
        self.game_recorded = False
        self.match_history = self.load_match_history()
        self.history_scroll = 0
        self.history_rect = pygame.Rect(0, 0, 0, 0)
        self.selected_history_id = None
        self.history_detail_scroll = 0
        self.history_detail_rect = pygame.Rect(0, 0, 0, 0)
        self.menu_confirm_open = False
        self.paused_games = {}
        self.music_list_open = False
        self.music_list_scroll = 0
        self.music_list_rect = pygame.Rect(0, 0, 0, 0)
        self.music_remove_confirm = False
        self.music_remove_index = None

    def ui_theme_mode(self):
        return UI_THEME_MODES[self.ui_theme_mode_index]

    def active_ui_theme_index(self):
        if self.ui_theme_mode() == "Auto":
            return 1 if system_prefers_dark() else 0
        return 1 if self.ui_theme_mode() == "Dark" else 0

    def ui_theme_label(self):
        if self.ui_theme_mode() == "Auto":
            detected = "Dark" if self.active_ui_theme_index() == 1 else "Light"
            return f"Auto ({detected})"
        return self.ui_theme_mode()

    def colors(self):
        return UI_THEMES[self.active_ui_theme_index()]

    def make_button(self, rect, text, callback, selected=False):
        return Button(rect, text, callback, selected=selected, colors=self.colors())

    def left_panel_width(self):
        return PANEL_WIDTH if self.left_sidebar_open else COLLAPSED_PANEL_WIDTH

    def right_panel_width(self):
        return PANEL_WIDTH if self.right_sidebar_open else COLLAPSED_PANEL_WIDTH

    def layout_positions(self):
        visible_width = self.left_panel_width() + BOARD_SIZE + self.right_panel_width()
        start_x = max(0, (WIDTH - visible_width) // 2)
        board_x = start_x + self.left_panel_width()
        right_x = board_x + BOARD_SIZE
        return start_x, board_x, right_x

    def board_x(self):
        return self.layout_positions()[1]

    def right_panel_x(self):
        return self.layout_positions()[2]

    def is_two_player(self):
        return LEVEL_OPTIONS[self.level_index]["kind"] == "human"

    def select_level(self, index):
        self.level_index = index
        option = LEVEL_OPTIONS[index]
        if option["kind"] == "ai":
            self.difficulty_index = option["difficulty"]

    def choose_level(self, index):
        self.select_level(index)
        if self.has_paused_game(index):
            self.start_selected_game()

    def paused_game_key(self, index=None):
        return str(self.level_index if index is None else index)

    def has_paused_game(self, index=None):
        return self.paused_game_key(index) in self.paused_games

    def level_name(self):
        return LEVEL_OPTIONS[self.level_index]["name"]

    def active_manual_color(self):
        return self.board.turn if self.is_two_player() else self.player_color

    def current_move_actor(self):
        if self.is_two_player():
            return "white" if self.board.turn == chess.WHITE else "black"
        return "player"

    def serialize_move_log(self):
        moves = []
        for move, actor, captured_piece, san in self.move_log:
            moves.append(
                {
                    "uci": move.uci(),
                    "actor": actor,
                    "captured": captured_piece.symbol() if captured_piece else None,
                    "san": san,
                }
            )
        return moves

    def captured_piece_on_board(self, board, move):
        if not board.is_capture(move):
            return None

        if board.is_en_passant(move):
            capture_square = chess.square(chess.square_file(move.to_square), chess.square_rank(move.from_square))
            return board.piece_at(capture_square)

        return board.piece_at(move.to_square)

    def restore_move_log(self, saved_moves):
        board = chess.Board()
        restored_moves = []
        last_ai_move = None

        for item in saved_moves:
            try:
                move = chess.Move.from_uci(item["uci"])
            except (KeyError, ValueError):
                continue

            if move not in board.legal_moves:
                continue

            actor = item.get("actor", "player")
            captured_symbol = item.get("captured")
            captured_piece = chess.Piece.from_symbol(captured_symbol) if captured_symbol else self.captured_piece_on_board(board, move)
            san = item.get("san") or board.san(move)
            board.push(move)
            restored_moves.append((move, actor, captured_piece, san))
            if actor == "ai":
                last_ai_move = move

        return board, restored_moves, last_ai_move

    def save_paused_game(self):
        if not self.move_log:
            return

        self.update_clock()
        self.paused_games[self.paused_game_key()] = {
            "level_index": self.level_index,
            "difficulty_index": self.difficulty_index,
            "theme_index": self.theme_index,
            "piece_set_index": self.piece_set_index,
            "ui_theme_mode_index": self.ui_theme_mode_index,
            "player_color_choice": self.player_color_choice,
            "player_color": self.player_color,
            "board_flipped": self.board_flipped,
            "highlight_legal_moves": self.highlight_legal_moves,
            "view_mode_index": self.view_mode_index,
            "sound_enabled": self.sound_enabled,
            "active_panel": self.active_panel,
            "left_sidebar_open": self.left_sidebar_open,
            "right_sidebar_open": self.right_sidebar_open,
            "clock_enabled": self.clock_enabled,
            "clock_minutes": self.clock_minutes,
            "clock_times": self.clock_times.copy(),
            "move_log": self.serialize_move_log(),
            "last_ai_move": self.last_ai_move.uci() if self.last_ai_move else None,
            "move_history_scroll": self.move_history_scroll,
            "capture_pages": self.capture_pages.copy(),
            "chat_messages": list(self.chat_messages),
        }

    def restore_paused_game(self):
        snapshot = self.paused_games.pop(self.paused_game_key(), None)
        if not snapshot:
            return False

        board, move_log, last_ai_move = self.restore_move_log(snapshot.get("move_log", []))
        self.board = board
        self.move_log = move_log
        self.last_ai_move = last_ai_move

        saved_last_ai_move = snapshot.get("last_ai_move")
        if saved_last_ai_move:
            try:
                self.last_ai_move = chess.Move.from_uci(saved_last_ai_move)
            except ValueError:
                pass

        self.level_index = snapshot.get("level_index", self.level_index)
        option = LEVEL_OPTIONS[self.level_index]
        self.difficulty_index = snapshot.get("difficulty_index", option["difficulty"] if option["kind"] == "ai" else self.difficulty_index)
        self.theme_index = snapshot.get("theme_index", self.theme_index)
        self.piece_set_index = snapshot.get("piece_set_index", self.piece_set_index)
        rebuild_piece_surfaces(self.piece_set_index)
        self.ui_theme_mode_index = snapshot.get("ui_theme_mode_index", self.ui_theme_mode_index)
        self.player_color_choice = snapshot.get("player_color_choice", self.player_color_choice)
        self.player_color = snapshot.get("player_color", self.player_color)
        self.board_flipped = snapshot.get("board_flipped", self.board_flipped)
        self.highlight_legal_moves = snapshot.get("highlight_legal_moves", self.highlight_legal_moves)
        self.view_mode_index = snapshot.get("view_mode_index", self.view_mode_index)
        self.sound_enabled = snapshot.get("sound_enabled", self.sound_enabled)
        self.active_panel = snapshot.get("active_panel", self.active_panel)
        self.left_sidebar_open = snapshot.get("left_sidebar_open", self.left_sidebar_open)
        self.right_sidebar_open = snapshot.get("right_sidebar_open", self.right_sidebar_open)
        self.clock_enabled = snapshot.get("clock_enabled", self.clock_enabled)
        self.clock_minutes = snapshot.get("clock_minutes", self.clock_minutes)
        clock_times = snapshot.get("clock_times", {})
        self.clock_times = {
            chess.WHITE: float(clock_times.get(chess.WHITE, self.clock_duration_seconds())),
            chess.BLACK: float(clock_times.get(chess.BLACK, self.clock_duration_seconds())),
        }
        self.clock_last_tick = time.monotonic() if self.clock_enabled and not self.board.is_game_over() and not self.clock_flagged() else None
        self.move_history_scroll = snapshot.get("move_history_scroll", 0)
        self.capture_pages = snapshot.get("capture_pages", {})
        self.chat_messages = snapshot.get("chat_messages", self.chat_messages)

        self.selected_square = None
        self.help_move = None
        self.help_thinking = False
        self.ai_thinking = False
        self.menu_confirm_open = False
        self.chat_active = False
        self.game_recorded = False
        self.state = "game"
        self.message = f"Playing {self.level_name()}"
        return True

    def start_selected_game(self):
        if self.restore_paused_game():
            return
        self.reset_game()

    def reset_game(self):
        self.update_match_history()
        self.board = chess.Board()
        self.selected_square = None
        self.last_ai_move = None
        self.help_move = None
        self.move_log = []
        self.move_history_scroll = 0
        self.capture_pages = {}
        self.reset_clock_times()
        self.clock_last_tick = time.monotonic() if self.clock_enabled else None
        self.game_recorded = False
        if self.is_two_player():
            self.player_color = chess.WHITE if self.player_color_choice == "Auto" else self.player_color_choice
        elif self.player_color_choice == "Auto":
            self.player_color = random.choice([chess.WHITE, chess.BLACK])
        else:
            self.player_color = self.player_color_choice

        self.board_flipped = self.player_color == chess.BLACK
        self.state = "game"
        self.message = f"Playing {self.level_name()}"
        self.make_ai_move_if_needed()

    def return_to_menu(self):
        self.update_match_history()
        self.menu_confirm_open = False
        self.state = "menu"
        self.selected_square = None
        self.help_move = None
        self.chat_active = False
        self.message = "Choose your level"

    def request_return_to_menu(self):
        if self.state == "game" and self.move_log and not self.board.is_game_over() and not self.clock_flagged():
            self.menu_confirm_open = True
            self.selected_square = None
            return
        self.return_to_menu()

    def confirm_menu_save(self):
        self.save_paused_game()
        self.return_to_menu()

    def decline_menu_save(self):
        self.menu_confirm_open = False
        self.return_to_menu()

    def next_theme(self):
        self.theme_index = (self.theme_index + 1) % len(BOARD_THEMES)

    def previous_theme(self):
        self.theme_index = (self.theme_index - 1) % len(BOARD_THEMES)

    def next_piece_set(self):
        self.piece_set_index = (self.piece_set_index + 1) % len(PIECE_SET_OPTIONS)
        rebuild_piece_surfaces(self.piece_set_index)

    def previous_piece_set(self):
        self.piece_set_index = (self.piece_set_index - 1) % len(PIECE_SET_OPTIONS)
        rebuild_piece_surfaces(self.piece_set_index)

    def piece_set_name(self):
        return PIECE_SET_OPTIONS[self.piece_set_index]["name"]

    def toggle_ui_theme(self):
        self.ui_theme_mode_index = (self.ui_theme_mode_index + 1) % len(UI_THEME_MODES)

    def toggle_flip(self):
        self.board_flipped = not self.board_flipped

    def toggle_highlights(self):
        self.highlight_legal_moves = not self.highlight_legal_moves

    def toggle_panel(self, panel_name):
        self.active_panel = None if self.active_panel == panel_name else panel_name
        if self.active_panel != "chat":
            self.chat_active = False

    def toggle_settings(self):
        self.toggle_panel("settings")

    def toggle_menu_settings(self):
        self.menu_settings_open = not self.menu_settings_open

    def toggle_sound(self):
        self.sound_enabled = not self.sound_enabled

    def clock_duration_seconds(self):
        return float(self.clock_minutes * 60)

    def reset_clock_times(self):
        duration = self.clock_duration_seconds()
        self.clock_times = {chess.WHITE: duration, chess.BLACK: duration}

    def toggle_clock(self):
        self.clock_enabled = not self.clock_enabled
        self.reset_clock_times()
        self.clock_last_tick = time.monotonic() if self.clock_enabled and self.state == "game" else None

    def next_clock_minutes(self):
        self.clock_minutes = min(30, self.clock_minutes + 1)
        self.reset_clock_times()
        self.clock_last_tick = time.monotonic() if self.clock_enabled and self.state == "game" else None

    def previous_clock_minutes(self):
        self.clock_minutes = max(1, self.clock_minutes - 1)
        self.reset_clock_times()
        self.clock_last_tick = time.monotonic() if self.clock_enabled and self.state == "game" else None

    def toggle_left_sidebar(self):
        self.left_sidebar_open = not self.left_sidebar_open

    def toggle_right_sidebar(self):
        self.right_sidebar_open = not self.right_sidebar_open

    def cycle_view_mode(self):
        self.view_mode_index = (self.view_mode_index + 1) % len(VIEW_MODES)

    def active_view_mode(self):
        view_mode = VIEW_MODES[self.view_mode_index]
        if view_mode == "Auto":
            return "3D" if self.board_flipped else "2D"
        return view_mode

    def clear_help(self):
        self.help_move = None

    def square_to_screen(self, square):
        return chess_square_to_screen(square, self.board_flipped)

    def screen_to_square(self, pos):
        x, y = pos
        return screen_to_chess_square((x - self.board_x(), y), self.board_flipped)

    def legal_targets(self):
        if self.selected_square is None:
            return []
        targets = {move.to_square for move in self.board.legal_moves if move.from_square == self.selected_square}
        return sorted(targets)

    def play_move_sound(self, was_capture):
        if not self.sound_enabled:
            return

        if self.board.is_checkmate():
            sound = sounds.get("checkmate")
        elif self.board.is_check():
            sound = sounds.get("check")
        elif was_capture:
            sound = sounds.get("capture")
        else:
            sound = sounds.get("move")

        if sound:
            sound.play()

    def captured_piece_for_move(self, move):
        return self.captured_piece_on_board(self.board, move)

    def push_move(self, move, actor):
        if self.clock_enabled:
            self.update_clock()
            if self.clock_flagged():
                return False

        captured_piece = self.captured_piece_for_move(move)
        san = self.board.san(move)
        self.board.push(move)
        if self.clock_enabled and not self.clock_flagged():
            self.clock_last_tick = time.monotonic()
        self.move_log.append((move, actor, captured_piece, san))
        self.move_history_scroll = 0
        self.play_move_sound(captured_piece is not None)
        self.clear_help()
        return True

    def undo_last_turn(self):
        if not self.move_log:
            return

        self.selected_square = None
        self.clear_help()

        if self.is_two_player():
            self.move_log.pop()
            self.board.pop()
            self.last_ai_move = None
            return

        if not any(actor == "player" for _, actor, _, _ in self.move_log):
            return

        while self.move_log:
            _, actor, _, _ = self.move_log.pop()
            self.board.pop()
            if actor == "player":
                break

        self.last_ai_move = None
        for move, actor, _, _ in reversed(self.move_log):
            if actor == "ai":
                self.last_ai_move = move
                break

    def request_help(self):
        if self.board.is_game_over() or self.clock_flagged():
            return
        if not self.is_two_player() and self.board.turn != self.player_color:
            return

        self.help_thinking = True
        self.draw()
        pygame.display.flip()
        self.help_move = suggestion_ai_move(self.board)
        self.help_thinking = False

    def make_ai_move_if_needed(self):
        if self.state != "game":
            return
        if self.board.is_game_over() or self.clock_flagged():
            return
        if self.is_two_player():
            return
        if self.board.turn == self.player_color:
            return

        self.ai_thinking = True
        self.draw()
        pygame.display.flip()
        time.sleep(random.uniform(0.45, 0.85))
        move = ai_move(self.board, self.difficulty_index)
        if move and self.push_move(move, "ai"):
            self.last_ai_move = move
        self.ai_thinking = False

    def try_player_move(self, target_square):
        if target_square is None or self.selected_square is None:
            return

        move = chess.Move(self.selected_square, target_square)
        move_made = False

        if move in self.board.legal_moves:
            move_made = self.push_move(move, self.current_move_actor())
        else:
            piece = self.board.piece_at(self.selected_square)
            if piece and piece.piece_type == chess.PAWN:
                promotion_move = chess.Move(self.selected_square, target_square, promotion=chess.QUEEN)
                if promotion_move in self.board.legal_moves:
                    move_made = self.push_move(promotion_move, self.current_move_actor())

        self.selected_square = None

        if move_made:
            self.last_ai_move = None
            self.make_ai_move_if_needed()

    def handle_board_click(self, square):
        if square is None:
            return
        if self.board.is_game_over() or self.clock_flagged():
            return
        if not self.is_two_player() and self.board.turn != self.player_color:
            return

        active_color = self.active_manual_color()
        clicked_piece = self.board.piece_at(square)

        if self.selected_square is None:
            if clicked_piece and clicked_piece.color == active_color:
                self.selected_square = square
                self.clear_help()
            return

        if clicked_piece and clicked_piece.color == active_color:
            self.selected_square = square
            self.clear_help()
            return

        self.try_player_move(square)

    def handle_chat_key(self, event):
        if event.key == pygame.K_RETURN:
            self.send_chat_message()
        elif event.key == pygame.K_BACKSPACE:
            self.chat_input = self.chat_input[:-1]
        elif event.key == pygame.K_ESCAPE:
            self.chat_active = False
        elif event.unicode and event.unicode.isprintable() and len(self.chat_input) < CHAT_MAX_CHARS:
            self.chat_input += event.unicode

    def handle_event(self, event):
        if event.type == pygame.QUIT:
            pygame.quit()
            sys.exit()

        if event.type == MUSIC_END_EVENT:
            self.handle_music_end()
            return

        if event.type == pygame.MOUSEWHEEL and self.state == "game":
            self.handle_scroll(event)
            return

        if event.type == pygame.KEYDOWN and self.chat_active:
            self.handle_chat_key(event)
            return

        if event.type == pygame.KEYDOWN:
            if event.key == pygame.K_ESCAPE:
                pygame.quit()
                sys.exit()
            if event.key == pygame.K_r and self.state == "game":
                self.reset_game()
            if event.key == pygame.K_m and self.state == "game":
                self.request_return_to_menu()
            if event.key == pygame.K_f and self.state == "game":
                self.toggle_flip()
            if event.key == pygame.K_t:
                self.next_theme()
            if event.key == pygame.K_h and self.state == "game":
                self.toggle_highlights()
            if event.key == pygame.K_u and self.state == "game":
                self.undo_last_turn()
            if event.key == pygame.K_s and self.state == "game":
                self.request_help()
            if event.key == pygame.K_v and self.state == "game":
                self.cycle_view_mode()

        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            self.chat_active = self.active_panel == "chat" and self.chat_input_rect.collidepoint(event.pos)
            if self.active_panel == "music" and self.music_slider_rect.collidepoint(event.pos):
                self.music_scrubbing = True
                self.seek_music(event.pos)
                return

        if event.type == pygame.MOUSEMOTION and self.music_scrubbing:
            self.seek_music(event.pos)
            return

        if event.type == pygame.MOUSEBUTTONUP and event.button == 1:
            self.music_scrubbing = False

        for button in self.buttons:
            if button.handle(event):
                return

        if self.menu_confirm_open:
            return

        if self.state == "game" and event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            self.handle_board_click(self.screen_to_square(event.pos))

    def handle_scroll(self, event):
        mouse_pos = pygame.mouse.get_pos()
        if self.move_history_rect.collidepoint(mouse_pos):
            max_scroll = max(0, len(self.move_history_lines()) - 10)
            self.move_history_scroll = max(0, min(max_scroll, self.move_history_scroll + event.y))
        elif self.active_panel == "history" and self.history_detail_rect.collidepoint(mouse_pos):
            max_scroll = max(0, len(self.selected_history_lines()) - 10)
            self.history_detail_scroll = max(0, min(max_scroll, self.history_detail_scroll + event.y))
        elif self.active_panel == "history" and self.history_rect.collidepoint(mouse_pos):
            max_scroll = max(0, len(self.match_history) - 4)
            self.history_scroll = max(0, min(max_scroll, self.history_scroll + event.y))
        elif self.active_panel == "music" and self.music_list_open and self.music_list_rect.collidepoint(mouse_pos):
            max_scroll = max(0, len(self.music_library) - MUSIC_LIST_VISIBLE_ROWS)
            self.music_list_scroll = max(0, min(max_scroll, self.music_list_scroll + event.y))

    def toggle_capture_page(self, actor, max_page):
        current = self.capture_pages.get(actor, 0)
        self.capture_pages[actor] = 0 if current >= max_page else current + 1

    def format_clock_time(self, color):
        seconds = max(0, int(self.clock_times[color]))
        minutes, seconds = divmod(seconds, 60)
        return f"{minutes:02d}:{seconds:02d}"

    def clock_flagged(self):
        return self.clock_enabled and (self.clock_times[chess.WHITE] <= 0 or self.clock_times[chess.BLACK] <= 0)

    def update_clock(self):
        if self.state != "game" or not self.clock_enabled or self.board.is_game_over() or self.clock_flagged():
            self.clock_last_tick = None
            return

        now = time.monotonic()
        if self.clock_last_tick is None:
            self.clock_last_tick = now
            return

        elapsed = now - self.clock_last_tick
        self.clock_times[self.board.turn] = max(0.0, self.clock_times[self.board.turn] - elapsed)
        self.clock_last_tick = now

    def draw_menu_background(self, colors):
        screen.fill(colors["panel"])
        if menu_background:
            source_rect = menu_background.get_rect()
            scale = max(WIDTH / source_rect.width, HEIGHT / source_rect.height)
            bg_size = (int(source_rect.width * scale), int(source_rect.height * scale))
            bg = pygame.transform.smoothscale(menu_background, bg_size)
            bg.set_alpha(224 if self.active_ui_theme_index() == 1 else 210)
            screen.blit(bg, bg.get_rect(center=(WIDTH // 2, HEIGHT // 2)))
        else:
            pygame.draw.ellipse(screen, colors["surface"], (WIDTH // 2 - 250, 180, 500, 360))

        overlay = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        overlay.fill((*colors["panel"], 72))
        screen.blit(overlay, (0, 0))

    def draw_level_card(self, index, rect, colors):
        selected = index == self.level_index
        button = self.make_button(rect, "", lambda value=index: self.choose_level(value), selected=selected)
        self.buttons.append(button)
        button.draw(screen, font_small)

        if selected:
            glow = pygame.Surface(rect.size, pygame.SRCALPHA)
            glow.fill((*colors["accent"], 24))
            screen.blit(glow, rect.topleft)

        icon_key = LEVEL_ICON_KEYS[index]
        icon_size = 88 if rect.width >= 150 else 72
        icon = pygame.transform.smoothscale(level_images[icon_key], (icon_size, icon_size))
        icon_rect = icon.get_rect(center=(rect.centerx, rect.y + rect.height // 2 - 18))
        screen.blit(icon, icon_rect)

        name_lines = wrap_text(LEVEL_OPTIONS[index]["name"], font_small, rect.width - 18, max_lines=2)
        line_y = rect.bottom - 39
        for line in name_lines:
            draw_text(screen, line, font_small, colors["ink"], (rect.centerx, line_y), center=True)
            line_y += 22

        if self.has_paused_game(index):
            badge_rect = pygame.Rect(rect.x + 10, rect.y + 10, 68, 24)
            pygame.draw.rect(screen, colors["accent"], badge_rect, border_radius=6)
            draw_text(screen, "Resume", font_tiny, colors["panel"], badge_rect.center, center=True)

    def draw_menu_settings_panel(self, colors):
        panel_rect = pygame.Rect(WIDTH - 306, 92, 270, 468)
        draw_soft_panel(screen, panel_rect, colors)
        x = panel_rect.x + 16
        y = panel_rect.y + 16
        inner_w = panel_rect.width - 32

        draw_text(screen, "Settings", font_medium, colors["ink"], (x, y))
        ui_button = self.make_button(
            (x, y + 42, inner_w, 34),
            f"UI: {self.ui_theme_label()}",
            self.toggle_ui_theme,
            selected=self.ui_theme_mode() != "Light",
        )
        self.buttons.append(ui_button)
        ui_button.draw(screen, font_small)

        self.draw_cycle_setting(
            x,
            y + 92,
            inner_w,
            f"Board: {BOARD_THEMES[self.theme_index]['name']}",
            self.next_theme,
            self.previous_theme,
            selected=BOARD_THEMES[self.theme_index].get("animated", False),
        )
        self.draw_cycle_setting(
            x,
            y + 132,
            inner_w,
            f"Pieces: {self.piece_set_name()}",
            self.next_piece_set,
            self.previous_piece_set,
            selected=self.piece_set_index != 0,
        )

        play_y = y + 188
        draw_text(screen, "Play As", font_small, colors["muted"], (x, play_y))
        side_buttons = [
            ("White", lambda: self.set_player_color(chess.WHITE), self.player_color_choice == chess.WHITE),
            ("Black", lambda: self.set_player_color(chess.BLACK), self.player_color_choice == chess.BLACK),
            ("Auto", lambda: self.set_player_color("Auto"), self.player_color_choice == "Auto"),
        ]
        side_w = (inner_w - 12) // 3
        for index, (label, callback, selected) in enumerate(side_buttons):
            rect = pygame.Rect(x + index * (side_w + 6), play_y + 30, side_w, 32)
            button = self.make_button(rect, label, callback, selected=selected)
            self.buttons.append(button)
            button.draw(screen, font_tiny)

        draw_text(screen, "Current", font_small, colors["muted"], (x, play_y + 84))
        draw_text(screen, f"{BOARD_THEMES[self.theme_index]['name']} / {self.piece_set_name()}", font_small, colors["ink"], (x, play_y + 112))
        draw_text(screen, self.player_side_label(), font_small, colors["ink"], (x, play_y + 140))

    def draw_menu(self):
        colors = self.colors()
        self.buttons = []
        self.draw_menu_background(colors)

        draw_text(screen, "Chess AI", font_title, colors["ink"], (WIDTH // 2, 68), center=True)
        draw_text(screen, "Choose Your Opponent", font_medium, colors["muted"], (WIDTH // 2, 132), center=True)

        if self.menu_settings_open:
            card_size = 128
            gap = 12
            start_x = 36
            top = 250
        else:
            card_size = 152
            gap = 18
            total_w = len(LEVEL_OPTIONS) * card_size + (len(LEVEL_OPTIONS) - 1) * gap
            start_x = (WIDTH - total_w) // 2
            top = 240

        for index in range(len(LEVEL_OPTIONS)):
            rect = pygame.Rect(start_x + index * (card_size + gap), top, card_size, card_size)
            self.draw_level_card(index, rect, colors)

        start_label = "Resume Game" if self.has_paused_game() else "Start Game"
        start_button = self.make_button((WIDTH // 2 - 140, 620, 280, 58), start_label, self.start_selected_game, selected=True)
        self.buttons.append(start_button)
        start_button.draw(screen, font_small)

        settings_rect = pygame.Rect(WIDTH - 76, 34, 44, 44)
        settings_button = self.make_button(settings_rect, "", self.toggle_menu_settings, selected=self.menu_settings_open)
        self.buttons.append(settings_button)
        settings_button.draw(screen, font_small)
        draw_slider_icon(screen, settings_rect, colors["accent"] if self.menu_settings_open else colors["ink"])

        if self.menu_settings_open:
            self.draw_menu_settings_panel(colors)

        draw_text(
            screen,
            "R restart, U undo, S help, Chat and Music are inside the match",
            font_small,
            colors["muted"],
            (WIDTH // 2, 715),
            center=True,
        )

    def set_player_color(self, color_choice):
        self.player_color_choice = color_choice
        if color_choice == "Auto":
            self.player_color = chess.WHITE
            self.board_flipped = False
        else:
            self.player_color = color_choice
            self.board_flipped = color_choice == chess.BLACK

    def player_side_label(self):
        side = "White" if self.player_color == chess.WHITE else "Black"
        if self.player_color_choice == "Auto":
            return f"{side} (Auto)"
        return side

    def winner_color(self):
        if self.clock_enabled and self.clock_times[chess.WHITE] <= 0:
            return chess.BLACK
        if self.clock_enabled and self.clock_times[chess.BLACK] <= 0:
            return chess.WHITE
        if self.board.is_checkmate():
            return not self.board.turn
        return None

    def winner_message(self):
        winner = self.winner_color()
        if winner is None:
            return None

        if self.is_two_player():
            return "White wins" if winner == chess.WHITE else "Black wins"
        return "You win" if winner == self.player_color else "AI win"

    def match_result_label(self):
        winner = self.winner_color()
        if winner is not None:
            side = "White" if winner == chess.WHITE else "Black"
            if self.board.is_checkmate():
                return f"Checkmate: {side} wins"
            return f"{side} wins on time"
        if self.board.is_stalemate():
            return "Stalemate"
        if self.board.is_insufficient_material():
            return "Draw: insufficient material"
        return "Game over"

    def game_status(self):
        if self.winner_color() is not None:
            return "Game over"
        if self.board.is_stalemate():
            return "Stalemate"
        if self.board.is_insufficient_material():
            return "Draw: insufficient material"
        if self.board.is_check():
            checked_side = "White" if self.board.turn == chess.WHITE else "Black"
            return f"{checked_side} king is in check"
        if self.help_thinking:
            return "Help AI is thinking..."
        if self.ai_thinking:
            return "AI is thinking..."
        side = "White" if self.board.turn == chess.WHITE else "Black"
        if self.is_two_player():
            return f"{side} to move"
        turn = "Your turn" if self.board.turn == self.player_color else "AI turn"
        return f"{turn} ({side})"

    def load_match_history(self):
        if not MATCH_HISTORY_FILE.exists():
            return []

        try:
            history = json.loads(MATCH_HISTORY_FILE.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return []

        if not isinstance(history, list):
            return []
        return self.prune_match_history(history)

    def prune_match_history(self, history):
        cutoff = time.time() - HISTORY_DAYS * 24 * 60 * 60
        cleaned = []
        for entry in history:
            if not isinstance(entry, dict):
                continue
            timestamp = entry.get("timestamp")
            if isinstance(timestamp, (int, float)) and timestamp >= cutoff:
                entry.setdefault("id", f"{int(timestamp * 1000)}-{entry.get('plies', 0)}")
                cleaned.append(entry)
        return sorted(cleaned, key=lambda entry: entry["timestamp"], reverse=True)

    def save_match_history(self):
        self.match_history = self.prune_match_history(self.match_history)
        try:
            MATCH_HISTORY_FILE.write_text(json.dumps(self.match_history, indent=2), encoding="utf-8")
        except OSError:
            pass

    def update_match_history(self):
        if self.game_recorded or self.state != "game" or not self.move_log:
            return
        if not self.board.is_game_over() and not self.clock_flagged():
            return

        timestamp = time.time()
        entry = {
            "id": f"{int(timestamp * 1000)}-{len(self.move_log)}",
            "timestamp": timestamp,
            "saved_at": time.strftime("%Y-%m-%d %H:%M", time.localtime(timestamp)),
            "result": self.match_result_label(),
            "level": self.level_name(),
            "board": BOARD_THEMES[self.theme_index]["name"],
            "pieces": self.piece_set_name(),
            "moves": self.move_history_lines(),
            "plies": len(self.move_log),
        }
        self.match_history.insert(0, entry)
        self.game_recorded = True
        self.save_match_history()

    def delete_history_entry(self, entry_id):
        self.match_history = [entry for entry in self.match_history if entry.get("id") != entry_id]
        if self.selected_history_id == entry_id:
            self.selected_history_id = None
            self.history_detail_scroll = 0
        self.history_scroll = 0
        self.save_match_history()

    def clear_match_history(self):
        self.match_history = []
        self.history_scroll = 0
        self.selected_history_id = None
        self.history_detail_scroll = 0
        self.save_match_history()

    def select_history_entry(self, entry_id):
        self.selected_history_id = entry_id
        self.history_detail_scroll = 0

    def close_history_details(self):
        self.selected_history_id = None
        self.history_detail_scroll = 0

    def selected_history_entry(self):
        for entry in self.match_history:
            if entry.get("id") == self.selected_history_id:
                return entry
        self.selected_history_id = None
        return None

    def selected_history_lines(self):
        entry = self.selected_history_entry()
        if not entry:
            return []

        lines = [
            f"Result: {entry.get('result', 'Finished game')}",
            f"Date: {entry.get('saved_at', 'Unknown')}",
            f"Level: {entry.get('level', 'Game')}",
            f"Board: {entry.get('board', 'Unknown')}",
            f"Pieces: {entry.get('pieces', 'Unknown')}",
            f"Moves played: {entry.get('plies', 0)} ply",
        ]
        if entry.get("turn"):
            lines.append(f"Turn: {entry['turn']}")
        if entry.get("fen"):
            lines.append(f"FEN: {entry['fen']}")
        lines.append("Move list:")
        moves = entry.get("moves", [])
        if isinstance(moves, list) and moves:
            lines.extend(str(move) for move in moves)
        else:
            lines.append("No moves saved")
        return lines

    def captured_by(self, actor):
        return [piece for _, move_actor, piece, _ in self.move_log if move_actor == actor and piece is not None]

    def move_history_lines(self):
        lines = []
        for index in range(0, len(self.move_log), 2):
            move_number = index // 2 + 1
            white_move = self.move_log[index][3]
            black_move = self.move_log[index + 1][3] if index + 1 < len(self.move_log) else ""
            lines.append(f"{move_number}. {white_move} {black_move}".strip())
        return lines

    def draw_captured_row(self, label, pieces, x, y, colors):
        draw_text(screen, label, font_tiny, colors["muted"], (x, y + 4))
        if not pieces:
            draw_text(screen, "None", font_tiny, colors["muted"], (x + 42, y + 4))
            return

        start_x = x + 42
        for index, piece in enumerate(pieces[:16]):
            row = index // 8
            col = index % 8
            image = captured_images.get(piece_image_key(piece))
            if image:
                screen.blit(image, (start_x + col * 23, y + row * 22))

    def draw_captured_pieces(self, x, y, inner_w, colors):
        pygame.draw.rect(screen, colors["surface"], (x, y, inner_w, 112), border_radius=8)
        pygame.draw.rect(screen, colors["border"], (x, y, inner_w, 112), 1, border_radius=8)
        draw_text(screen, "Captured", font_small, colors["ink"], (x + 10, y + 8))
        self.draw_captured_row("You", self.captured_by("player"), x + 10, y + 34, colors)
        self.draw_captured_row("AI", self.captured_by("ai"), x + 10, y + 76, colors)

    def draw_capture_section(self, title, pieces, actor, x, y, inner_w, colors):
        section_rect = pygame.Rect(x, y, inner_w, 170)
        pygame.draw.rect(screen, colors["surface"], section_rect, border_radius=8)
        pygame.draw.rect(screen, colors["border"], section_rect, 1, border_radius=8)
        draw_text(screen, title, font_small, colors["ink"], (x + 12, y + 12))

        if not pieces:
            draw_text(screen, "No captures yet", font_small, colors["muted"], (x + 12, y + 58))
            return

        page = self.capture_pages.get(actor, 0)
        max_page = max(0, (len(pieces) - 1) // 8)
        if page > max_page:
            page = 0
            self.capture_pages[actor] = 0

        grid_x = x + 16
        grid_y = y + 48
        gap = 8
        columns = 4
        for index, piece in enumerate(pieces[page * 8:page * 8 + 8]):
            row = index // columns
            col = index % columns
            image = captured_sidebar_images.get(piece_image_key(piece))
            if image:
                screen.blit(image, (grid_x + col * (CAPTURE_SIDEBAR_ICON_SIZE + gap), grid_y + row * (CAPTURE_SIDEBAR_ICON_SIZE + gap)))

        if len(pieces) > 8:
            remaining = len(pieces) - (page + 1) * 8
            label = "Back" if remaining <= 0 else f"+{remaining}"
            button = self.make_button((x + inner_w - 64, y + 132, 52, 28), label, lambda value=actor, max_value=max_page: self.toggle_capture_page(value, max_value))
            self.buttons.append(button)
            button.draw(screen, font_tiny)

    def draw_move_history_panel(self, x, y, inner_w, colors):
        panel_rect = pygame.Rect(x, y, inner_w, 258)
        self.move_history_rect = panel_rect
        pygame.draw.rect(screen, colors["surface"], panel_rect, border_radius=8)
        pygame.draw.rect(screen, colors["border"], panel_rect, 1, border_radius=8)
        draw_text(screen, "Move History", font_small, colors["ink"], (x + 12, y + 12))

        lines = self.move_history_lines()
        if not lines:
            draw_text(screen, "No moves yet", font_small, colors["muted"], (x + 12, y + 56))
            return

        max_visible = 10
        max_scroll = max(0, len(lines) - max_visible)
        self.move_history_scroll = max(0, min(max_scroll, self.move_history_scroll))
        start = max(0, len(lines) - max_visible - self.move_history_scroll)
        visible = lines[start:start + max_visible]
        line_y = y + 44
        for line in visible:
            draw_text(screen, clip_text(line, font_tiny, inner_w - 34), font_tiny, colors["muted"], (x + 12, line_y))
            line_y += 20

        if max_scroll:
            bar_x = x + inner_w - 14
            track_rect = pygame.Rect(bar_x, y + 44, 4, 200)
            pygame.draw.rect(screen, colors["border"], track_rect, border_radius=2)
            thumb_h = max(24, int(track_rect.height * (max_visible / len(lines))))
            thumb_range = track_rect.height - thumb_h
            thumb_y = track_rect.y + int(thumb_range * (1 - (self.move_history_scroll / max_scroll)))
            pygame.draw.rect(screen, colors["accent"], (bar_x, thumb_y, 4, thumb_h), border_radius=2)

    def draw_captured_sidebar(self):
        colors = self.colors()
        left_x, _, _ = self.layout_positions()
        panel_width = self.left_panel_width()
        panel_rect = pygame.Rect(left_x, 0, panel_width, HEIGHT)
        pygame.draw.rect(screen, colors["panel"], panel_rect)
        pygame.draw.line(screen, colors["border"], (panel_rect.right, 0), (panel_rect.right, HEIGHT), 2)

        if not self.left_sidebar_open:
            button = self.make_button((left_x + 6, 18, 30, 32), ">>", self.toggle_left_sidebar)
            self.buttons.append(button)
            button.draw(screen, font_tiny)
            draw_text(screen, "Log", font_tiny, colors["muted"], (left_x + 8, 64))
            return

        close_button = self.make_button((left_x + PANEL_WIDTH - 42, 18, 30, 32), "<<", self.toggle_left_sidebar)
        self.buttons.append(close_button)
        close_button.draw(screen, font_tiny)

        x = left_x + 18
        inner_w = PANEL_WIDTH - 36
        draw_text(screen, "Captured", font_large, colors["ink"], (x, 24))
        draw_text(screen, "Pieces and moves", font_tiny, colors["muted"], (x, 76))

        if self.is_two_player():
            top_title, bottom_title = "White Captured", "Black Captured"
            top_actor, bottom_actor = "white", "black"
        else:
            top_title, bottom_title = "You Captured", "AI Captured"
            top_actor, bottom_actor = "player", "ai"

        self.draw_capture_section(top_title, self.captured_by(top_actor), top_actor, x, 104, inner_w, colors)
        self.draw_capture_section(bottom_title, self.captured_by(bottom_actor), bottom_actor, x, 290, inner_w, colors)
        self.draw_move_history_panel(x, 492, inner_w, colors)

    def draw_sidebar_buttons(self, x, y, inner_w):
        command_buttons = [
            ("Undo", self.undo_last_turn, False),
            ("Help", self.request_help, self.help_move is not None),
            ("Settings", lambda: self.toggle_panel("settings"), self.active_panel == "settings"),
            ("Chat", lambda: self.toggle_panel("chat"), self.active_panel == "chat"),
            ("Music", lambda: self.toggle_panel("music"), self.active_panel == "music"),
            ("History", lambda: self.toggle_panel("history"), self.active_panel == "history"),
            ("Restart", self.reset_game, False),
            ("Menu", self.request_return_to_menu, False),
        ]
        button_w = (inner_w - 8) // 2
        button_h = 34
        for index, (label, callback, selected) in enumerate(command_buttons):
            row = index // 2
            col = index % 2
            rect = (x + col * (button_w + 8), y + row * 42, button_w, button_h)
            self.buttons.append(self.make_button(rect, label, callback, selected=selected))

    def draw_cycle_setting(self, x, y, inner_w, label, next_callback, previous_callback, selected=False):
        arrow_w = 38
        gap = 6
        label_rect = pygame.Rect(x + arrow_w + gap, y, inner_w - (arrow_w + gap) * 2, 30)
        pygame.draw.rect(screen, self.colors()["button"], label_rect, border_radius=8)
        pygame.draw.rect(screen, self.colors()["accent"] if selected else self.colors()["border"], label_rect, 2, border_radius=8)
        draw_text(screen, clip_text(label, font_tiny, label_rect.width - 12), font_tiny, self.colors()["ink"], label_rect.center, center=True)

        left_button = self.make_button((x, y, arrow_w, 30), "<<", next_callback)
        right_button = self.make_button((x + inner_w - arrow_w, y, arrow_w, 30), ">>", previous_callback)
        self.buttons.append(left_button)
        self.buttons.append(right_button)
        left_button.draw(screen, font_tiny)
        right_button.draw(screen, font_tiny)

    def draw_settings_panel(self, x, y, inner_w, colors):
        draw_text(screen, "Settings", font_medium, colors["ink"], (x, y))
        settings_buttons = [
            (f"UI: {self.ui_theme_label()}", self.toggle_ui_theme, self.ui_theme_mode() != "Light"),
            (f"View: {VIEW_MODES[self.view_mode_index]}", self.cycle_view_mode, self.active_view_mode() == "3D"),
            ("Highlights", self.toggle_highlights, self.highlight_legal_moves),
            ("Flip Board", self.toggle_flip, self.board_flipped),
            (f"Sound: {'On' if self.sound_enabled else 'Off'}", self.toggle_sound, self.sound_enabled),
            (f"Clock: {'On' if self.clock_enabled else 'Off'}", self.toggle_clock, self.clock_enabled),
        ]

        for index, (label, callback, selected) in enumerate(settings_buttons[:2]):
            rect = (x, y + 38 + index * 36, inner_w, 30)
            self.buttons.append(self.make_button(rect, label, callback, selected=selected))

        self.draw_cycle_setting(
            x,
            y + 110,
            inner_w,
            f"Board: {BOARD_THEMES[self.theme_index]['name']}",
            self.next_theme,
            self.previous_theme,
            selected=BOARD_THEMES[self.theme_index].get("animated", False),
        )
        self.draw_cycle_setting(
            x,
            y + 146,
            inner_w,
            f"Pieces: {self.piece_set_name()}",
            self.next_piece_set,
            self.previous_piece_set,
            selected=self.piece_set_index != 0,
        )

        for offset, (label, callback, selected) in enumerate(settings_buttons[2:]):
            rect = (x, y + 182 + offset * 36, inner_w, 30)
            self.buttons.append(self.make_button(rect, label, callback, selected=selected))

        self.draw_cycle_setting(
            x,
            y + 326,
            inner_w,
            f"Time: {self.clock_minutes} min",
            self.next_clock_minutes,
            self.previous_clock_minutes,
            selected=self.clock_minutes != 5,
        )

    def draw_chat_panel(self, x, y, inner_w, colors):
        draw_text(screen, "Opponent Chat", font_medium, colors["ink"], (x, y))
        chat_rect = pygame.Rect(x, y + 36, inner_w, 146)
        pygame.draw.rect(screen, colors["surface"], chat_rect, border_radius=8)
        pygame.draw.rect(screen, colors["border"], chat_rect, 1, border_radius=8)

        line_y = chat_rect.y + 8
        for speaker, message in self.chat_messages[-4:]:
            speaker_color = colors["accent"] if speaker == "You" else colors["ink"]
            lines = wrap_text(f"{speaker}: {message}", font_tiny, chat_rect.width - 16, max_lines=2)
            for line in lines:
                draw_text(screen, line, font_tiny, speaker_color, (chat_rect.x + 8, line_y))
                line_y += 18
                if line_y > chat_rect.bottom - 18:
                    break
            line_y += 2
            if line_y > chat_rect.bottom - 18:
                break

        if self.chat_thinking:
            draw_text(screen, "AI is typing...", font_tiny, colors["hint"], (chat_rect.x + 8, chat_rect.bottom - 22))

        self.chat_input_rect = pygame.Rect(x, y + 192, inner_w, 34)
        pygame.draw.rect(screen, colors["button"], self.chat_input_rect, border_radius=8)
        border = colors["accent"] if self.chat_active else colors["border"]
        pygame.draw.rect(screen, border, self.chat_input_rect, 2, border_radius=8)
        input_text = self.chat_input if self.chat_input else "Type to the AI..."
        input_color = colors["ink"] if self.chat_input else colors["muted"]
        draw_text(screen, clip_text(input_text, font_small, inner_w - 16), font_small, input_color, (x + 8, y + 200))

        button_w = (inner_w - 8) // 2
        self.buttons.append(self.make_button((x, y + 236, button_w, 32), "Send", self.send_chat_message, selected=self.chat_thinking))
        self.buttons.append(self.make_button((x + button_w + 8, y + 236, button_w, 32), "Clear", self.clear_chat))

    def draw_music_panel(self, x, y, inner_w, colors):
        draw_text(screen, "MP3 Player", font_medium, colors["ink"], (x, y))
        player_rect = pygame.Rect(x, y + 38, inner_w, 320)
        pygame.draw.rect(screen, colors["surface"], player_rect, border_radius=8)
        pygame.draw.rect(screen, colors["border"], player_rect, 1, border_radius=8)

        current = self.current_song()
        song_text = os.path.basename(current) if current else "No track loaded"
        draw_text(screen, clip_text(song_text, font_small, inner_w - 24), font_small, colors["ink"], (x + 12, y + 52))
        draw_text(screen, clip_text(self.music_status, font_tiny, inner_w - 24), font_tiny, colors["hint"], (x + 12, y + 78))

        elapsed_ms = self.music_elapsed_ms()
        progress_rect = pygame.Rect(x + 12, y + 106, inner_w - 24, 8)
        self.music_slider_rect = progress_rect.inflate(0, 18)
        pygame.draw.rect(screen, colors["border"], progress_rect, border_radius=4)
        progress_width = 0
        if self.music_track_length_ms:
            progress_width = int(progress_rect.width * min(1.0, elapsed_ms / self.music_track_length_ms))
        elif self.music_playing:
            progress_width = 18 + (elapsed_ms // 1000 % 60) * max(1, (progress_rect.width - 18) // 60)
        if progress_width:
            pygame.draw.rect(screen, colors["accent"], (progress_rect.x, progress_rect.y, min(progress_width, progress_rect.width), progress_rect.height), border_radius=4)
        if self.music_track_length_ms:
            knob_x = progress_rect.x + min(progress_width, progress_rect.width)
            pygame.draw.circle(screen, colors["accent"], (knob_x, progress_rect.centery), 6)
        duration_text = format_time(self.music_track_length_ms) if self.music_track_length_ms else "--:--"
        track_count = f"{len(self.music_library)}/{MAX_SONGS} tracks"
        draw_clipped_text(screen, f"{format_time(elapsed_ms)} / {duration_text}", font_tiny, colors["muted"], (x + 12, y + 122), inner_w - 100)
        draw_text(screen, track_count, font_tiny, colors["muted"], (x + inner_w - font_tiny.size(track_count)[0] - 12, y + 122))

        control_y = y + 150
        button_w = (inner_w - 16) // 3
        controls = [
            ("<<", self.previous_song, False),
            ("Pause" if self.music_playing and not self.music_paused else "Play", self.toggle_music_playback, self.music_playing and not self.music_paused),
            (">>", self.next_song, False),
        ]
        for index, (label, callback, selected) in enumerate(controls):
            rect = (x + index * (button_w + 8), control_y, button_w, 34)
            self.buttons.append(self.make_button(rect, label, callback, selected=selected))

        library_buttons = [
            ("Add", self.add_music_files, False),
            ("List", self.toggle_music_list, self.music_list_open),
            ("Stop", self.stop_music, False),
            ("Remove", self.request_remove_current_song, self.music_remove_confirm),
        ]
        library_button_w = (inner_w - 8) // 2
        for index, (label, callback, selected) in enumerate(library_buttons):
            row = index // 2
            col = index % 2
            rect = (x + col * (library_button_w + 8), y + 198 + row * 34, library_button_w, 28)
            self.buttons.append(self.make_button(rect, label, callback, selected=selected))

        queue_rect = pygame.Rect(x + 12, y + 270, inner_w - 24, 72)
        self.music_list_rect = queue_rect if self.music_list_open and not self.music_remove_confirm else pygame.Rect(0, 0, 0, 0)
        pygame.draw.rect(screen, colors["button"], queue_rect, border_radius=8)
        pygame.draw.rect(screen, colors["border"], queue_rect, 1, border_radius=8)
        if self.music_remove_confirm:
            song = self.music_library[self.music_remove_index] if self.music_remove_index is not None and self.music_remove_index < len(self.music_library) else self.current_song()
            draw_text(screen, "Remove this track?", font_tiny, colors["ink"], (queue_rect.x + 8, queue_rect.y + 6))
            draw_clipped_text(screen, os.path.basename(song) if song else "No song selected", font_tiny, colors["muted"], (queue_rect.x + 8, queue_rect.y + 27), queue_rect.width - 16)
            yes_button = self.make_button((queue_rect.x + 8, queue_rect.y + 48, 58, 20), "Yes", self.confirm_remove_current_song, selected=True)
            no_button = self.make_button((queue_rect.x + 72, queue_rect.y + 48, 58, 20), "No", self.cancel_remove_current_song)
            self.buttons.append(yes_button)
            self.buttons.append(no_button)
            yes_button.draw(screen, font_tiny)
            no_button.draw(screen, font_tiny)
        elif self.music_list_open:
            draw_text(screen, "Songs", font_tiny, colors["muted"], (queue_rect.x + 8, queue_rect.y + 6))
            if not self.music_library:
                draw_text(screen, "No songs added", font_tiny, colors["muted"], (queue_rect.x + 8, queue_rect.y + 34))
                return

            max_visible = MUSIC_LIST_VISIBLE_ROWS
            max_scroll = max(0, len(self.music_library) - max_visible)
            self.music_list_scroll = max(0, min(max_scroll, self.music_list_scroll))
            visible = self.music_library[self.music_list_scroll:self.music_list_scroll + max_visible]
            list_y = queue_rect.y + 28
            for offset, path in enumerate(visible):
                song_index = self.music_list_scroll + offset
                row_y = list_y + offset * 19
                label = f"{song_index + 1}. {os.path.basename(path)}"
                draw_clipped_text(screen, label, font_tiny, colors["ink"] if song_index == self.music_index else colors["muted"], (queue_rect.x + 8, row_y), queue_rect.width - 58)
                play_button = self.make_button(
                    (queue_rect.right - 44, row_y - 3, 36, 18),
                    ">",
                    lambda value=song_index: self.play_song_at(value),
                    selected=song_index == self.music_index,
                )
                self.buttons.append(play_button)
                play_button.draw(screen, font_tiny)

            if max_scroll:
                bar_x = queue_rect.right - 5
                track_rect = pygame.Rect(bar_x, queue_rect.y + 28, 3, 36)
                pygame.draw.rect(screen, colors["border"], track_rect, border_radius=2)
                thumb_h = max(16, int(track_rect.height * (max_visible / len(self.music_library))))
                thumb_y = track_rect.y + int((track_rect.height - thumb_h) * (self.music_list_scroll / max_scroll))
                pygame.draw.rect(screen, colors["accent"], (bar_x, thumb_y, 3, thumb_h), border_radius=2)
        elif self.music_library:
            draw_text(screen, "Queue", font_tiny, colors["muted"], (queue_rect.x + 8, queue_rect.y + 6))
            list_y = queue_rect.y + 28
            for offset, path in enumerate(self.music_library[self.music_index:self.music_index + 2]):
                prefix = "Now" if offset == 0 else "Next"
                text = f"{prefix}: {os.path.basename(path)}"
                draw_clipped_text(screen, text, font_tiny, colors["muted"], (queue_rect.x + 8, list_y + offset * 19), queue_rect.width - 16)
        else:
            draw_text(screen, "Queue", font_tiny, colors["muted"], (queue_rect.x + 8, queue_rect.y + 6))
            draw_text(screen, "No songs added", font_tiny, colors["muted"], (queue_rect.x + 8, queue_rect.y + 34))

    def draw_history_panel(self, x, y, inner_w, colors):
        draw_text(screen, "Game History", font_medium, colors["ink"], (x, y))

        self.match_history = self.prune_match_history(self.match_history)
        selected_entry = self.selected_history_entry()
        if selected_entry:
            self.draw_history_details(x, y + 38, inner_w, colors, selected_entry)
            return

        history_rect = pygame.Rect(x, y + 38, inner_w, 260)
        self.history_rect = history_rect
        self.history_detail_rect = pygame.Rect(0, 0, 0, 0)
        pygame.draw.rect(screen, colors["surface"], history_rect, border_radius=8)
        pygame.draw.rect(screen, colors["border"], history_rect, 1, border_radius=8)

        if not self.match_history:
            draw_text(screen, "No saved matches yet", font_small, colors["muted"], (x + 12, y + 74))
            return

        max_visible = 4
        max_scroll = max(0, len(self.match_history) - max_visible)
        self.history_scroll = max(0, min(max_scroll, self.history_scroll))
        visible = self.match_history[self.history_scroll:self.history_scroll + max_visible]

        row_y = y + 52
        for entry in visible:
            result = clip_text(entry.get("result", "Finished game"), font_tiny, inner_w - 104)
            meta = f"{entry.get('saved_at', '')} | {entry.get('level', 'Game')} | {entry.get('plies', 0)} ply"
            draw_text(screen, result, font_tiny, colors["ink"], (x + 12, row_y))
            draw_text(screen, clip_text(meta, font_tiny, inner_w - 104), font_tiny, colors["muted"], (x + 12, row_y + 18))
            view_button = self.make_button(
                (x + inner_w - 94, row_y + 4, 40, 28),
                "View",
                lambda entry_id=entry.get("id"): self.select_history_entry(entry_id),
            )
            delete_button = self.make_button(
                (x + inner_w - 50, row_y + 4, 38, 28),
                "Del",
                lambda entry_id=entry.get("id"): self.delete_history_entry(entry_id),
            )
            self.buttons.append(view_button)
            self.buttons.append(delete_button)
            row_y += 52

        if max_scroll:
            bar_x = x + inner_w - 8
            track_rect = pygame.Rect(bar_x, y + 52, 4, 204)
            pygame.draw.rect(screen, colors["border"], track_rect, border_radius=2)
            thumb_h = max(28, int(track_rect.height * (max_visible / len(self.match_history))))
            thumb_y = track_rect.y + int((track_rect.height - thumb_h) * (self.history_scroll / max_scroll))
            pygame.draw.rect(screen, colors["accent"], (bar_x, thumb_y, 4, thumb_h), border_radius=2)

        clear_button = self.make_button((x, y + 314, inner_w, 32), "Clear History", self.clear_match_history)
        self.buttons.append(clear_button)

    def draw_history_details(self, x, y, inner_w, colors, entry):
        top_y = y
        back_button = self.make_button((x, top_y, 54, 30), "Back", self.close_history_details)
        delete_button = self.make_button(
            (x + inner_w - 54, top_y, 54, 30),
            "Del",
            lambda entry_id=entry.get("id"): self.delete_history_entry(entry_id),
        )
        self.buttons.append(back_button)
        self.buttons.append(delete_button)

        title = clip_text(entry.get("result", "Finished game"), font_tiny, inner_w - 124)
        draw_text(screen, title, font_tiny, colors["ink"], (x + 64, top_y + 7))

        detail_rect = pygame.Rect(x, y + 42, inner_w, 252)
        self.history_detail_rect = detail_rect
        self.history_rect = pygame.Rect(0, 0, 0, 0)
        pygame.draw.rect(screen, colors["surface"], detail_rect, border_radius=8)
        pygame.draw.rect(screen, colors["border"], detail_rect, 1, border_radius=8)

        lines = self.selected_history_lines()
        max_visible = 10
        max_scroll = max(0, len(lines) - max_visible)
        self.history_detail_scroll = max(0, min(max_scroll, self.history_detail_scroll))
        visible = lines[self.history_detail_scroll:self.history_detail_scroll + max_visible]

        line_y = detail_rect.y + 10
        for index, line in enumerate(visible):
            color = colors["ink"] if self.history_detail_scroll + index < 7 else colors["muted"]
            draw_text(screen, clip_text(line, font_tiny, inner_w - 28), font_tiny, color, (detail_rect.x + 12, line_y))
            line_y += 22

        if max_scroll:
            bar_x = detail_rect.right - 10
            track_rect = pygame.Rect(bar_x, detail_rect.y + 10, 4, detail_rect.height - 20)
            pygame.draw.rect(screen, colors["border"], track_rect, border_radius=2)
            thumb_h = max(28, int(track_rect.height * (max_visible / len(lines))))
            thumb_y = track_rect.y + int((track_rect.height - thumb_h) * (self.history_detail_scroll / max_scroll))
            pygame.draw.rect(screen, colors["accent"], (bar_x, thumb_y, 4, thumb_h), border_radius=2)

    def draw_active_panel(self, x, y, inner_w, colors):
        if self.active_panel == "settings":
            self.draw_settings_panel(x, y, inner_w, colors)
        elif self.active_panel == "chat":
            self.draw_chat_panel(x, y, inner_w, colors)
        elif self.active_panel == "music":
            self.draw_music_panel(x, y, inner_w, colors)
        elif self.active_panel == "history":
            self.draw_history_panel(x, y, inner_w, colors)
        elif self.board.is_game_over():
            draw_text(screen, "Press R to restart", font_medium, colors["info"], (x, y + 36))
            draw_text(screen, "Press M for menu", font_medium, colors["info"], (x, y + 72))

    def draw_clock_box(self, x, y, inner_w, colors):
        box_w = (inner_w - 8) // 2
        clock_items = [("White", chess.WHITE), ("Black", chess.BLACK)]
        for index, (label, color) in enumerate(clock_items):
            rect = pygame.Rect(x + index * (box_w + 8), y, box_w, 42)
            active = self.board.turn == color and not self.board.is_game_over() and not self.clock_flagged()
            bg = colors["button_hover"] if active else colors["surface"]
            border = colors["accent"] if active else colors["border"]
            pygame.draw.rect(screen, bg, rect, border_radius=8)
            pygame.draw.rect(screen, border, rect, 2, border_radius=8)
            draw_text(screen, label[0], font_tiny, colors["muted"], (rect.x + 10, rect.y + 6))
            draw_text(screen, self.format_clock_time(color), font_medium, colors["ink"], (rect.centerx + 8, rect.centery + 3), center=True)

    def draw_winner_overlay(self, surface):
        winner = self.winner_color()
        message = self.winner_message()
        if winner is None or not message:
            return

        shade = pygame.Surface((BOARD_SIZE, BOARD_SIZE), pygame.SRCALPHA)
        shade.fill((15, 23, 42, 120))
        surface.blit(shade, (0, 0))

        center_x = BOARD_SIZE // 2
        bright_gold = (253, 224, 71)

        king_key = "wk" if winner == chess.WHITE else "bk"
        king_size = SQUARE_SIZE * 4
        shadow = pygame.Surface((king_size, king_size // 3), pygame.SRCALPHA)
        pygame.draw.ellipse(shadow, (0, 0, 0, 120), shadow.get_rect())
        surface.blit(shadow, shadow.get_rect(center=(center_x, 548)))
        king = pygame.transform.smoothscale(images[king_key], (king_size, king_size))
        king_rect = king.get_rect(center=(center_x, 374))
        surface.blit(king, king_rect)

        banner_rect = pygame.Rect(center_x - 210, 608, 420, 78)
        banner = pygame.Surface(banner_rect.size, pygame.SRCALPHA)
        banner.fill((255, 255, 255, 220))
        surface.blit(banner, banner_rect.topleft)
        pygame.draw.rect(surface, bright_gold, banner_rect, 4, border_radius=16)
        draw_text(surface, message, font_title, (31, 41, 55), banner_rect.center, center=True)

    def draw_menu_save_prompt(self):
        if not self.menu_confirm_open:
            return

        board_x = self.board_x()
        overlay = pygame.Surface((BOARD_SIZE, HEIGHT), pygame.SRCALPHA)
        overlay.fill((15, 23, 42, 128))
        screen.blit(overlay, (board_x, 0))

        colors = self.colors()
        dialog_rect = pygame.Rect(board_x + BOARD_SIZE // 2 - 220, HEIGHT // 2 - 112, 440, 224)
        pygame.draw.rect(screen, colors["surface"], dialog_rect, border_radius=10)
        pygame.draw.rect(screen, colors["accent"], dialog_rect, 3, border_radius=10)
        draw_text(screen, "Keep this game?", font_large, colors["ink"], (dialog_rect.centerx, dialog_rect.y + 34), center=True)
        prompt_lines = wrap_text(
            "Resume this level later without changing the current position.",
            font_small,
            dialog_rect.width - 56,
            max_lines=2,
        )
        for index, line in enumerate(prompt_lines):
            draw_text(screen, line, font_small, colors["muted"], (dialog_rect.centerx, dialog_rect.y + 82 + index * 22), center=True)

        yes_button = self.make_button((dialog_rect.x + 70, dialog_rect.y + 146, 128, 46), "Yes", self.confirm_menu_save, selected=True)
        no_button = self.make_button((dialog_rect.x + 242, dialog_rect.y + 146, 128, 46), "No", self.decline_menu_save)
        self.buttons.append(yes_button)
        self.buttons.append(no_button)
        yes_button.draw(screen, font_small)
        no_button.draw(screen, font_small)

    def draw_sidebar(self):
        colors = self.colors()
        right_x = self.right_panel_x()
        panel_width = self.right_panel_width()
        panel_rect = pygame.Rect(right_x, 0, panel_width, HEIGHT)
        pygame.draw.rect(screen, colors["panel"], panel_rect)
        pygame.draw.line(screen, colors["border"], (right_x, 0), (right_x, HEIGHT), 2)

        if not self.right_sidebar_open:
            button = self.make_button((right_x + 6, 18, 30, 32), "<<", self.toggle_right_sidebar)
            self.buttons.append(button)
            button.draw(screen, font_tiny)
            draw_text(screen, "UI", font_tiny, colors["muted"], (right_x + 11, 64))
            return

        close_button = self.make_button((right_x + PANEL_WIDTH - 42, 18, 30, 32), ">>", self.toggle_right_sidebar)
        self.buttons.append(close_button)
        close_button.draw(screen, font_tiny)

        x = right_x + 18
        inner_w = PANEL_WIDTH - 36
        draw_text(screen, "Chess AI", font_large, colors["ink"], (x, 24))
        status_color = colors["danger"] if self.board.is_check() or self.clock_flagged() else colors["ink"]
        draw_text(screen, self.game_status(), font_small, status_color, (x, 78))

        info = [
            f"Level: {self.level_name()}",
            f"Board: {BOARD_THEMES[self.theme_index]['name']}",
            f"You: {'Both players' if self.is_two_player() else self.player_side_label()}",
            f"Moves: {self.board.fullmove_number}",
        ]

        for index, line in enumerate(info):
            draw_text(screen, line, font_tiny, colors["muted"], (x, 112 + index * 21))

        if self.clock_enabled:
            self.draw_clock_box(x, 204, inner_w, colors)
        elif self.help_move:
            move_text = f"Help: {self.help_move.uci()[:2]} to {self.help_move.uci()[2:4]}"
            draw_text(screen, move_text, font_small, colors["hint"], (x, 198))

        self.draw_sidebar_buttons(x, 256, inner_w)
        self.draw_active_panel(x, 438, inner_w, colors)

        for button in self.buttons:
            button.draw(screen, font_small)

    def draw_game(self):
        self.buttons = []
        colors = self.colors()
        screen.fill(colors["background"])
        board_surface = pygame.Surface((BOARD_SIZE, HEIGHT))
        board_surface.fill(colors["background"])
        is_3d = self.active_view_mode() == "3D"
        draw_chess_board(board_surface, BOARD_THEMES[self.theme_index], is_3d)
        draw_selection(
            board_surface,
            self.board,
            self.selected_square,
            self.last_ai_move,
            self.highlight_legal_moves,
            self.legal_targets(),
            self.board_flipped,
        )
        draw_help_move(board_surface, self.help_move, self.board_flipped)
        draw_pieces(board_surface, self.board, images, self.square_to_screen, is_3d)
        draw_coordinates(board_surface, self.board_flipped, font_small)
        self.draw_winner_overlay(board_surface)
        screen.blit(board_surface, (self.board_x(), 0))
        self.draw_captured_sidebar()
        self.draw_sidebar()
        self.draw_menu_save_prompt()

    def draw(self):
        if self.state == "menu":
            self.draw_menu()
        else:
            self.draw_game()

    def clear_chat(self):
        self.chat_messages = [("AI", "Fresh chat, same sharp board.")]
        self.chat_input = ""
        self.chat_active = False

    def trim_chat(self):
        self.chat_messages = self.chat_messages[-8:]

    def last_move_label(self):
        if not self.move_log:
            return None
        return self.move_log[-1][0].uci()

    def send_chat_message(self):
        message = self.chat_input.strip()
        if not message or self.chat_thinking:
            return

        self.chat_input = ""
        self.chat_messages.append(("You", message))
        self.trim_chat()
        self.chat_thinking = True
        thread = threading.Thread(target=self.fetch_chat_response, args=(message,), daemon=True)
        thread.start()

    def fetch_chat_response(self, message):
        try:
            response = chat_with_opponent(
                message=message,
                board_fen=self.board.fen(),
                status=self.game_status(),
                difficulty_name=self.level_name(),
                player_side=self.player_side_label(),
                last_move=self.last_move_label(),
            )
        except Exception:
            response = "OpenAI chat is unavailable right now."

        self.chat_messages.append(("AI", response))
        self.trim_chat()
        self.chat_thinking = False

    def load_music_library(self):
        if not MUSIC_LIBRARY_FILE.exists():
            return []

        try:
            songs = json.loads(MUSIC_LIBRARY_FILE.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return []

        if not isinstance(songs, list):
            return []

        unique_songs = []
        for song in songs:
            if isinstance(song, str) and song not in unique_songs:
                unique_songs.append(song)
            if len(unique_songs) == MAX_SONGS:
                break
        return unique_songs

    def save_music_library(self):
        try:
            MUSIC_LIBRARY_FILE.write_text(json.dumps(self.music_library, indent=2), encoding="utf-8")
        except OSError:
            self.music_status = "Could not save music library."

    def current_song(self):
        if not self.music_library:
            return None
        self.music_index = max(0, min(self.music_index, len(self.music_library) - 1))
        return self.music_library[self.music_index]

    def toggle_music_list(self):
        self.music_list_open = not self.music_list_open
        self.cancel_remove_current_song()
        self.music_list_scroll = max(0, min(self.music_list_scroll, max(0, len(self.music_library) - MUSIC_LIST_VISIBLE_ROWS)))

    def play_song_at(self, index):
        if index < 0 or index >= len(self.music_library):
            return
        self.cancel_remove_current_song()
        self.music_index = index
        self.music_start_offset_ms = 0
        self.play_current_song()

    def request_remove_current_song(self):
        if not self.current_song():
            self.music_status = "No song to remove."
            return
        self.music_remove_confirm = True
        self.music_remove_index = self.music_index

    def cancel_remove_current_song(self):
        self.music_remove_confirm = False
        self.music_remove_index = None

    def confirm_remove_current_song(self):
        if self.music_remove_index is not None and self.music_remove_index < len(self.music_library):
            self.music_index = self.music_remove_index
        self.cancel_remove_current_song()
        self.remove_current_song()

    def pick_music_files(self):
        if sys.platform == "darwin":
            script = """
            set pickedFiles to choose file with prompt "Add songs" of type {"mp3", "ogg", "wav", "flac", "m4a", "mid", "midi"} with multiple selections allowed
            set pickedPaths to ""
            repeat with pickedFile in pickedFiles
                set pickedPaths to pickedPaths & POSIX path of pickedFile & linefeed
            end repeat
            return pickedPaths
            """
            result = subprocess.run(
                ["osascript", "-e", script],
                capture_output=True,
                text=True,
                check=False,
            )
            if result.returncode != 0:
                return []
            return [line for line in result.stdout.splitlines() if line.strip()]

        self.music_status = "Add songs by editing music_library.json."
        return []

    def add_music_files(self):
        self.cancel_remove_current_song()
        if len(self.music_library) >= MAX_SONGS:
            self.music_status = "Music library is full."
            return

        filenames = self.pick_music_files()
        if not filenames:
            if self.music_status == "Music ready.":
                self.music_status = "No songs selected."
            return

        added = 0
        for filename in filenames:
            if len(self.music_library) >= MAX_SONGS:
                break
            if filename not in self.music_library:
                self.music_library.append(filename)
                added += 1

        if added:
            self.save_music_library()
            self.music_status = f"Added {added} song{'s' if added != 1 else ''}."
        else:
            self.music_status = "No new songs added."

    def load_music_duration(self, song):
        try:
            return int(pygame.mixer.Sound(song).get_length() * 1000)
        except pygame.error:
            return 0

    def music_elapsed_ms(self):
        if self.music_paused:
            return self.music_start_offset_ms
        if not self.music_playing or not pygame.mixer.get_init():
            return 0
        return min(
            self.music_track_length_ms or 24 * 60 * 60 * 1000,
            self.music_start_offset_ms + max(0, pygame.mixer.music.get_pos()),
        )

    def play_current_song(self, start_ms=0):
        if not pygame.mixer.get_init():
            self.music_status = "Audio mixer is unavailable."
            return

        song = self.current_song()
        if not song:
            self.music_status = "Add a song first."
            return
        if not os.path.exists(song):
            self.music_status = "Song file is missing."
            return

        try:
            pygame.mixer.music.load(song)
            pygame.mixer.music.play(start=max(0, start_ms) / 1000)
        except (pygame.error, TypeError):
            try:
                pygame.mixer.music.play()
                start_ms = 0
            except pygame.error:
                self.music_status = "This audio file could not play."
                return

        self.music_track_length_ms = self.load_music_duration(song)
        self.music_start_offset_ms = max(0, start_ms)
        self.music_playing = True
        self.music_paused = False
        self.music_status = f"Playing {os.path.basename(song)}"

    def seek_music(self, pos):
        if not self.music_library or not self.music_track_length_ms:
            return
        ratio = (pos[0] - self.music_slider_rect.x) / max(1, self.music_slider_rect.width)
        target_ms = int(max(0.0, min(1.0, ratio)) * self.music_track_length_ms)
        was_paused = self.music_paused
        self.play_current_song(target_ms)
        if was_paused and pygame.mixer.get_init():
            pygame.mixer.music.pause()
            self.music_paused = True

    def toggle_music_playback(self):
        if not self.music_library:
            self.music_status = "Add a song first."
            return
        if not pygame.mixer.get_init():
            self.music_status = "Audio mixer is unavailable."
            return

        if self.music_paused:
            resume_at = self.music_start_offset_ms
            self.play_current_song(resume_at)
            self.music_status = "Music resumed."
        elif self.music_playing and pygame.mixer.music.get_busy():
            self.music_start_offset_ms = self.music_elapsed_ms()
            pygame.mixer.music.pause()
            self.music_paused = True
            self.music_status = "Music paused."
        else:
            self.play_current_song()

    def stop_music(self):
        self.cancel_remove_current_song()
        if pygame.mixer.get_init():
            pygame.mixer.music.stop()
        self.music_playing = False
        self.music_paused = False
        self.music_start_offset_ms = 0
        self.music_status = "Music stopped."

    def next_song(self):
        self.cancel_remove_current_song()
        if not self.music_library:
            self.music_status = "Add a song first."
            return
        self.music_index = (self.music_index + 1) % len(self.music_library)
        self.music_start_offset_ms = 0
        self.play_current_song()

    def previous_song(self):
        self.cancel_remove_current_song()
        if not self.music_library:
            self.music_status = "Add a song first."
            return
        self.music_index = (self.music_index - 1) % len(self.music_library)
        self.music_start_offset_ms = 0
        self.play_current_song()

    def remove_current_song(self):
        self.cancel_remove_current_song()
        song = self.current_song()
        if not song:
            self.music_status = "No song to remove."
            return

        was_playing = self.music_playing
        if was_playing and pygame.mixer.get_init():
            pygame.mixer.music.stop()

        removed = os.path.basename(song)
        self.music_library.pop(self.music_index)
        if self.music_index >= len(self.music_library):
            self.music_index = max(0, len(self.music_library) - 1)
        self.music_playing = False
        self.music_paused = False
        self.music_start_offset_ms = 0
        self.music_track_length_ms = 0
        self.save_music_library()
        self.music_status = f"Removed {removed}."

    def handle_music_end(self):
        if self.music_playing and not self.music_paused and self.music_library:
            self.music_index = (self.music_index + 1) % len(self.music_library)
            self.music_start_offset_ms = 0
            self.play_current_song()


def main():
    game = ChessGame()

    while True:
        for event in pygame.event.get():
            game.handle_event(event)

        game.update_clock()
        game.update_match_history()
        game.draw()
        pygame.display.flip()
        clock.tick(FPS)


if __name__ == "__main__":
    main()
