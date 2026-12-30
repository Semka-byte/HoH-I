"""
ui_country_window.py — меню стран HoH I.

Окно открывается клавишей C и показывает список государств HoH I.
Клик по стране открывает карточку с информацией о столице, госстрое,
идеологии, лидере и отношениях с игроком (если они есть в game_state).
Стиль выдержан в духе TopBar и FocusWindow: тёмный фон, золотая рамка,
шрифт Consolas. Закрывается клавишами C / ESC или кнопкой X.
"""
from typing import Any, Dict, List, Optional, Tuple

import pygame

from map_engine import HOH_COLORS


# ---------------------------------------------------------------------------
# Справочник стран HoH I (согласован с country.py и TECH.md)
# ---------------------------------------------------------------------------
COUNTRIES: List[Dict[str, str]] = [
    {
        "code": "NI",
        "name": "Новосибирская Империя",
        "capital": "Новосибирск",
        "government": "Монархия",
        "ideology": "Технократическая монархия",
        "leader": "Семён I Ермаков",
    },
    {
        "code": "LNR",
        "name": "Литературная Народная Республика",
        "capital": "Москва",
        "government": "Литературная республика",
        "ideology": "Литературный коммунизм",
        "leader": "Моника (Председатель)",
    },
    {
        "code": "RNR",
        "name": "Российская Народная Республика",
        "capital": "Москва",
        "government": "Республика",
        "ideology": "Хаотичная демократия",
        "leader": "Александр Кравцов",
    },
    {
        "code": "SSO",
        "name": "Северно-Сибирская Орда",
        "capital": "Якутск",
        "government": "Племенной строй",
        "ideology": "Тюрко-монгольское возрождение",
        "leader": "Хан Орды",
    },
    {
        "code": "DVSDR",
        "name": "Дальневосточная Социал-Демократическая Республика",
        "capital": "Петропавловск-Камчатский",
        "government": "Республика",
        "ideology": "Социал-демократия",
        "leader": "Президент ДВСДР",
    },
    {
        "code": "BY",
        "name": "Беларусь",
        "capital": "Минск",
        "government": "Республика",
        "ideology": "Нейтралитет",
        "leader": "Президент Беларуси",
    },
    {
        "code": "KZ",
        "name": "Казахстан",
        "capital": "Астана",
        "government": "Республика",
        "ideology": "Нейтралитет",
        "leader": "Президент Казахстана",
    },
    {
        "code": "LV",
        "name": "Латвия",
        "capital": "Рига",
        "government": "Республика",
        "ideology": "Нейтралитет",
        "leader": "Премьер Латвии",
    },
    {
        "code": "LT",
        "name": "Литва",
        "capital": "Вильнюс",
        "government": "Республика",
        "ideology": "Нейтралитет",
        "leader": "Президент Литвы",
    },
    {
        "code": "EE",
        "name": "Эстония",
        "capital": "Таллин",
        "government": "Республика",
        "ideology": "Нейтралитет",
        "leader": "Президент Эстонии",
    },
]


class CountryWindow:
    """Меню стран HoH I: список государств и карточка выбранной страны."""

    def __init__(self, screen_width: int, screen_height: int, game_state: Any) -> None:
        self.width = int(screen_width)
        self.height = int(screen_height)
        self.game_state = game_state
        self.visible = False

        # Состояние окна
        self.selected_code: Optional[str] = None
        self.hovered_code: Optional[str] = None
        self._mouse_pos: Tuple[int, int] = (0, 0)

        # Справочник стран
        self.countries = COUNTRIES
        self._by_code: Dict[str, Dict[str, str]] = {
            country["code"]: country for country in self.countries
        }

        # Цветовая палитра в духе TopBar / FocusWindow
        self.bg_color = (30, 30, 45)
        self.panel_color = (24, 24, 36)
        self.panel_alt_color = (38, 38, 56)
        self.border_color = (212, 175, 55)
        self.border_dim_color = (90, 78, 40)
        self.text_color = (240, 240, 240)
        self.label_color = (190, 180, 150)
        self.muted_color = (140, 140, 160)
        self.hover_color = (52, 52, 74)
        self.selected_color = (78, 68, 38)
        self.close_color = (120, 50, 50)
        self.close_hover_color = (180, 70, 70)

        # Шрифты Consolas
        self.font_title = pygame.font.SysFont("Consolas", 24, bold=True)
        self.font_section = pygame.font.SysFont("Consolas", 14, bold=True)
        self.font_country = pygame.font.SysFont("Consolas", 14, bold=True)
        self.font_code = pygame.font.SysFont("Consolas", 13, bold=True)
        self.font_text = pygame.font.SysFont("Consolas", 13)
        self.font_small = pygame.font.SysFont("Consolas", 11)
        self.font_card_title = pygame.font.SysFont("Consolas", 19, bold=True)

        # Геометрия (пересчитывается в _update_layout)
        self._window_rect = pygame.Rect(0, 0, 0, 0)
        self._close_rect = pygame.Rect(0, 0, 0, 0)
        self._list_rect = pygame.Rect(0, 0, 0, 0)
        self._detail_rect = pygame.Rect(0, 0, 0, 0)
        self._country_rects: Dict[str, pygame.Rect] = {}

    # ------------------------------------------------------------------
    # Управление видимостью
    # ------------------------------------------------------------------
    def show(self) -> None:
        """Открыть меню стран."""
        self.visible = True
        self.hovered_code = None

    def hide(self) -> None:
        """Закрыть меню стран."""
        self.visible = False
        self.hovered_code = None

    def toggle(self) -> None:
        """Переключить видимость меню стран."""
        if self.visible:
            self.hide()
        else:
            self.selected_code = None
            self.show()

    @property
    def selected_country(self) -> Optional[Dict[str, str]]:
        """Описание выбранной страны или None."""
        if self.selected_code is None:
            return None
        return self._by_code.get(self.selected_code)

    # ------------------------------------------------------------------
    # Геометрия
    # ------------------------------------------------------------------
    def _update_layout(self) -> None:
        """Пересчитывает расположение окна и элементов под текущий размер."""
        margin = 40
        top_bar_height = 44

        win_w = max(320, min(920, self.width - margin * 2))
        win_h = max(300, min(560, self.height - top_bar_height - 60))
        win_x = (self.width - win_w) // 2
        win_y = top_bar_height + max(10, (self.height - top_bar_height - win_h) // 2)
        self._window_rect = pygame.Rect(win_x, win_y, win_w, win_h)

        self._close_rect = pygame.Rect(win_x + win_w - 38, win_y + 10, 26, 26)

        list_x = win_x + 20
        list_y = win_y + 58
        list_w = max(200, int(win_w * 0.36))
        list_h = win_h - 78
        self._list_rect = pygame.Rect(list_x, list_y, list_w, list_h)

        detail_x = list_x + list_w + 16
        detail_w = win_x + win_w - 20 - detail_x
        self._detail_rect = pygame.Rect(detail_x, list_y, detail_w, list_h)

        self._country_rects = {}
        count = max(1, len(self.countries))
        row_step = min(46, max(28, list_h // count))
        row_h = max(24, row_step - 4)
        for index, country in enumerate(self.countries):
            row_rect = pygame.Rect(
                list_x + 8,
                list_y + 8 + index * row_step,
                list_w - 16,
                row_h,
            )
            self._country_rects[country["code"]] = row_rect

    # ------------------------------------------------------------------
    # Отрисовка
    # ------------------------------------------------------------------
    def draw(self, screen: pygame.Surface) -> None:
        """Отрисовка меню стран поверх карты."""
        if not self.visible:
            return

        self._update_layout()

        # Затемнение фона
        overlay = pygame.Surface((self.width, self.height), pygame.SRCALPHA)
        overlay.fill((0, 0, 0, 130))
        screen.blit(overlay, (0, 0))

        # Основная рамка окна
        pygame.draw.rect(screen, self.bg_color, self._window_rect)
        pygame.draw.rect(
            screen, self.border_color, self._window_rect, 2, border_radius=4
        )

        # Заголовок
        title_surf = self.font_title.render("МЕНЮ СТРАН", True, self.border_color)
        screen.blit(title_surf, (self._window_rect.x + 20, self._window_rect.y + 12))
        subtitle_surf = self.font_small.render(
            "History of Homeland I  ·  C / ESC — закрыть",
            True,
            self.muted_color,
        )
        screen.blit(
            subtitle_surf,
            (self._window_rect.x + 22, self._window_rect.y + 38),
        )

        # Кнопка закрытия
        close_hovered = self._close_rect.collidepoint(self._mouse_pos)
        close_color = self.close_hover_color if close_hovered else self.close_color
        pygame.draw.rect(
            screen, close_color, self._close_rect, border_radius=3
        )
        close_text = self.font_section.render("X", True, (255, 255, 255))
        screen.blit(
            close_text,
            close_text.get_rect(center=self._close_rect.center),
        )

        # Разделительная линия под заголовком
        pygame.draw.line(
            screen,
            self.border_dim_color,
            (self._window_rect.x + 20, self._window_rect.y + 54),
            (self._window_rect.right - 20, self._window_rect.y + 54),
            1,
        )

        self._draw_country_list(screen)
        self._draw_details(screen)

    def _draw_country_list(self, screen: pygame.Surface) -> None:
        """Рисует левую панель со списком стран."""
        pygame.draw.rect(screen, self.panel_color, self._list_rect)
        pygame.draw.rect(screen, self.border_dim_color, self._list_rect, 1)

        header = self.font_small.render("ГОСУДАРСТВА", True, self.label_color)
        screen.blit(header, (self._list_rect.x + 12, self._list_rect.y + 8))

        self.hovered_code = None
        for country in self.countries:
            code = country["code"]
            row_rect = self._country_rects.get(code)
            if row_rect is None:
                continue

            if row_rect.collidepoint(self._mouse_pos):
                self.hovered_code = code

            # Фон строки
            if code == self.selected_code:
                row_bg = self.selected_color
            elif code == self.hovered_code:
                row_bg = self.hover_color
            else:
                row_bg = self.panel_alt_color
            pygame.draw.rect(screen, row_bg, row_rect, border_radius=3)
            if code == self.selected_code:
                pygame.draw.rect(
                    screen, self.border_color, row_rect, 1, border_radius=3
                )

            # Цветной флаг-образец
            color = HOH_COLORS.get(code, HOH_COLORS["NEUTRAL"])
            flag_rect = pygame.Rect(
                row_rect.x + 8, row_rect.centery - 7, 20, 14
            )
            pygame.draw.rect(screen, color, flag_rect)
            pygame.draw.rect(screen, (200, 200, 200), flag_rect, 1)

            # Код страны
            code_surf = self.font_code.render(code, True, self.border_color)
            screen.blit(
                code_surf,
                (row_rect.x + 36, row_rect.centery - code_surf.get_height() // 2),
            )

            # Название (с обрезкой под ширину строки)
            name_x = row_rect.x + 36 + max(52, self.font_code.size("DVSDR")[0] + 10)
            max_name_w = max(20, row_rect.right - name_x - 8)
            name_text = self._fit_text(
                country["name"], self.font_country, max_name_w
            )
            name_surf = self.font_country.render(
                name_text,
                True,
                self.text_color if code != self.selected_code else (255, 235, 170),
            )
            screen.blit(
                name_surf,
                (name_x, row_rect.centery - name_surf.get_height() // 2),
            )

    def _draw_details(self, screen: pygame.Surface) -> None:
        """Рисует правую панель с карточкой выбранной страны."""
        pygame.draw.rect(screen, self.panel_color, self._detail_rect)
        pygame.draw.rect(screen, self.border_dim_color, self._detail_rect, 1)

        country = self.selected_country
        if country is None:
            hint_lines = [
                "Выберите государство",
                "в списке слева,",
                "чтобы открыть карточку",
                "с подробной информацией.",
            ]
            y = self._detail_rect.centery - len(hint_lines) * 10
            for line in hint_lines:
                hint_surf = self.font_text.render(line, True, self.muted_color)
                x = self._detail_rect.centerx - hint_surf.get_width() // 2
                screen.blit(hint_surf, (x, y))
                y += 22
            return

        code = country["code"]
        color = HOH_COLORS.get(code, HOH_COLORS["NEUTRAL"])
        x = self._detail_rect.x + 18
        y = self._detail_rect.y + 16
        max_w = self._detail_rect.width - 36

        # Флаг и название страны
        flag_rect = pygame.Rect(x, y, 76, 50)
        pygame.draw.rect(screen, color, flag_rect)
        pygame.draw.rect(screen, (220, 220, 220), flag_rect, 2)

        title_x = x + 92
        title_w = max(60, self._detail_rect.right - 16 - title_x)
        title_lines = self._wrap_text(country["name"], self.font_card_title, title_w)
        line_y = y
        for line in title_lines[:3]:
            title_surf = self.font_card_title.render(line, True, self.text_color)
            screen.blit(title_surf, (title_x, line_y))
            line_y += 24

        code_surf = self.font_section.render(
            f"КОД: {code}", True, self.border_color
        )
        screen.blit(code_surf, (title_x, y + 54))

        # Разделитель карточки
        sep_y = y + 88
        pygame.draw.line(
            screen,
            self.border_dim_color,
            (x, sep_y),
            (self._detail_rect.right - 18, sep_y),
            1,
        )

        fields: List[Tuple[str, str]] = [
            ("Столица", country["capital"]),
            ("Госстрой", country["government"]),
            ("Идеология", country["ideology"]),
            ("Лидер", country["leader"]),
            ("Отношения с игроком", self._get_relation_text(code)),
        ]

        field_y = sep_y + 14
        label_font = self.font_small
        value_font = self.font_text
        for label, value in fields:
            if field_y + 36 > self._detail_rect.bottom - 12:
                break
            label_surf = label_font.render(label.upper(), True, self.label_color)
            screen.blit(label_surf, (x, field_y))
            field_y += 17
            for line in self._wrap_text(value, value_font, max_w):
                line_surf = value_font.render(line, True, self.text_color)
                screen.blit(line_surf, (x, field_y))
                field_y += 18
            field_y += 7

        # Пометка, если выбрана страна игрока
        player_country = str(
            getattr(self.game_state, "player_country", "") or ""
        ).upper()
        if player_country == code:
            note = self.font_small.render(
                "★ Ваша страна", True, self.border_color
            )
            screen.blit(
                note,
                (
                    self._detail_rect.right - 18 - note.get_width(),
                    self._detail_rect.bottom - 26,
                ),
            )

    # ------------------------------------------------------------------
    # Ввод
    # ------------------------------------------------------------------
    def handle_event(self, event: pygame.event.Event) -> bool:
        """Обрабатывает событие, пока меню стран открыто.

        Возвращает True, если событие поглощено окном стран.
        """
        if not self.visible:
            return False

        if event.type == pygame.MOUSEMOTION:
            self._mouse_pos = event.pos
            self._update_hover(event.pos)
            return True

        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            self._mouse_pos = event.pos
            self.handle_click(event.pos)
            return True

        if event.type == pygame.KEYDOWN and event.key in (pygame.K_ESCAPE, pygame.K_c):
            self.hide()
            return True

        # Окно модальное: не пропускаем ввод к карте, пока оно открыто.
        return True

    def handle_hover(self, pos: Tuple[int, int]) -> bool:
        """Обновляет подсветку строки под курсором."""
        if not self.visible:
            return False
        self._mouse_pos = pos
        self._update_hover(pos)
        return True

    def handle_click(self, pos: Tuple[int, int]) -> bool:
        """Обрабатывает клик: закрытие, выбор страны или клик мимо списка."""
        if not self.visible:
            return False

        self._update_layout()

        if self._close_rect.collidepoint(pos):
            self.hide()
            return True

        for code, row_rect in self._country_rects.items():
            if row_rect.collidepoint(pos):
                self.selected_code = code
                return True

        # Клик внутри окна или мимо него не передаём карте.
        return True

    def _update_hover(self, pos: Tuple[int, int]) -> None:
        """Определяет страну под курсором по актуальной геометрии."""
        if not self.visible:
            self.hovered_code = None
            return
        self._update_layout()
        self.hovered_code = None
        for code, row_rect in self._country_rects.items():
            if row_rect.collidepoint(pos):
                self.hovered_code = code
                break

    # ------------------------------------------------------------------
    # Вспомогательные методы
    # ------------------------------------------------------------------
    def _get_relation_text(self, code: str) -> str:
        """Возвращает отношения с игроком из game_state.relations."""
        relations = getattr(self.game_state, "relations", None)
        if not isinstance(relations, dict):
            return "нет данных"
        value = relations.get(code)
        if value is None:
            value = relations.get(str(code).upper())
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            return "нет данных"
        if float(value).is_integer():
            number = int(value)
            sign = "+" if number > 0 else ""
            return f"{sign}{number}"
        sign = "+" if value > 0 else ""
        return f"{sign}{value:.1f}"

    @staticmethod
    def _fit_text(text: str, font: pygame.font.Font, max_width: int) -> str:
        """Обрезает строку многоточием, чтобы она влезла в max_width."""
        if max_width <= 0:
            return ""
        if font.size(text)[0] <= max_width:
            return text
        trimmed = text
        while len(trimmed) > 1 and font.size(trimmed + "...")[0] > max_width:
            trimmed = trimmed[:-1]
        return trimmed + "..."

    @staticmethod
    def _wrap_text(text: str, font: pygame.font.Font, max_width: int) -> List[str]:
        """Разбивает строку на строки, помещающиеся в max_width."""
        if max_width <= 0:
            return [text]
        lines: List[str] = []
        for paragraph in str(text).splitlines() or [""]:
            words = paragraph.split()
            if not words:
                lines.append("")
                continue
            current = words[0]
            for word in words[1:]:
                candidate = current + " " + word
                if font.size(candidate)[0] <= max_width:
                    current = candidate
                    continue
                lines.append(current)
                current = word
            lines.append(current)

        # Длинные слова без пробелов разбиваем по символам.
        result: List[str] = []
        for line in lines:
            if font.size(line)[0] <= max_width:
                result.append(line)
                continue
            chunk = ""
            for char in line:
                if chunk and font.size(chunk + char)[0] > max_width:
                    result.append(chunk)
                    chunk = char
                else:
                    chunk += char
            if chunk:
                result.append(chunk)
        return result


__all__ = ["CountryWindow", "COUNTRIES"]
