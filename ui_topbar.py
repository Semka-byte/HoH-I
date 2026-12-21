"""
ui_topbar.py — Верхняя панель HoH I
Показывает: дату, ПП, стабильность, скорость игры
"""
import pygame


class TopBar:
    def __init__(self, screen_width, game_state):
        self.game_state = game_state
        self.height = 40
        self.width = screen_width
        self.surface = pygame.Surface((self.width, self.height))
        
        # Шрифты
        self.font = pygame.font.SysFont('Consolas', 14)
        self.font_bold = pygame.font.SysFont('Consolas', 14, bold=True)
        
        # Цвета
        self.bg_color = (25, 25, 35)
        self.text_color = (220, 220, 220)
        self.accent_color = (255, 200, 0)  # Золотой для ПП
        self.stability_color = (100, 200, 100)  # Зелёный
        self.date_color = (200, 200, 255)  # Голубой
    
    def draw(self, screen):
        """Отрисовка верхней панели"""
        self.surface.fill(self.bg_color)
        
        # === ДАТА (слева) ===
        date_text = self.game_state.get_date_string()
        date_surf = self.font_bold.render(date_text, True, self.date_color)
        self.surface.blit(date_surf, (10, 12))
        
        # === ПП (политическая власть) ===
        pp_text = f"⚡ {int(self.game_state.political_power)}"
        pp_surf = self.font.render(pp_text, True, self.accent_color)
        self.surface.blit(pp_surf, (200, 12))
        
        # === Стабильность ===
        stab = self.game_state.stability
        stab_color = (
            (200, 50, 50) if stab < 40 else
            (200, 200, 50) if stab < 70 else
            (100, 200, 100)
        )
        stab_text = f"📊 Стабильность: {int(stab)}%"
        stab_surf = self.font.render(stab_text, True, stab_color)
        self.surface.blit(stab_surf, (320, 12))
        
        # === Поддержка войны ===
        war_text = f"⚔️ Поддержка войны: {int(self.game_state.war_support)}%"
        war_surf = self.font.render(war_text, True, (200, 100, 100))
        self.surface.blit(war_surf, (520, 12))
        
        # === Скорость игры (справа) ===
        speed_text = f"Скорость: {self.game_state.game_speed}x"
        speed_surf = self.font.render(speed_text, True, self.text_color)
        speed_rect = speed_surf.get_rect(right=self.width - 10, centery=self.height // 2)
        self.surface.blit(speed_surf, speed_rect)
        
        # === Кнопка паузы/скорости ===
        # (обработчик клика будет в map_engine)
        
        screen.blit(self.surface, (0, 0))
    
    def handle_click(self, pos):
        """Обработка клика по верхней панели"""
        x, y = pos
        if y < self.height:
            # Клик по скорости игры — переключаем
            if x > self.width - 150:
                speeds = [1, 2, 3, 5]
                current_idx = speeds.index(self.game_state.game_speed)
                next_idx = (current_idx + 1) % len(speeds)
                self.game_state.game_speed = speeds[next_idx]
                return True
        return False