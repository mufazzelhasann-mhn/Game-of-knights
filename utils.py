import pygame

from config import ACCENT, BORDER, BUTTON, BUTTON_HOVER, INK


def draw_text(surface, text, font, color, pos, center=False):
    rendered = font.render(text, True, color)
    rect = rendered.get_rect()
    if center:
        rect.center = pos
    else:
        rect.topleft = pos
    surface.blit(rendered, rect)
    return rect


def load_sounds():
    sound_names = {
        "move": "assets/sounds/move.wav",
        "capture": "assets/sounds/capture.wav",
        "check": "assets/sounds/check.wav",
        "checkmate": "assets/sounds/checkmate.wav",
    }
    sounds = {}

    for name, filename in sound_names.items():
        try:
            sounds[name] = pygame.mixer.Sound(filename)
        except pygame.error:
            sounds[name] = None

    return sounds


class Button:
    def __init__(self, rect, text, callback, selected=False, colors=None):
        self.rect = pygame.Rect(rect)
        self.text = text
        self.callback = callback
        self.selected = selected
        self.colors = colors or {}

    def draw(self, surface, font):
        mouse_pos = pygame.mouse.get_pos()
        hovering = self.rect.collidepoint(mouse_pos)
        button_color = self.colors.get("button", BUTTON)
        hover_color = self.colors.get("button_hover", BUTTON_HOVER)
        accent = self.colors.get("accent", ACCENT)
        border = self.colors.get("border", BORDER)
        ink = self.colors.get("ink", INK)

        bg = hover_color if hovering else button_color
        border_color = accent if self.selected else border
        text_color = accent if self.selected else ink

        pygame.draw.rect(surface, bg, self.rect, border_radius=8)
        pygame.draw.rect(surface, border_color, self.rect, 2, border_radius=8)
        draw_text(surface, self.text, font, text_color, self.rect.center, center=True)

    def handle(self, event):
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            if self.rect.collidepoint(event.pos):
                self.callback()
                return True
        return False
