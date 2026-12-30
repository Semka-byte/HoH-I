"""
ui_focus_window.py — Окно дерева национальных фокусов
Открывается по клавише F
Поддерживает прокрутку и зум (колёсико с Ctrl / клавиши +/-).
"""
import json
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import pygame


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

        # Зум: 1.0 — исходный масштаб; прокрутка хранится в мировых единицах
        self.zoom: float = 1.0
        self.min_zoom: float = 0.5
        self.max_zoom: float = 2.0
        self.zoom_factor: float = 1.15
        # Свободный отступ (в экранных пикселях) при ограничении прокрутки
        self.scroll_margin: int = 60

        # Состояние
        self.hovered_node = None
        self.selected_node = None
        self.tooltip_text = ""

        # Шрифты (базовые — для заголовка и тултипа; для узлов масштабируются)
        self.font_title = pygame.font.SysFont('Consolas', 13, bold=True)
        self.font_desc = pygame.font.SysFont('Consolas', 11)
        self.font_small = pygame.font.SysFont('Consolas', 10)
        self._scaled_font_cache: Dict[float, Tuple[Any, Any, Any]] = {}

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
        """Показать/скрыть окно и сбросить зум/прокрутку/наведение."""
        self.visible = not self.visible
        self.zoom = 1.0
        self.scroll_x = 0
        self.scroll_y = 0
        self.hovered_node = None
        self.selected_node = None
        self.tooltip_text = ""

    # -------------------------------------------------------------------------
    # Преобразования координат: мир (дерево) <-> экран
    # screen_x = offset_x + (world_x - scroll_x) * zoom
    # world_x  = (screen_x - offset_x) / zoom + scroll_x
    # -------------------------------------------------------------------------
    def _get_node_world_pos(self, node) -> Tuple[float, float]:
        """Мировые координаты центра узла (без зума и прокрутки)."""
        return node.get('x', 0) * self.step_x, node.get('y', 0) * self.step_y

    def _get_node_screen_pos(self, node) -> Tuple[float, float]:
        """Вычисляет экранные координаты узла с учётом зума и прокрутки."""
        wx, wy = self._get_node_world_pos(node)
        x = self.offset_x + (wx - self.scroll_x) * self.zoom
        y = self.offset_y + (wy - self.scroll_y) * self.zoom
        return x, y

    def _screen_to_world(self, pos) -> Tuple[float, float]:
        """Обратное преобразование: экранные координаты -> мировые."""
        mx, my = pos
        world_x = (mx - self.offset_x + self.scroll_x * self.zoom) / self.zoom
        world_y = (my - self.offset_y + self.scroll_y * self.zoom) / self.zoom
        return world_x, world_y

    def _world_to_screen(self, world_x: float, world_y: float) -> Tuple[float, float]:
        """Прямое преобразование: мировые координаты -> экранные."""
        x = self.offset_x + (world_x - self.scroll_x) * self.zoom
        y = self.offset_y + (world_y - self.scroll_y) * self.zoom
        return x, y

    def _is_node_available(self, node):
        """Проверяет, доступен ли фокус"""
        completed = getattr(self.game_state, 'completed_focuses', set()) or set()
        prereqs = node.get('prerequisites', [])
        for prereq_id in prereqs:
            if prereq_id not in completed:
                return False

        # Кросс-ссылка НИ→ЛНР
        required_focus = node.get('requires_focus_from_ni')
        if isinstance(required_focus, str) and required_focus:
            player_country = str(
                getattr(self.game_state, 'player_country', '') or ''
            ).strip().upper()
            if player_country == 'LNR':
                # Для ЛНР мирный путь открывается после диалога с НИ:
                # фокусы дерева НИ игроку за ЛНР недоступны.
                if 'attempt_dialogue_with_ni' not in completed:
                    return False
            elif player_country != 'NI' and required_focus not in completed:
                return False
        return True

    def _is_node_completed(self, node):
        return node['id'] in self.game_state.completed_focuses

    def _get_ni_focus_name(self, focus_id: str) -> str:
        """Возвращает название фокуса НИ по id; если не найдено — сам id."""
        ni_tree_path = (
            Path(__file__).resolve().parent
            / "focus_trees"
            / "ni_focus_tree.json"
        )
        ni_tree = self._load_focus_tree(str(ni_tree_path))
        for ni_node in ni_tree.get("nodes", []):
            if ni_node.get("id") == focus_id:
                return str(ni_node.get("name") or focus_id)
        return focus_id

    # -------------------------------------------------------------------------
    def handle_zoom(self, direction: int, mouse_pos: Optional[Tuple[int, int]] = None) -> None:
        """Изменить масштаб дерева.

        direction > 0 — приблизить, direction < 0 — отдалить.
        Если задан mouse_pos, точка дерева под курсором остаётся на месте,
        иначе зум идёт из центра окна.
        """
        if direction == 0:
            return
        factor = self.zoom_factor if direction > 0 else 1.0 / self.zoom_factor
        old_zoom = self.zoom
        new_zoom = max(self.min_zoom, min(self.max_zoom, old_zoom * factor))
        if abs(new_zoom - old_zoom) < 1e-9:
            return

        if mouse_pos is not None:
            anchor_x, anchor_y = mouse_pos
        else:
            anchor_x = self.width / 2.0
            anchor_y = (40 + self.height) / 2.0  # центр области под TopBar

        # Мировая точка, находящаяся под якорем до зума
        world_x, world_y = self._screen_to_world((anchor_x, anchor_y))

        self.zoom = new_zoom

        # Подбираем прокрутку так, чтобы мировая точка осталась под якорем
        self.scroll_x = world_x - (anchor_x - self.offset_x) / new_zoom
        self.scroll_y = world_y - (anchor_y - self.offset_y) / new_zoom
        self._clamp_scroll()

    def _clamp_scroll(self) -> None:
        """Ограничивает прокрутку размерами дерева с учётом зума."""
        nodes: List[Dict[str, Any]] = self.focus_tree.get('nodes', [])
        if not nodes:
            self.scroll_x = 0
            self.scroll_y = 0
            return

        zoom = self.zoom
        half_w = self.node_width / 2.0
        half_h = self.node_height / 2.0

        xs = [self._get_node_world_pos(n)[0] for n in nodes]
        ys = [self._get_node_world_pos(n)[1] for n in nodes]
        min_x = min(xs) - half_w
        max_x = max(xs) + half_w
        min_y = min(ys) - half_h
        max_y = max(ys) + half_h

        margin = self.scroll_margin
        top = 40  # высота TopBar

        # --- Горизонталь ---
        content_w = (max_x - min_x) * zoom
        if content_w + 2 * margin >= self.width:
            # Дерево шире окна: края не даём утащить за пределы экрана
            low_x = min_x + (self.offset_x - margin) / zoom
            high_x = max_x - (self.width - margin - self.offset_x) / zoom
        else:
            # Дерево помещается: держим его целиком в окне
            low_x = max_x - (self.width - margin - self.offset_x) / zoom
            high_x = min_x + (self.offset_x - margin) / zoom
        if low_x > high_x:
            self.scroll_x = (min_x + max_x) / 2.0
        else:
            self.scroll_x = max(low_x, min(high_x, self.scroll_x))

        # --- Вертикаль ---
        content_h = (max_y - min_y) * zoom
        viewport_h = self.height - top
        if content_h + 2 * margin >= viewport_h:
            low_y = min_y + (self.offset_y - top - margin) / zoom
            high_y = max_y - (self.height - margin - self.offset_y) / zoom
        else:
            low_y = max_y - (self.height - margin - self.offset_y) / zoom
            high_y = min_y + (self.offset_y - top - margin) / zoom
        if low_y > high_y:
            # Центрируем по вертикали видимой области
            center_screen = (top + self.height) / 2.0
            self.scroll_y = (min_y + max_y) / 2.0 - (center_screen - self.offset_y) / zoom
        else:
            self.scroll_y = max(low_y, min(high_y, self.scroll_y))

    def _get_scaled_fonts(self):
        """Возвращает шрифты узлов, масштабированные под текущий зум."""
        key = round(self.zoom, 2)
        cached = self._scaled_font_cache.get(key)
        if cached is not None:
            return cached
        title_size = max(6, int(round(13 * self.zoom)))
        desc_size = max(6, int(round(11 * self.zoom)))
        small_size = max(6, int(round(10 * self.zoom)))
        fonts = (
            pygame.font.SysFont('Consolas', title_size, bold=True),
            pygame.font.SysFont('Consolas', desc_size),
            pygame.font.SysFont('Consolas', small_size),
        )
        self._scaled_font_cache[key] = fonts
        return fonts

    @staticmethod
    def _fit_text(text: str, font, max_width: int) -> str:
        """Обрезает строку многоточием, чтобы она влезла в max_width."""
        if max_width <= 0:
            return ""
        if font.size(text)[0] <= max_width:
            return text
        trimmed = text
        while len(trimmed) > 1 and font.size(trimmed + '...')[0] > max_width:
            trimmed = trimmed[:-1]
        return trimmed + '...'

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

        zoom = self.zoom
        nodes = self.focus_tree.get('nodes', [])
        node_w = max(1, int(round(self.node_width * zoom)))
        node_h = max(1, int(round(self.node_height * zoom)))
        half_h = node_h // 2
        line_width = max(1, int(round(2 * zoom)))

        # Рисуем связи (линии) между масштабированными центрами узлов
        for node in nodes:
            prereqs = node.get('prerequisites', [])
            nx, ny = self._get_node_screen_pos(node)
            for prereq_id in prereqs:
                parent = self._find_node(prereq_id)
                if parent:
                    px, py = self._get_node_screen_pos(parent)
                    pygame.draw.line(
                        screen, self.line_color,
                        (int(round(px)), int(round(py + half_h))),
                        (int(round(nx)), int(round(ny - half_h))),
                        line_width
                    )

        # Рисуем узлы
        self.hovered_node = None
        for node in nodes:
            nx, ny = self._get_node_screen_pos(node)
            self._draw_node(screen, node, nx, ny, node_w, node_h)

        # Тултип
        if self.tooltip_text:
            self._draw_tooltip(screen)

    # -------------------------------------------------------------------------
    def _draw_node(self, screen, node, x, y, node_w=None, node_h=None):
        """Рисует один узел фокуса (размеры масштабируются зумом)."""
        zoom = self.zoom
        if node_w is None:
            node_w = max(1, int(round(self.node_width * zoom)))
        if node_h is None:
            node_h = max(1, int(round(self.node_height * zoom)))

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

        cx = int(round(x))
        cy = int(round(y))

        # Прямоугольник узла
        rect = pygame.Rect(
            cx - node_w // 2,
            cy - node_h // 2,
            node_w,
            node_h
        )
        radius = max(2, int(round(6 * zoom)))
        pygame.draw.rect(screen, color, rect, border_radius=radius)
        pygame.draw.rect(screen, (255, 255, 255), rect, 1, border_radius=radius)

        font_title, _font_desc, font_small = self._get_scaled_fonts()

        # Название (обрезка под ширину узла)
        name = node.get('name', 'Без названия')
        name = self._fit_text(name, font_title, node_w - 8)
        name_surf = font_title.render(name, True, self.text_color)
        name_rect = name_surf.get_rect(center=(cx, int(round(cy - 8 * zoom))))
        screen.blit(name_surf, name_rect)

        # Дни
        days = node.get('cost_days', 0)
        days_surf = font_small.render(f"{days} дн.", True, (200, 200, 200))
        days_rect = days_surf.get_rect(center=(cx, int(round(cy + 15 * zoom))))
        screen.blit(days_surf, days_rect)

        # Прогресс-бар если активен
        if is_current and self.game_state.focus_progress > 0 and days:
            progress = min(1.0, self.game_state.focus_progress / days)
            bar_pad = max(1, int(round(5 * zoom)))
            bar_h = max(1, int(round(4 * zoom)))
            bar_y = rect.bottom - max(2, int(round(8 * zoom)))
            bar_rect = pygame.Rect(rect.left + bar_pad, bar_y,
                                   max(1, rect.width - 2 * bar_pad), bar_h)
            pygame.draw.rect(screen, (255, 255, 255), bar_rect)
            fill_rect = pygame.Rect(bar_rect.left, bar_rect.top,
                                    int(bar_rect.width * progress), bar_h)
            pygame.draw.rect(screen, (100, 255, 100), fill_rect)

        # Замок если недоступен
        if not available and not completed:
            lock_surf = font_small.render("🔒", True, (150, 150, 150))
            lock_x = rect.right - max(8, int(round(20 * zoom)))
            lock_y = rect.top + max(2, int(round(5 * zoom)))
            screen.blit(lock_surf, (lock_x, lock_y))

            # Пояснение к блокировке именно из-за required-фокуса НИ
            # (а не из-за prerequisites). Строку добавляем только к тултипу
            # наведённого узла и только один раз.
            completed_focuses = (
                getattr(self.game_state, "completed_focuses", set()) or set()
            )
            prereqs_done = all(
                prereq_id in completed_focuses
                for prereq_id in node.get("prerequisites", [])
            )
            required_id = node.get("requires_focus_from_ni")
            player_country = str(
                getattr(self.game_state, "player_country", "") or ""
            ).strip().upper()
            requires_blocked = (
                isinstance(required_id, str)
                and bool(required_id)
                and player_country not in ("NI", "LNR")
                and required_id not in completed_focuses
            )

            tooltip_first_line = self.tooltip_text.split("\n", 1)[0]
            if (prereqs_done and requires_blocked
                    and tooltip_first_line == node.get("name", "")):
                prefix = "🔗 Требуется завершить в НИ: "
                if prefix not in self.tooltip_text:
                    required_name = self._get_ni_focus_name(required_id)
                    self.tooltip_text += f"\n{prefix}{required_name}"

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

    def _node_world_rect(self, node) -> pygame.Rect:
        """Прямоугольник узла в мировых координатах (без зума/прокрутки)."""
        wx, wy = self._get_node_world_pos(node)
        return pygame.Rect(
            int(round(wx)) - self.node_width // 2,
            int(round(wy)) - self.node_height // 2,
            self.node_width,
            self.node_height
        )

    def handle_click(self, pos):
        """Обработка клика по узлу (координаты через обратное преобразование)."""
        if not self.visible:
            return False

        world_x, world_y = self._screen_to_world(pos)
        for node in self.focus_tree.get('nodes', []):
            rect = self._node_world_rect(node)
            if rect.collidepoint(world_x, world_y):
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
        """Обработка наведения мыши (координаты через обратное преобразование)."""
        if not self.visible:
            self.tooltip_text = ""
            return

        world_x, world_y = self._screen_to_world(pos)
        self.tooltip_text = ""
        for node in self.focus_tree.get('nodes', []):
            rect = self._node_world_rect(node)
            if rect.collidepoint(world_x, world_y):
                self.tooltip_text = f"{node.get('name', '')}\n{node.get('desc', '')}"
                return

    def handle_scroll(self, direction):
        """Прокрутка дерева колёсиком (шаг сохраняет экранный размер)."""
        if not self.visible:
            return
        step = 30.0 / max(self.zoom, 0.01)
        if direction == 'up':
            self.scroll_y -= step
        elif direction == 'down':
            self.scroll_y += step
        elif direction == 'left':
            self.scroll_x -= step
        elif direction == 'right':
            self.scroll_x += step
        self._clamp_scroll()
