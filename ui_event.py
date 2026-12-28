"""
ui_event.py — Система всплывающих ивентов (стиль HoI4).

Окно показывает активный ивент (game_state.active_event):
- текст берётся из поля 'text' (fallback: 'description'/'desc');
- строки сначала режутся по '\n', затем переносятся по ширине окна;
- высота окна подстраивается под содержимое, длинный текст прокручивается;
- варианты раскладываются в ряд или в столбик (5+ вариантов — всегда в столбик);
- поддерживаются мышь, ↑/↓ + Enter и колесо/PgUp/PgDn.

Выбранный вариант обрабатывается через event_system.handle_option(), а строка
действия (START_GAME, CHOOSE_COUNTRY_NI, TRADE_KHAVASSIA и т.д.) возвращается
в main.py.
"""
import logging
from pathlib import Path
from typing import Any, Dict, List, Optional

import pygame

logger = logging.getLogger(__name__)


# Цвета HoI4
HOI4_BG = (25, 25, 35)
HOI4_BORDER = (120, 120, 140)
HOI4_TITLE = (220, 200, 150)
HOI4_TEXT = (230, 230, 230)
HOI4_BUTTON = (60, 70, 90)
HOI4_BUTTON_HOVER = (90, 110, 140)
HOI4_BUTTON_SELECTED = (150, 130, 80)

# Геометрия окна
DEFAULT_WIN_WIDTH = 650
PADDING = 20
OPTION_GAP = 10
OPTION_HEIGHT = 42
MIN_WIN_HEIGHT = 220
GAP_BEFORE_BUTTONS = 16


class EventWindow:
    def __init__(self, screen_width, screen_height, game_state,
                 event_system: Optional[Any] = None):
        self.game_state = game_state
        self.width = int(screen_width)
        self.height = int(screen_height)
        self.font_title = pygame.font.SysFont('Consolas', 18, bold=True)
        self.font_text = pygame.font.SysFont('Consolas', 13)
        self.font_option = pygame.font.SysFont('Consolas', 13, bold=True)
        self.font_small = pygame.font.SysFont('Consolas', 11)

        # EventSystem нужен для применения effects и получения строки действия.
        # Если main.py не передал его явно (старый вызов с 3 аргументами),
        # создаём сами рядом с проектом.
        self.event_system = event_system
        if self.event_system is None:
            self.event_system = self._create_event_system()

        # Индекс варианта в фокусе (клавиатура) и прокрутка текста
        self.focused_option: int = 0
        self.scroll_offset: int = 0
        self._active_event_id: Optional[int] = None

    @staticmethod
    def _create_event_system() -> Optional[Any]:
        """Создаёт EventSystem по файлам JSON рядом с ui_event.py."""
        try:
            from event_system import EventSystem

            base = Path(__file__).resolve().parent
            candidates = [
                (base / 'story_events.json', base / 'focus_events.json'),
                (base / 'events' / 'story_events.json',
                 base / 'events' / 'focus_events.json'),
            ]
            for story_path, focus_path in candidates:
                if story_path.exists() and focus_path.exists():
                    return EventSystem(str(story_path), str(focus_path))
            logger.warning(
                "EventSystem: story_events.json/focus_events.json не найдены"
            )
        except Exception as exc:
            logger.warning("EventSystem недоступен в ui_event: %s", exc)
        return None

    # ------------------------------------------------------------------
    # Данные ивента
    # ------------------------------------------------------------------
    @staticmethod
    def _get_event_text(event: Dict[str, Any]) -> str:
        """Текст ивента: основное поле 'text', fallback 'description'/'desc'."""
        for key in ('text', 'description', 'desc'):
            value = event.get(key)
            if isinstance(value, str) and value.strip():
                return value
        return ''

    def _get_options(self, event: Dict[str, Any]) -> List[Dict[str, Any]]:
        """Список вариантов ответа; для ивента выбора страны — свои кнопки."""
        raw_options = event.get('options')
        if isinstance(raw_options, list) and raw_options:
            return [
                option if isinstance(option, dict) else {'text': str(option)}
                for option in raw_options
            ]

        if event.get('type') == 'country_selection':
            return [
                {
                    'text': '👑 Новосибирская Империя (НИ)',
                    'action': 'choose_country_ni',
                    'effects': {'country': 'NI'},
                },
                {
                    'text': '🏛️ Российская Народная Республика (РНР)',
                    'action': 'choose_country_rnr',
                    'effects': {'country': 'RNR'},
                },
                {
                    'text': '⚔️ Северно-Сибирская Орда (ССО)',
                    'action': 'choose_country_sso',
                    'effects': {'country': 'SSO'},
                },
                {
                    'text': '🌊 Дальневосточная СДР (ДВСДР)',
                    'action': 'choose_country_dvsdr',
                    'effects': {'country': 'DVSDR'},
                },
                {
                    'text': '📚 Литературная Народная Республика (ЛНР)',
                    'action': 'choose_country_lnr',
                    'effects': {'country': 'LNR'},
                },
            ]

        return [{'text': 'Продолжить', 'action': 'close_event', 'effects': {}}]

    # ------------------------------------------------------------------
    # Текст: перенос и подгонка под кнопку
    # ------------------------------------------------------------------
    @staticmethod
    def _wrap_text(text: str, font, max_width: int) -> List[str]:
        """Переносит текст: сначала по '\\n', затем по словам под ширину."""
        if not text:
            return []
        if max_width <= 0:
            return [text]

        normalized = text.replace('\r\n', '\n').replace('\r', '\n')
        lines: List[str] = []

        for paragraph in normalized.split('\n'):
            if not paragraph.strip():
                # Пустая строка между абзацами сохраняется как отступ
                lines.append('')
                continue

            current = ''
            for word in paragraph.split():
                candidate = word if not current else current + ' ' + word
                if font.size(candidate)[0] <= max_width:
                    current = candidate
                    continue

                if current:
                    lines.append(current)
                    current = ''

                # Слишком длинное слово режем посимвольно
                while word and font.size(word)[0] > max_width:
                    cut = len(word)
                    while cut > 1 and font.size(word[:cut])[0] > max_width:
                        cut -= 1
                    lines.append(word[:cut])
                    word = word[cut:]

                current = word

            if current:
                lines.append(current)

        return lines

    @staticmethod
    def _fit_text(text: str, font, max_width: int) -> str:
        """Обрезает подпись с многоточием, если она шире кнопки."""
        if max_width <= 0:
            return ''
        if font.size(text)[0] <= max_width:
            return text

        ellipsis = '…'
        truncated = text
        while truncated and font.size(truncated + ellipsis)[0] > max_width:
            truncated = truncated[:-1]
        return (truncated + ellipsis) if truncated else ellipsis

    # ------------------------------------------------------------------
    # Раскладка окна
    # ------------------------------------------------------------------
    @staticmethod
    def _choose_columns(count: int, widths: List[int], inner_width: int) -> int:
        """Сколько кнопок в ряду: 5+ вариантов — всегда столбик."""
        if count <= 0:
            return 0
        if count >= 5:
            return 1

        needed = sum(
            max(140, min(inner_width, width + 24)) for width in widths
        ) + OPTION_GAP * (count - 1)

        if needed <= inner_width:
            btn_width = (inner_width - OPTION_GAP * (count - 1)) // count
            if all(width + 24 <= btn_width for width in widths):
                return count

        return 1

    def _build_layout(self, event: Dict[str, Any]) -> Dict[str, Any]:
        """Рассчитывает окно, область текста и кнопки (авто-высота)."""
        win_width = min(DEFAULT_WIN_WIDTH, max(360, self.width - 40))
        padding = PADDING
        inner_width = win_width - padding * 2

        # Текст
        text = self._get_event_text(event)
        lines = self._wrap_text(text, self.font_text, inner_width)
        line_height = self.font_text.get_linesize() + 2
        line_count = max(1, len(lines))

        # Заголовок и разделитель
        title_height = max(28, self.font_title.get_linesize())
        header_height = padding + title_height + 12

        # Кнопки вариантов
        options = self._get_options(event)
        option_widths: List[int] = []
        for i, option in enumerate(options):
            label = str(option.get('text', f'Вариант {i + 1}'))
            option_widths.append(self.font_option.size(label)[0])

        columns = self._choose_columns(len(options), option_widths, inner_width)
        rows = (len(options) + columns - 1) // columns if options else 0
        option_height = max(OPTION_HEIGHT, self.font_option.get_linesize() + 20)
        buttons_height = rows * option_height + max(0, rows - 1) * OPTION_GAP

        # Авто-высота окна: по содержимому, но не выше экрана
        natural_height = (
            header_height + line_count * line_height
            + GAP_BEFORE_BUTTONS + buttons_height + padding
        )
        max_win_height = max(200, self.height - 40)
        min_for_content = (
            header_height + line_height
            + GAP_BEFORE_BUTTONS + buttons_height + padding
        )
        win_height = min(max(natural_height, MIN_WIN_HEIGHT), max_win_height)
        if win_height < min_for_content:
            win_height = min(min_for_content, max_win_height)

        text_area_height = max(
            line_height,
            win_height - header_height - GAP_BEFORE_BUTTONS
            - buttons_height - padding,
        )
        visible_lines = max(1, text_area_height // line_height)
        max_scroll = max(0, len(lines) - visible_lines)

        win_x = (self.width - win_width) // 2
        win_y = (self.height - win_height) // 2

        # Прямоугольники кнопок
        buttons = []
        if options:
            btn_area_y = win_y + win_height - padding - buttons_height
            if columns <= 1:
                for row in range(rows):
                    buttons.append(pygame.Rect(
                        win_x + padding,
                        btn_area_y + row * (option_height + OPTION_GAP),
                        inner_width,
                        option_height,
                    ))
            else:
                btn_width = (
                    inner_width - OPTION_GAP * (columns - 1)
                ) // columns
                for i in range(len(options)):
                    row = i // columns
                    col = i % columns
                    buttons.append(pygame.Rect(
                        win_x + padding + col * (btn_width + OPTION_GAP),
                        btn_area_y + row * (option_height + OPTION_GAP),
                        btn_width,
                        option_height,
                    ))

        return {
            'window': pygame.Rect(win_x, win_y, win_width, win_height),
            'title_pos': (win_x + padding, win_y + padding),
            'separator_y': win_y + padding + title_height + 2,
            'text_rect': pygame.Rect(
                win_x + padding, win_y + header_height,
                inner_width, text_area_height,
            ),
            'buttons': buttons,
            'options': options,
            'lines': lines,
            'line_height': line_height,
            'visible_lines': visible_lines,
            'max_scroll': max_scroll,
            'has_scroll': max_scroll > 0,
        }

    # ------------------------------------------------------------------
    # Состояние окна
    # ------------------------------------------------------------------
    def _sync_state(self, event: Dict[str, Any]) -> None:
        """Сбрасывает фокус и прокрутку при смене активного ивента."""
        event_key = id(event)
        if self._active_event_id != event_key:
            self._active_event_id = event_key
            self.focused_option = 0
            self.scroll_offset = 0

    def update(self, game_state=None) -> None:
        """Вызывается main.py каждый кадр для синхронизации состояния."""
        if game_state is not None:
            self.game_state = game_state

        event = self.game_state.active_event
        if not event:
            self._active_event_id = None
            self.focused_option = 0
            self.scroll_offset = 0
            return

        self._sync_state(event)
        options = self._get_options(event)
        if options:
            self.focused_option = max(
                0, min(self.focused_option, len(options) - 1)
            )
        else:
            self.focused_option = 0

    # ------------------------------------------------------------------
    # Отрисовка
    # ------------------------------------------------------------------
    def draw(self, screen) -> None:
        """Отрисовка активного ивента."""
        event = self.game_state.active_event
        if not event:
            return

        self._sync_state(event)
        layout = self._build_layout(event)
        self.scroll_offset = max(
            0, min(self.scroll_offset, layout['max_scroll'])
        )

        # Затемнение фона
        overlay = pygame.Surface((self.width, self.height))
        overlay.fill((0, 0, 0))
        overlay.set_alpha(180)
        screen.blit(overlay, (0, 0))

        # Окно ивента (стиль HoI4)
        win_rect: pygame.Rect = layout['window']
        pygame.draw.rect(screen, HOI4_BG, win_rect)
        pygame.draw.rect(screen, HOI4_BORDER, win_rect, 2)

        # Заголовок
        title_text = str(event.get('title') or 'Событие')
        title = self.font_title.render(title_text, True, HOI4_TITLE)
        screen.blit(title, layout['title_pos'])

        # Разделитель
        sep_y = layout['separator_y']
        pygame.draw.line(
            screen, HOI4_BORDER,
            (win_rect.x + PADDING, sep_y),
            (win_rect.right - PADDING, sep_y),
            1,
        )

        # Текст с прокруткой (без жёсткого лимита строк)
        text_rect: pygame.Rect = layout['text_rect']
        lines = layout['lines']
        line_height = layout['line_height']
        visible_lines = layout['visible_lines']
        start = self.scroll_offset
        end = min(len(lines), start + visible_lines)

        y_pos = text_rect.y
        for line in lines[start:end]:
            if line:
                surf = self.font_text.render(line, True, HOI4_TEXT)
                screen.blit(surf, (text_rect.x, y_pos))
            y_pos += line_height

        if layout['has_scroll']:
            hint = self.font_small.render(
                f"Прокрутка {start + 1}-{end} из {len(lines)} "
                f"(колесо / PgUp / PgDn)",
                True, (160, 160, 170),
            )
            hint_x = text_rect.right - hint.get_width()
            hint_y = text_rect.bottom + 2
            screen.blit(hint, (hint_x, hint_y))

        # Кнопки вариантов
        options = layout['options']
        buttons = layout['buttons']
        mouse_pos = pygame.mouse.get_pos()

        for i, option in enumerate(options):
            btn_rect = buttons[i]
            is_focused = (i == self.focused_option)
            is_hovered = btn_rect.collidepoint(mouse_pos)

            if is_focused:
                pygame.draw.rect(screen, HOI4_BUTTON_SELECTED, btn_rect)
            elif is_hovered:
                pygame.draw.rect(screen, HOI4_BUTTON_HOVER, btn_rect)
            else:
                pygame.draw.rect(screen, HOI4_BUTTON, btn_rect)
            pygame.draw.rect(screen, HOI4_BORDER, btn_rect, 1)

            label = str(option.get('text', f'Вариант {i + 1}'))
            label = self._fit_text(label, self.font_option, btn_rect.width - 16)
            text_surf = self.font_option.render(label, True, HOI4_TEXT)
            text_rect_btn = text_surf.get_rect(center=btn_rect.center)
            screen.blit(text_surf, text_rect_btn)

    # ------------------------------------------------------------------
    # Обработка ввода
    # ------------------------------------------------------------------
    def _select_option(self, option: Dict[str, Any]) -> str:
        """Применяет вариант через EventSystem и возвращает строку действия."""
        if self.event_system is not None:
            try:
                action = self.event_system.handle_option(
                    option, self.game_state
                )
            except Exception as exc:
                logger.error("Ошибка event_system.handle_option: %s", exc)
                action = 'CLOSE_EVENT'
        else:
            # Аварийный путь без EventSystem: базовые эффекты и action
            self._apply_effects(option.get('effects', {}) or {})
            raw_action = option.get('action')
            if isinstance(raw_action, str) and raw_action.strip():
                action = raw_action.strip().upper()
            else:
                action = 'CLOSE_EVENT'

        if not isinstance(action, str) or not action:
            action = 'CLOSE_EVENT'

        # Страновые варианты (country_selection): CHOOSE_COUNTRY_<TAG>.
        # EventSystem знает не все теги, поэтому подстраховываемся по action.
        effects = option.get('effects')
        if isinstance(effects, dict) and effects.get('country'):
            self._apply_effects({'country': effects['country']})
            raw_action = str(option.get('action', '') or '').strip().lower()
            if action == 'CLOSE_EVENT' and raw_action.startswith('choose_country_'):
                action = 'CHOOSE_COUNTRY_' + raw_action[len('choose_country_'):].upper()

        self.game_state.close_event()
        self._active_event_id = None
        self.focused_option = 0
        self.scroll_offset = 0
        return action

    def handle_click(self, pos) -> Optional[str]:
        """Обработка клика по кнопкам ивента; возвращает строку действия."""
        event = self.game_state.active_event
        if not event:
            return None

        layout = self._build_layout(event)
        buttons = layout['buttons']
        options = layout['options']
        for i, btn_rect in enumerate(buttons):
            if btn_rect.collidepoint(pos):
                self.focused_option = i
                return self._select_option(options[i])

        return None

    def handle_scroll(self, direction, step: int = 3) -> bool:
        """Прокрутка текста: direction < 0 — вверх, > 0 — вниз."""
        event = self.game_state.active_event
        if not event:
            return False

        if isinstance(direction, str):
            direction = -1 if direction == 'up' else 1
        direction = int(direction)
        if direction == 0:
            return False

        layout = self._build_layout(event)
        max_scroll = layout['max_scroll']
        if max_scroll <= 0:
            return False

        old_offset = self.scroll_offset
        new_offset = old_offset + (step if direction > 0 else -step)
        self.scroll_offset = max(0, min(max_scroll, new_offset))
        return self.scroll_offset != old_offset

    def handle_key(self, key) -> Optional[str]:
        """Клавиатура: ↑/↓ — фокус варианта, Enter — выбор, PgUp/PgDn — текст."""
        event = self.game_state.active_event
        if not event:
            return None

        options = self._get_options(event)
        count = len(options)

        if key == pygame.K_UP:
            if count:
                self.focused_option = (self.focused_option - 1) % count
            return None

        if key == pygame.K_DOWN:
            if count:
                self.focused_option = (self.focused_option + 1) % count
            return None

        if key in (pygame.K_RETURN, pygame.K_KP_ENTER):
            if not count:
                return None
            index = max(0, min(self.focused_option, count - 1))
            return self._select_option(options[index])

        if key in (pygame.K_PAGEUP, pygame.K_PAGEDOWN):
            layout = self._build_layout(event)
            step = max(1, layout['visible_lines'] - 1)
            direction = -1 if key == pygame.K_PAGEUP else 1
            self.handle_scroll(direction, step)
            return None

        return None

    def handle_event(self, event) -> Optional[str]:
        """Универсальный обработчик pygame-события (удобно для main.py)."""
        if not self.game_state.active_event:
            return None

        if event.type == pygame.KEYDOWN:
            return self.handle_key(event.key)

        if event.type == pygame.MOUSEBUTTONDOWN:
            if event.button == 1:
                return self.handle_click(event.pos)
            if event.button == 4:
                self.handle_scroll(-1)
            elif event.button == 5:
                self.handle_scroll(1)
            return None

        if event.type == pygame.MOUSEWHEEL:
            delta = getattr(event, 'y', 0)
            if delta:
                self.handle_scroll(-1 if delta > 0 else 1)
            return None

        return None

    def _apply_effects(self, effects):
        """Аварийное применение базовых эффектов, если EventSystem недоступен."""
        if not isinstance(effects, dict):
            return
        if 'country' in effects:
            self.game_state.select_country(effects['country'])
        if 'stability' in effects:
            self.game_state.stability = max(
                0, min(100, self.game_state.stability + effects['stability'])
            )
        if 'political_power' in effects:
            self.game_state.political_power += effects['political_power']
        if 'war_support' in effects:
            self.game_state.war_support = max(
                0, min(100, self.game_state.war_support + effects['war_support'])
            )
