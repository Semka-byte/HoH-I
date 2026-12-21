"""
ui_focus_window.py — Окно дерева национальных фокусов
Открывается по клавише F
"""
import pygame
import json
from pathlib import Path


class FocusWindow:
    def __init__(self, screen_width, screen_height, game_state,
                 focus_tree_path="focus_trees/ni_focus_tree.json"):
        self.game_state = game_state
        self.width = screen_width
        self.height = screen_height
        self.visible = False

        # Загружаем дерево фокусов
        self.focus_tree = self._load_focus_tree(focus_tree_path)

        # Параметры отображения
        self.node_width = 180
        self.node_height = 60
        self.step_x = 220
        self.step_y = 100
        self.offset_x = self.width // 2
        self.offset_y = 80
        self.scroll_x = 0
        self.scroll_y = 0

        # Состояние
        self.hovered_node = None
        self.selected_node = None
        self.tooltip_text = ""

        # Шрифты
        self.font_title = pygame.font.SysFont('Consolas', 13, bold=True)
        self.font_desc = pygame.font.SysFont('Consolas', 11)
        self.font_small = pygame.font.SysFont('Consolas', 10)

        # Цвета
        self.bg_color = (30, 30, 45, 240)
        self.node_available = (60, 80, 120)
        self.node_active = (200, 180, 50)
        self.node_completed = (80, 150, 80)
        self.node_locked = (50, 50, 50)
        self.line_color = (100, 100, 120)
        self.text_color = (240, 240, 240)

    # -------------------------------------------------------------------------
    def _load_focus_tree(self, path):
        """Загружает JSON с фокусами"""
        p = Path(path)
        if not p.exists():
            print(f"⚠️ Файл фокусов не найден: {path}")
            return {"tag": "NI", "nodes": []}
        with open(p, 'r', encoding='utf-8') as f:
            return json.load(f)

    def toggle(self):
        """Показать/скрыть окно"""
        self.visible = not self.visible

    def _get_node_screen_pos(self, node):
        """Вычисляет экранные координаты узла"""
        x = self.offset_x + node['x'] * self.step_x + self.scroll_x
        y = self.offset_y + node['y'] * self.step_y + self.scroll_y
        return x, y

    def _is_node_available(self, node):
        """Проверяет, доступен ли фокус"""
        prereqs = node.get('prerequisites', [])
        for prereq_id in prereqs:
            if prereq_id not in self.game_state.completed_focuses:
                return False
        return True

    def _is_node_completed(self, node):
        return node['id'] in self.game_state.completed_focuses

    # -------------------------------------------------------------------------
    def draw(self, screen):
        """Отрисовка окна фокусов"""
        if not self.visible:
            return

        # Полупрозрачный фон
        overlay = pygame.Surface((self.width, self.height - 40))
        overlay.fill((20, 20, 35))
        overlay.set_alpha(230)
        screen.blit(overlay, (0, 40))

        # Заголовок
        title = self.font_title.render(
            f"ДЕРЕВО ФОКУСОВ: {self.focus_tree.get('tag', 'НИ')}",
            True, self.text_color
        )
        screen.blit(title, (10, 50))

        # Рисуем связи (линии)
        for node in self.focus_tree.get('nodes', []):
            prereqs = node.get('prerequisites', [])
            nx, ny = self._get_node_screen_pos(node)
            for prereq_id in prereqs:
                parent = self._find_node(prereq_id)
                if parent:
                    px, py = self._get_node_screen_pos(parent)
                    pygame.draw.line(
                        screen, self.line_color,
                        (px, py + self.node_height // 2),
                        (nx, ny - self.node_height // 2),
                        2
                    )

        # Рисуем узлы
        self.hovered_node = None
        for node in self.focus_tree.get('nodes', []):
            nx, ny = self._get_node_screen_pos(node)
            self._draw_node(screen, node, nx, ny)

        # Тултип
        if self.tooltip_text:
            self._draw_tooltip(screen)

    # -------------------------------------------------------------------------
    def _draw_node(self, screen, node, x, y):
        """Рисует один узел фокуса"""
        available = self._is_node_available(node)
        completed = self._is_node_completed(node)
        is_current = self.game_state.current_focus == node['id']

        # Определяем цвет
        if completed:
            color = self.node_completed
        elif is_current:
            color = self.node_active
        elif available:
            color = self.node_available
        else:
            color = self.node_locked

        # Прямоугольник узла
        rect = pygame.Rect(
            x - self.node_width // 2,
            y - self.node_height // 2,
            self.node_width,
            self.node_height
        )
        pygame.draw.rect(screen, color, rect, border_radius=6)
        pygame.draw.rect(screen, (255, 255, 255), rect, 1, border_radius=6)

        # Название (обрезка если длинное)
        name = node.get('name', 'Без названия')
        if len(name) > 22:
            name = name[:20] + '...'
        name_surf = self.font_title.render(name, True, self.text_color)
        name_rect = name_surf.get_rect(center=(x, y - 8))
        screen.blit(name_surf, name_rect)

        # Дни
        days = node.get('cost_days', 0)
        days_surf = self.font_small.render(f"{days} дн.", True, (200, 200, 200))
        days_rect = days_surf.get_rect(center=(x, y + 15))
        screen.blit(days_surf, days_rect)

        # Прогресс-бар если активен
        if is_current and self.game_state.focus_progress > 0:
            progress = min(1.0, self.game_state.focus_progress / days)
            bar_rect = pygame.Rect(rect.left + 5, rect.bottom - 8,
                                   rect.width - 10, 4)
            pygame.draw.rect(screen, (255, 255, 255), bar_rect)
            fill_rect = pygame.Rect(bar_rect.left, bar_rect.top,
                                    int(bar_rect.width * progress), 4)
            pygame.draw.rect(screen, (100, 255, 100), fill_rect)

        # Замок если недоступен
        if not available and not completed:
            lock_surf = self.font_small.render("🔒", True, (150, 150, 150))
            screen.blit(lock_surf, (rect.right - 20, rect.top + 5))

    # -------------------------------------------------------------------------
    def _draw_tooltip(self, screen):
        """Рисует тултип с описанием фокуса"""
        if not self.tooltip_text:
            return
        font = self.font_desc
        lines = self.tooltip_text.split('\n')
        padding = 10
        line_height = 16

        # ИСПРАВЛЕНИЕ: font.size(l)[0] вместо font.line_length(l)
        width = max(font.size(l)[0] for l in lines) + padding * 2
        height = len(lines) * line_height + padding * 2

        mx, my = pygame.mouse.get_pos()
        tooltip_rect = pygame.Rect(mx + 15, my + 15, width, height)

        # Ограничение по экрану
        if tooltip_rect.right > self.width:
            tooltip_rect.left = mx - width - 15
        if tooltip_rect.bottom > self.height:
            tooltip_rect.top = my - height - 15

        pygame.draw.rect(screen, (40, 40, 60), tooltip_rect)
        pygame.draw.rect(screen, (200, 200, 200), tooltip_rect, 1)

        for i, line in enumerate(lines):
            surf = font.render(line, True, self.text_color)
            screen.blit(surf, (tooltip_rect.left + padding,
                               tooltip_rect.top + padding + i * line_height))

    # -------------------------------------------------------------------------
    def _find_node(self, node_id):
        for node in self.focus_tree.get('nodes', []):
            if node['id'] == node_id:
                return node
        return None

    def handle_click(self, pos):
        """Обработка клика по узлу"""
        if not self.visible:
            return False

        mx, my = pos
        for node in self.focus_tree.get('nodes', []):
            nx, ny = self._get_node_screen_pos(node)
            rect = pygame.Rect(
                nx - self.node_width // 2,
                ny - self.node_height // 2,
                self.node_width,
                self.node_height
            )
            if rect.collidepoint(mx, my):
                # Пытаемся начать фокус
                if self._is_node_available(node) and not self._is_node_completed(node):
                    if not self.game_state.current_focus:
                        self.game_state.current_focus = node['id']
                        self.game_state.focus_progress = 0
                        print(f"🎯 Начат фокус: {node['name']}")
                        return True
                return True
        return False

    def handle_hover(self, pos):
        """Обработка наведения мыши"""
        if not self.visible:
            self.tooltip_text = ""
            return

        mx, my = pos
        self.tooltip_text = ""
        for node in self.focus_tree.get('nodes', []):
            nx, ny = self._get_node_screen_pos(node)
            rect = pygame.Rect(
                nx - self.node_width // 2,
                ny - self.node_height // 2,
                self.node_width,
                self.node_height
            )
            if rect.collidepoint(mx, my):
                self.tooltip_text = f"{node.get('name', '')}\n{node.get('desc', '')}"
                return

    def handle_scroll(self, direction):
        """Прокрутка дерева колёсиком"""
        if not self.visible:
            return
        if direction == 'up':
            self.scroll_y += 30
        elif direction == 'down':
            self.scroll_y -= 30
        elif direction == 'left':
            self.scroll_x += 30
        elif direction == 'right':
            self.scroll_x -= 30