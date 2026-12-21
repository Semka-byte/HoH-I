"""
ui_country.py — Окно информации о провинции (стиль HoI4)
"""
import pygame


class CountryWindow:
    def __init__(self, screen_width, screen_height):
        self.width = 320
        self.height = 480
        self.screen_width = screen_width
        self.screen_height = screen_height
        self.visible = False
        self.selected_province = None

        # Шрифты
        self.font_title = pygame.font.SysFont('Consolas', 16, bold=True)
        self.font_text = pygame.font.SysFont('Consolas', 12)
        self.font_small = pygame.font.SysFont('Consolas', 11)
        self.font_label = pygame.font.SysFont('Consolas', 11, bold=True)

        # Цвета HoI4
        self.bg_color = (30, 30, 40)
        self.border_color = (100, 100, 120)
        self.text_color = (230, 230, 230)
        self.label_color = (150, 150, 170)
        self.close_btn_color = (120, 50, 50)
        self.close_btn_hover = (180, 70, 70)

    def show(self, province):
        """Показать окно для провинции"""
        self.selected_province = province
        self.visible = True

    def hide(self):
        self.visible = False
        self.selected_province = None

    def draw(self, screen):
        if not self.visible or not self.selected_province:
            return

        p = self.selected_province
        x = self.screen_width - self.width - 20
        y = 60

        # Фон окна
        pygame.draw.rect(screen, self.bg_color, (x, y, self.width, self.height))
        pygame.draw.rect(screen, self.border_color, (x, y, self.width, self.height), 2)

        # Заголовок
        title = self.font_title.render(p.display_name, True, self.text_color)
        screen.blit(title, (x + 15, y + 15))

        # Кнопка закрытия
        close_rect = pygame.Rect(x + self.width - 35, y + 10, 25, 25)
        mouse_pos = pygame.mouse.get_pos()
        if close_rect.collidepoint(mouse_pos):
            pygame.draw.rect(screen, self.close_btn_hover, close_rect)
        else:
            pygame.draw.rect(screen, self.close_btn_color, close_rect)
        close_text = self.font_small.render("X", True, (255, 255, 255))
        close_rect_text = close_text.get_rect(center=close_rect.center)
        screen.blit(close_text, close_rect_text)

        # Разделитель
        pygame.draw.line(screen, self.border_color, (x + 15, y + 45), (x + self.width - 15, y + 45), 1)

        # Информация
        info_y = y + 55
        lines = [
            ("Владелец:", p.owner or "Нейтральная"),
            ("Страна:", p.country),
            ("Код:", p.iso_code),
            ("Тип:", p.region_type),
            ("Площадь:", f"{p.area_km2:,.0f} км²"),
            ("Координаты:", f"{p.center_lat:.2f}, {p.center_lon:.2f}"),
        ]

        for label, value in lines:
            label_surf = self.font_label.render(label, True, self.label_color)
            value_surf = self.font_text.render(str(value), True, self.text_color)
            screen.blit(label_surf, (x + 15, info_y))
            screen.blit(value_surf, (x + 120, info_y))
            info_y += 25

    def handle_click(self, pos):
        """Обработка клика"""
        if not self.visible:
            return False

        mx, my = pos
        x = self.screen_width - self.width - 20
        y = 60

        # Кнопка закрытия
        close_rect = pygame.Rect(x + self.width - 35, y + 10, 25, 25)
        if close_rect.collidepoint(mx, my):
            self.hide()
            return True

        return True  # Клик внутри окна — не передаём карте