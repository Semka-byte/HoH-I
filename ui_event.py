"""
ui_event.py — Система всплывающих ивентов (стиль HoI4)
"""
import pygame


# Цвета HoI4
HOI4_BG = (25, 25, 35)
HOI4_BORDER = (120, 120, 140)
HOI4_TITLE = (220, 200, 150)
HOI4_TEXT = (230, 230, 230)
HOI4_BUTTON = (60, 70, 90)
HOI4_BUTTON_HOVER = (90, 110, 140)
HOI4_BUTTON_SELECTED = (150, 130, 80)


class EventWindow:
    def __init__(self, screen_width, screen_height, game_state):
        self.game_state = game_state
        self.width = screen_width
        self.height = screen_height
        self.font_title = pygame.font.SysFont('Consolas', 18, bold=True)
        self.font_text = pygame.font.SysFont('Consolas', 13)
        self.font_option = pygame.font.SysFont('Consolas', 13, bold=True)
        self.font_small = pygame.font.SysFont('Consolas', 11)

    def draw(self, screen):
        """Отрисовка активного ивента"""
        event = self.game_state.active_event
        if not event:
            return

        # Затемнение фона
        overlay = pygame.Surface((self.width, self.height))
        overlay.fill((0, 0, 0))
        overlay.set_alpha(180)
        screen.blit(overlay, (0, 0))

        # Окно ивента (стиль HoI4)
        win_width = 650
        win_height = 450
        win_x = (self.width - win_width) // 2
        win_y = (self.height - win_height) // 2

        # Фон окна
        pygame.draw.rect(screen, HOI4_BG, (win_x, win_y, win_width, win_height))
        pygame.draw.rect(screen, HOI4_BORDER, (win_x, win_y, win_width, win_height), 2)

        # Заголовок
        title = self.font_title.render(event.get('title', 'Событие'), True, HOI4_TITLE)
        screen.blit(title, (win_x + 20, win_y + 20))

        # Разделитель
        pygame.draw.line(screen, HOI4_BORDER, (win_x + 20, win_y + 50), (win_x + win_width - 20, win_y + 50), 1)

        # Текст
        text = event.get('description', '') or event.get('desc', '')
        words = text.split()
        lines = []
        current_line = ""
        for word in words:
            test_line = current_line + word + " "
            if self.font_text.size(test_line)[0] < win_width - 40:
                current_line = test_line
            else:
                lines.append(current_line)
                current_line = word + " "
        if current_line:
            lines.append(current_line)

        y_pos = win_y + 65
        for line in lines[:10]:
            surf = self.font_text.render(line, True, HOI4_TEXT)
            screen.blit(surf, (win_x + 20, y_pos))
            y_pos += 20

        # Кнопки выбора
        options = event.get('options', [])
        if not options:
            # Для ивента выбора страны — специальные варианты
            if event.get('type') == 'country_selection':
                options = [
                    {'text': '👑 Новосибирская Империя (НИ)', 'effects': {'country': 'NI'}},
                    {'text': '🏛️ Российская Народная Республика (РНР)', 'effects': {'country': 'RNR'}},
                    {'text': '⚔️ Северно-Сибирская Орда (ССО)', 'effects': {'country': 'SSO'}},
                    {'text': '🌊 Дальневосточная СДР (ДВСДР)', 'effects': {'country': 'DVSDR'}},
                    {'text': '📚 Литературная Народная Республика (ЛНР)', 'effects': {'country': 'LNR'}},
                ]
            else:
                options = [{'text': 'Продолжить', 'effects': {}}]

        btn_y = win_y + win_height - 80
        btn_height = 45
        btn_width = (win_width - 60) // len(options) if options else 0

        for i, option in enumerate(options):
            btn_x = win_x + 20 + i * (btn_width + 10)
            btn_rect = pygame.Rect(btn_x, btn_y, btn_width, btn_height)

            # Проверка наведения
            mouse_pos = pygame.mouse.get_pos()
            if btn_rect.collidepoint(mouse_pos):
                pygame.draw.rect(screen, HOI4_BUTTON_HOVER, btn_rect)
            else:
                pygame.draw.rect(screen, HOI4_BUTTON, btn_rect)

            pygame.draw.rect(screen, HOI4_BORDER, btn_rect, 1)

            # Текст кнопки
            text_surf = self.font_option.render(
                option.get('text', f'Вариант {i+1}'), True, HOI4_TEXT
            )
            text_rect = text_surf.get_rect(center=btn_rect.center)
            screen.blit(text_surf, text_rect)

    def handle_click(self, pos):
        """Обработка клика по кнопкам ивента"""
        event = self.game_state.active_event
        if not event:
            return None

        win_width = 650
        win_height = 450
        win_x = (self.width - win_width) // 2
        win_y = (self.height - win_height) // 2

        options = event.get('options', [])
        if not options:
            if event.get('type') == 'country_selection':
                options = [
                    {'text': '👑 Новосибирская Империя (НИ)', 'effects': {'country': 'NI'}},
                    {'text': '🏛️ Российская Народная Республика (РНР)', 'effects': {'country': 'RNR'}},
                    {'text': '⚔️ Северно-Сибирская Орда (ССО)', 'effects': {'country': 'SSO'}},
                    {'text': '🌊 Дальневосточная СДР (ДВСДР)', 'effects': {'country': 'DVSDR'}},
                    {'text': '📚 Литературная Народная Республика (ЛНР)', 'effects': {'country': 'LNR'}},
                ]
            else:
                options = [{'text': 'Продолжить', 'effects': {}}]

        btn_y = win_y + win_height - 80
        btn_height = 45
        btn_width = (win_width - 60) // len(options) if options else 0

        for i, option in enumerate(options):
            btn_x = win_x + 20 + i * (btn_width + 10)
            btn_rect = pygame.Rect(btn_x, btn_y, btn_width, btn_height)

            if btn_rect.collidepoint(pos):
                effects = option.get('effects', {})
                self._apply_effects(effects)
                self.game_state.close_event()
                return option

        return None

    def _apply_effects(self, effects):
        """Применяет эффекты выбранного варианта"""
        if 'country' in effects:
            self.game_state.select_country(effects['country'])
        if 'stability' in effects:
            self.game_state.stability = max(0, min(100, self.game_state.stability + effects['stability']))
        if 'political_power' in effects:
            self.game_state.political_power += effects['political_power']
        if 'war_support' in effects:
            self.game_state.war_support = max(0, min(100, self.game_state.war_support + effects['war_support']))