"""
main.py — Точка входа HoH I (пре-бета v0.2).

Сборка всей цепочки:
GameState -> EventSystem -> MapEngine -> EventWindow + TopBar + FocusWindow
+ CountryWindow.
Очередь ивентов (pending_events -> active_event) и проверка дат (check_daily)
полностью находятся в main.py; map_engine отвечает только за карту и ввод.
"""
import os
import sys
import traceback
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, Optional

import pygame


WINDOW_TITLE = "History of Homeland I"
MUSIC_FOLDER = "assets/music"
MUSIC_VOLUME = 0.4
MUSIC_TRACKS = [
    "smeshariki_theme.mp3",
    "balamut_i_obormot.mp3",
    "marafonets.mp3",
    "zhizn_prohodit.mp3",
]

SCREEN_WIDTH = 1280
SCREEN_HEIGHT = 720
FPS = 60
TOP_BAR_HEIGHT = 44

# Принудительный ивент выбора страны для наблюдателя
COUNTRY_CHOICE_EVENT_ID = "event_country_choice"
COUNTRY_CHOICE_FORCE_DATE = datetime(2030, 5, 1)

FOCUS_TREE_DIR = Path(__file__).resolve().parent / "focus_trees"


class TopBar:
    """Верхняя панель: дата, ресурсы и режим игры.

    Рисуется примитивами pygame (rect + шрифты), без спрайтов.
    """

    def __init__(self, screen_width: int, game_state) -> None:
        self.screen_width = int(screen_width)
        self.game_state = game_state
        self.height = TOP_BAR_HEIGHT
        self.rect = pygame.Rect(0, 0, self.screen_width, self.height)

        self.bg_color = (18, 18, 28)
        self.border_color = (212, 175, 55)
        self.accent_color = (255, 215, 0)
        self.label_color = (190, 180, 150)
        self.value_color = (235, 235, 240)
        self.separator_color = (90, 78, 40)

        self.font_date = pygame.font.SysFont('Consolas', 19, bold=True)
        self.font_label = pygame.font.SysFont('Consolas', 11, bold=True)
        self.font_value = pygame.font.SysFont('Consolas', 13, bold=True)
        self.font_mode = pygame.font.SysFont('Consolas', 13, bold=True)

    @staticmethod
    def _format_value(value: Any) -> str:
        """Форматирует числовой показатель для панели."""
        try:
            number = float(value)
            if abs(number - round(number)) < 0.05:
                return str(int(round(number)))
            return f"{number:.1f}"
        except (TypeError, ValueError):
            return str(value)

    def draw(self, screen) -> None:
        """Отрисовка верхней полосы поверх карты."""
        pygame.draw.rect(screen, self.bg_color, self.rect)
        pygame.draw.line(
            screen,
            self.border_color,
            (self.rect.left, self.rect.bottom - 1),
            (self.rect.right, self.rect.bottom - 1),
            2,
        )

        gs = self.game_state

        # === ДАТА (слева, крупно) ===
        date_text = gs.get_date_string()
        date_surf = self.font_date.render(date_text, True, self.accent_color)
        date_y = (self.height - date_surf.get_height()) // 2
        screen.blit(date_surf, (14, date_y))

        x = 14 + date_surf.get_width() + 22
        pygame.draw.line(
            screen,
            self.separator_color,
            (x, 8),
            (x, self.height - 9),
            1,
        )
        x += 14

        # === ПОКАЗАТЕЛИ ===
        stats = [
            ("ПП", getattr(gs, "political_power", 0)),
            ("Стаб", getattr(gs, "stability", 0)),
            ("Воя", getattr(gs, "war_support", 0)),
            ("Престиж", getattr(gs, "prestige", 0)),
            ("Напряж", getattr(gs, "tension", 0)),
        ]
        for label, value in stats:
            label_surf = self.font_label.render(label, True, self.label_color)
            value_surf = self.font_value.render(
                self._format_value(value), True, self.value_color
            )
            label_y = (self.height - label_surf.get_height()) // 2
            value_y = (self.height - value_surf.get_height()) // 2
            screen.blit(label_surf, (x, label_y))
            screen.blit(
                value_surf,
                (x + label_surf.get_width() + 5, value_y),
            )
            x += (
                label_surf.get_width() + 5 + value_surf.get_width() + 16
            )

        # === РЕЖИМ (справа) ===
        if getattr(gs, "observer_mode", False):
            mode_text = "Наблюдатель"
        else:
            mode_text = f"Игра за {getattr(gs, 'player_country', '?')}"
        mode_surf = self.font_mode.render(mode_text, True, self.accent_color)
        mode_x = self.screen_width - mode_surf.get_width() - 14
        mode_y = (self.height - mode_surf.get_height()) // 2
        screen.blit(mode_surf, (mode_x, mode_y))


def print_banner() -> None:
    """Печатает заголовок запуска в консоль."""
    print("=" * 60)
    print("  History of Homeland I")
    print("  Пре-бета v0.2")
    print(f"  Запуск: {datetime.now().strftime('%d.%m.%Y %H:%M')}")
    print("  C — меню стран")
    print("  F11 — полноэкранный режим")
    print("=" * 60)


def init_pygame():
    """Инициализирует Pygame и создаёт окно 1280x720."""
    print("⚙️ Инициализация Pygame...")
    pygame.init()
    pygame.font.init()
    try:
        pygame.mixer.init()
    except Exception as exc:
        print(f"⚠️ Аудиоустройство недоступно: {exc}")

    screen = pygame.display.set_mode(
        (SCREEN_WIDTH, SCREEN_HEIGHT), pygame.RESIZABLE
    )
    pygame.display.set_caption(WINDOW_TITLE)
    print("✅ Pygame инициализирован")
    return screen


def create_music():
    """Загружает музыку, если существует папка с треками."""
    print("🎵 Загрузка саундтрека...")
    try:
        folder: Optional[str] = None
        for candidate in (MUSIC_FOLDER, "music", "assets/music"):
            if os.path.isdir(candidate) and os.listdir(candidate):
                folder = candidate
                break
        if folder is None:
            print("⚠️ Папка музыки не найдена — игра без музыки")
            return None

        from music import MusicManager

        music = MusicManager(music_folder=folder, volume=MUSIC_VOLUME)

        tracks = [
            track for track in MUSIC_TRACKS
            if os.path.exists(os.path.join(folder, track))
        ]
        if not tracks:
            tracks = sorted(
                name for name in os.listdir(folder)
                if name.lower().endswith((".mp3", ".ogg", ".wav"))
            )
        if not tracks:
            print("⚠️ В папке музыки нет треков — игра без музыки")
            return None

        music.load_playlist(tracks)
        music.play(shuffle=True)
        print("✅ Музыка запущена")
        return music
    except Exception as exc:
        print(f"⚠️ Музыка не загружена: {exc}")
        return None


def create_game_state():
    """Создаёт GameState и гарантирует, что current_date — datetime."""
    print("🎮 Инициализация GameState...")
    from game_state import GameState

    gs = GameState()

    # map_engine сравнивает current_date с datetime-константами, поэтому
    # строка здесь привела бы к TypeError в _get_province_color().
    if not isinstance(gs.current_date, datetime):
        raw_date = str(gs.current_date).strip()
        parsed: Optional[datetime] = None
        for fmt in ("%Y-%m-%d", "%d.%m.%Y", "%Y-%m-%d %H:%M:%S"):
            try:
                parsed = datetime.strptime(raw_date, fmt)
                break
            except ValueError:
                continue
        if parsed is None:
            parsed = datetime(2026, 11, 1)
        gs.current_date = parsed
        print(f"⚠️ current_date приведён к datetime: {parsed:%Y-%m-%d}")

    print(f"✅ GameState создан (дата: {gs.get_date_string()})")
    print(f"   Режим наблюдателя: {gs.observer_mode}")
    return gs


def create_event_system():
    """Создаёт EventSystem с корневыми путями к JSON ивентов."""
    print("📜 Загрузка EventSystem...")
    from event_system import EventSystem

    base_dir = Path(__file__).resolve().parent
    story_path = base_dir / "story_events.json"
    focus_path = base_dir / "focus_events.json"

    event_system = EventSystem(str(story_path), str(focus_path))
    print(
        "✅ EventSystem создан "
        f"(сюжетных ивентов: {len(event_system.story_events)}, "
        f"фокусных: {len(event_system.focus_events)})"
    )
    return event_system


def create_map_engine(music, game_state):
    """Создаёт MapEngine для указанного game_state."""
    print("🗺️ Инициализация MapEngine...")
    from map_engine import MapEngine

    engine = MapEngine(game_state=game_state)
    # MusicManager подключаем для клавиш M/N в _handle_single_event
    engine.music = music
    # MapEngine в __init__ ставит свой заголовок — возвращаем нужный
    pygame.display.set_caption(WINDOW_TITLE)
    print("✅ MapEngine создан")
    return engine


def _sync_map_engine_size(engine, width: int, height: int) -> None:
    """Обновляет размеры карты в модуле map_engine после resize/F11.

    MapEngine хранит размеры карты в модульных константах, поэтому при
    изменении размера окна их нужно синхронизировать до пересчёта проекции.
    """
    module = sys.modules.get("map_engine")
    if module is None:
        return
    module.SCREEN_WIDTH = width
    module.SCREEN_HEIGHT = height
    module.MAP_WIDTH = width - module.INFO_PANEL_WIDTH
    module.MAP_HEIGHT = height
    camera = getattr(engine, "camera", None)
    if camera is not None:
        camera.map_width = module.MAP_WIDTH
        camera.map_height = module.MAP_HEIGHT


def create_event_window(game_state, event_system):
    """Создаёт EventWindow с явной передачей EventSystem."""
    print("🎭 Инициализация EventWindow...")
    from ui_event import EventWindow

    window = EventWindow(
        SCREEN_WIDTH, SCREEN_HEIGHT, game_state, event_system=event_system
    )
    print("✅ EventWindow создан")
    return window


def get_focus_tree_path(player_country: Any) -> str:
    """Путь к JSON дерева фокусов для страны игрока (fallback — NI)."""
    tag = str(player_country or "NI").strip().upper()
    candidate = FOCUS_TREE_DIR / f"{tag.lower()}_focus_tree.json"
    if candidate.exists():
        return str(candidate)
    return str(FOCUS_TREE_DIR / "ni_focus_tree.json")


def create_focus_window(game_state, event_system=None):
    """Создаёт FocusWindow для дерева текущей страны игрока."""
    print("🌳 Инициализация FocusWindow...")
    from ui_focus_window import FocusWindow

    tag = str(getattr(game_state, "player_country", "NI") or "NI").strip().upper()
    window = FocusWindow(
        SCREEN_WIDTH,
        SCREEN_HEIGHT,
        game_state,
        focus_tree_path=get_focus_tree_path(tag),
    )
    # FocusWindow API не принимает EventSystem: main сам вызывает
    # check_focus_events() при завершении фокуса.
    window.event_system = event_system
    window._focus_tree_tag = tag
    print(
        "✅ FocusWindow создан "
        f"(дерево: {window.focus_tree.get('tag', '?')})"
    )
    return window


def create_country_window(game_state):
    """Создаёт CountryWindow — меню стран HoH I."""
    print("🌍 Инициализация CountryWindow...")
    from ui_country_window import CountryWindow

    window = CountryWindow(SCREEN_WIDTH, SCREEN_HEIGHT, game_state)
    print("✅ CountryWindow создан")
    return window


def sync_focus_tree(focus_window, game_state) -> None:
    """Переключает дерево фокусов при смене страны игрока."""
    tag = str(getattr(game_state, "player_country", "NI") or "NI").strip().upper()
    if getattr(focus_window, "_focus_tree_tag", None) == tag:
        return

    focus_window.focus_tree = focus_window._load_focus_tree(
        get_focus_tree_path(tag)
    )
    focus_window._focus_tree_tag = tag
    focus_window.scroll_x = 0
    focus_window.scroll_y = 0
    focus_window.hovered_node = None
    focus_window.selected_node = None
    focus_window.tooltip_text = ""


def advance_focus(focus_window, event_system, game_state, elapsed_days: int) -> None:
    """Двигает текущий фокус на elapsed_days и завершает его при готовности.

    Реальный API game_state: current_focus, focus_progress (в днях),
    completed_focuses. Эффекты узла применяются через EventSystem, затем
    вызывается check_focus_events() для запуска фокусных ивентов.
    """
    focus_id = getattr(game_state, "current_focus", None)
    if not focus_id:
        return

    completed = getattr(game_state, "completed_focuses", None)
    if not isinstance(completed, set):
        completed = set(completed) if completed else set()
        game_state.completed_focuses = completed

    if focus_id in completed:
        game_state.current_focus = None
        game_state.focus_progress = 0.0
        return

    if elapsed_days <= 0:
        return

    progress = float(getattr(game_state, "focus_progress", 0.0) or 0.0)
    progress += elapsed_days
    game_state.focus_progress = progress

    node: Optional[Dict[str, Any]] = None
    for candidate in getattr(focus_window, "focus_tree", {}).get("nodes", []):
        if isinstance(candidate, dict) and candidate.get("id") == focus_id:
            node = candidate
            break
    if node is None:
        return

    cost_days = int(node.get("cost_days", 0) or 0)
    if cost_days > 0 and progress < cost_days:
        return

    completed.add(focus_id)
    if event_system is not None:
        event_system.apply_effects(node, game_state)
        event_system.check_focus_events(focus_id, game_state)
    game_state.current_focus = None
    game_state.focus_progress = 0.0
    print(f"✅ Фокус завершён: {node.get('name', focus_id)}")


def _date_string(value: Any) -> str:
    """Приводит дату game_state к строке YYYY-MM-DD для check_daily()."""
    if isinstance(value, datetime):
        return value.strftime("%Y-%m-%d")
    return str(value)


def _add_flags(game_state, *flags: str) -> None:
    """Добавляет флаги в game_state.flags (создавая set при отсутствии)."""
    current = getattr(game_state, "flags", None)
    if not isinstance(current, set):
        current = set(current) if current else set()
        game_state.flags = current
    for flag in flags:
        current.add(flag)


def process_action(action: Optional[str], game_state) -> None:
    """Обрабатывает строку действия, возвращённую EventWindow/EventSystem."""
    if not action:
        return

    if action == "START_GAME":
        # Ивент-уровневые effects уже применены при показе ивента
        _add_flags(game_state, "game_started")

    elif action.startswith("CHOOSE_COUNTRY_"):
        tag = action[len("CHOOSE_COUNTRY_"):].strip().upper()
        if tag in ("NI", "LNR", "SSO", "DVSDR", "RNR"):
            game_state.select_country(tag)
        else:
            print(f"⚠️ Неизвестный тег страны в действии: {action}")

    elif action == "TRADE_KHAVASSIA":
        # Основная часть уже применена в handle_option
        # (khakassia_owner='NI', флаг khakassia_peacefully_acquired)
        game_state.khakassia_owner = "NI"
        _add_flags(game_state, "khakassia_peacefully_acquired")

    elif action == "DELAY_EXTRADITION":
        # ultimatum_date уже установлен в handle_option (+14 дней)
        _add_flags(game_state, "kravtsov_extradition_delayed")

    elif action == "EXTRADITE_WITH_CONDITIONS":
        _add_flags(
            game_state,
            "kravtsov_extradited_with_conditions",
            "extradited_with_conditions",
        )

    elif action == "REFUSE_EXTRADITION":
        _add_flags(
            game_state,
            "kravtsov_asylum_granted",
            "refused_extradition",
        )

    elif action == "IMPRISON_KRAVTSOV":
        _add_flags(
            game_state,
            "kravtsov_imprisoned_in_ni",
            "imprisoned_kravtsov",
        )

    elif action == "VASSALIZE_LNR":
        _add_flags(game_state, "lnr_vassalized")
        game_state.lnr_status = "vassal"

    elif action == "ANNEX_LNR":
        _add_flags(game_state, "lnr_annexed")
        game_state.lnr_status = "annexed"
        game_state.country_tag = "NI"

    elif action == "PARTITION_LNR":
        _add_flags(game_state, "lnr_partitioned")
        game_state.lnr_status = "partitioned"

    elif action == "CLOSE_EVENT":
        game_state.close_event()

    else:
        print(f"⚠️ Необработанное действие ивента: {action}")


def force_country_choice(event_system, game_state) -> None:
    """Принудительно ставит event_country_choice в очередь наблюдателю.

    Срабатывает с 01.05.2030, если игрок всё ещё в режиме наблюдателя,
    а ивент ещё не показывался и не находится в очереди.
    """
    if not getattr(game_state, "observer_mode", False):
        return
    if game_state.current_date < COUNTRY_CHOICE_FORCE_DATE:
        return

    shown = getattr(game_state, "shown_events", None)
    if isinstance(shown, set) and COUNTRY_CHOICE_EVENT_ID in shown:
        return

    active = getattr(game_state, "active_event", None)
    if isinstance(active, dict) and active.get("id") == COUNTRY_CHOICE_EVENT_ID:
        return

    pending = getattr(game_state, "pending_events", None)
    if isinstance(pending, list) and any(
        isinstance(ev, dict) and ev.get("id") == COUNTRY_CHOICE_EVENT_ID
        for ev in pending
    ):
        return

    target: Optional[Dict[str, Any]] = None
    for event in getattr(event_system, "story_events", []):
        if isinstance(event, dict) and event.get("id") == COUNTRY_CHOICE_EVENT_ID:
            target = event
            break
    if target is None:
        print(f"⚠️ Ивент {COUNTRY_CHOICE_EVENT_ID} не найден в story_events")
        return

    # _dispatch_event кладёт ивент в pending_events через game_state
    event_system._dispatch_event(target, game_state)

    if isinstance(getattr(game_state, "shown_events", None), set):
        game_state.shown_events.add(COUNTRY_CHOICE_EVENT_ID)
    else:
        game_state.shown_events = {COUNTRY_CHOICE_EVENT_ID}
    if hasattr(event_system, "shown_events"):
        event_system.shown_events.add(COUNTRY_CHOICE_EVENT_ID)

    print(f"📜 Принудительный ивент выбора страны: {COUNTRY_CHOICE_EVENT_ID}")


def _check_date_events(event_system, game_state) -> None:
    """Проверяет сюжетные ивенты по дате и принудительный выбор страны."""
    event_system.check_daily(_date_string(game_state.current_date), game_state)
    force_country_choice(event_system, game_state)


def _on_new_active_event(
    event: Dict[str, Any],
    event_system,
    event_window,
    game_state,
) -> None:
    """Применяет event-level effects нового ивента и сбрасывает фокус."""
    print(f"🎭 ИВЕНТ: {event.get('title', event.get('id', 'Без названия'))}")
    # handle_option() применяет только effects самой опции; effects ивента
    # (например, stability: -10 у event_rnr_crisis_begin) — здесь, один раз.
    event_system.apply_effects(event, game_state)
    event_window.focused_option = 0
    event_window.scroll_offset = 0


def main() -> None:
    """Главный цикл игры."""
    global SCREEN_WIDTH, SCREEN_HEIGHT
    print_banner()
    screen = None
    music = None

    try:
        screen = init_pygame()
        music = create_music()
        game_state = create_game_state()
        event_system = create_event_system()
        map_engine = create_map_engine(music, game_state)
        event_window = create_event_window(game_state, event_system)
        focus_window = create_focus_window(game_state, event_system)
        country_window = create_country_window(game_state)
        top_bar = TopBar(SCREEN_WIDTH, game_state)

        print("🚀 Запуск игрового цикла...")
        print("=" * 60)
        print("🎮 Управление:")
        print("   ПРОБЕЛ — следующий ход (+30 дней)")
        print("   F — окно фокусов")
        print("   C — меню стран")
        print("   ЛКМ — выбрать провинцию")
        print("   ПКМ + тянуть — двигать карту")
        print("   Колёсико — зум")
        print("   M — пауза музыки, N — трек")
        print("   F11 — полноэкранный режим")
        print("   В ивенте: ↑/↓ — выбор варианта, Enter — подтвердить")
        print("   ESC — закрыть окна (фокусы / страны) / выход")
        print("=" * 60)

        # Начальная проверка: ивент стартовой даты (01.11.2026)
        _check_date_events(event_system, game_state)

        running = True
        last_turn = game_state.turn
        last_date = game_state.current_date
        last_active_event: Optional[Dict[str, Any]] = None

        while running:
            # 1. Обработка ввода:
            # active_event > focus_window > country_window > карта
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    running = False
                    break

                # ESC: активный ивент не выходит; окна закрываются без выхода;
                # иначе — выход из игры.
                if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
                    if game_state.active_event is not None:
                        continue
                    if focus_window.visible:
                        focus_window.visible = False
                        focus_window.tooltip_text = ""
                        continue
                    if country_window.visible:
                        country_window.hide()
                        continue
                    running = False
                    break

                # C переключает меню стран, только если ивент не активен
                if (event.type == pygame.KEYDOWN
                        and event.key == pygame.K_c
                        and game_state.active_event is None):
                    country_window.toggle()
                    if country_window.visible:
                        map_engine.camera.end_drag()
                    continue

                # F переключает окно фокусов, только если ивент не активен
                if (event.type == pygame.KEYDOWN
                        and event.key == pygame.K_f
                        and game_state.active_event is None):
                    focus_window.toggle()
                    if focus_window.visible:
                        map_engine.camera.end_drag()
                    else:
                        focus_window.tooltip_text = ""
                    continue

                # F11: переключение полноэкранного режима
                if event.type == pygame.KEYDOWN and event.key == pygame.K_F11:
                    pygame.display.toggle_fullscreen()
                    screen = pygame.display.get_surface() or screen
                    actual_w, actual_h = screen.get_size()
                    # Пересоздать TopBar с новым размером
                    top_bar = TopBar(actual_w, game_state)
                    # Обновить размеры UI-окон
                    event_window.width = actual_w
                    event_window.height = actual_h
                    focus_window.width = actual_w
                    focus_window.height = actual_h
                    country_window.width = actual_w
                    country_window.height = actual_h
                    # Пересчитать проекцию карты
                    map_engine.screen = screen
                    _sync_map_engine_size(map_engine, actual_w, actual_h)
                    map_engine._init_projection()
                    map_engine._center_camera()
                    # Обновить глобальные константы
                    SCREEN_WIDTH, SCREEN_HEIGHT = actual_w, actual_h
                    continue

                # Изменение размера окна перетаскиванием края
                elif event.type == pygame.WINDOWRESIZED:
                    SCREEN_WIDTH, SCREEN_HEIGHT = event.x, event.y
                    screen = pygame.display.set_mode(
                        (SCREEN_WIDTH, SCREEN_HEIGHT), pygame.RESIZABLE
                    )
                    top_bar = TopBar(SCREEN_WIDTH, game_state)
                    event_window.width = SCREEN_WIDTH
                    event_window.height = SCREEN_HEIGHT
                    focus_window.width = SCREEN_WIDTH
                    focus_window.height = SCREEN_HEIGHT
                    country_window.width = SCREEN_WIDTH
                    country_window.height = SCREEN_HEIGHT
                    map_engine.screen = screen
                    _sync_map_engine_size(map_engine, SCREEN_WIDTH, SCREEN_HEIGHT)
                    map_engine._init_projection()
                    map_engine._center_camera()
                    continue

                if game_state.active_event is not None:
                    # Окно ивента блокирует карту и возвращает строку действия
                    action = event_window.handle_event(event)
                    process_action(action, game_state)
                    continue

                if focus_window.visible:
                    # Пока окно фокусов открыто, карта не двигается
                    if event.type == pygame.MOUSEMOTION:
                        focus_window.handle_hover(event.pos)
                    elif event.type == pygame.KEYDOWN:
                        # Клавиатурный зум (задел под геймпад Xbox): +/- из центра
                        if event.key in (pygame.K_PLUS, pygame.K_KP_PLUS):
                            focus_window.handle_zoom(1)
                        elif event.key in (pygame.K_MINUS, pygame.K_KP_MINUS):
                            focus_window.handle_zoom(-1)
                    elif event.type == pygame.MOUSEBUTTONDOWN:
                        if event.button == 1:
                            focus_window.handle_click(event.pos)
                        elif event.button in (4, 5):
                            direction = 1 if event.button == 4 else -1
                            if pygame.key.get_mods() & pygame.KMOD_CTRL:
                                # Ctrl + колесо — зум вокруг курсора
                                focus_window.handle_zoom(direction, event.pos)
                            else:
                                # Обычное колесо — прокрутка
                                focus_window.handle_scroll(
                                    'up' if direction > 0 else 'down'
                                )
                    elif event.type == pygame.MOUSEWHEEL:
                        delta = getattr(event, 'y', 0)
                        if delta != 0:
                            direction = 1 if delta > 0 else -1
                            if pygame.key.get_mods() & pygame.KMOD_CTRL:
                                # Ctrl + колесо — зум вокруг курсора
                                mouse_pos = getattr(
                                    event, 'pos', pygame.mouse.get_pos()
                                )
                                focus_window.handle_zoom(direction, mouse_pos)
                            else:
                                focus_window.handle_scroll(
                                    'up' if delta > 0 else 'down'
                                )
                    continue

                if country_window.visible:
                    # Пока меню стран открыто, карта не получает ввод
                    country_window.handle_event(event)
                    continue

                if not map_engine._handle_single_event(event):
                    running = False
                    break

            if not running:
                break

            # Дерево фокусов соответствует выбранной стране игрока
            sync_focus_tree(focus_window, game_state)

            # 2. Ход продвинут (ПРОБЕЛ -> advance_turn в map_engine):
            # двигаем фокус и проверяем сюжетные ивенты по новой дате
            if (game_state.turn != last_turn
                    or game_state.current_date != last_date):
                elapsed_days = 0
                if (isinstance(game_state.current_date, datetime)
                        and isinstance(last_date, datetime)):
                    elapsed_days = (game_state.current_date - last_date).days
                if elapsed_days <= 0:
                    delta_turns = max(1, game_state.turn - last_turn)
                    elapsed_days = delta_turns * int(
                        getattr(game_state, "days_per_turn", 30)
                    )

                last_turn = game_state.turn
                last_date = game_state.current_date
                advance_focus(
                    focus_window, event_system, game_state, elapsed_days
                )
                _check_date_events(event_system, game_state)

            # 3. Берём следующий ивент из очереди (вся очередь в main.py)
            if game_state.active_event is None:
                game_state.get_next_event()

            # 4. Новый активный ивент: применить его effects и сбросить фокус
            current_event = game_state.active_event
            if current_event is not None and current_event is not last_active_event:
                _on_new_active_event(
                    current_event, event_system, event_window, game_state
                )
                last_active_event = current_event
            elif current_event is None:
                last_active_event = None

            # 5. Обновление музыки и состояния окна ивента
            if music:
                music.update()
            event_window.update(game_state)

            # 6. Отрисовка карты (без _draw_date — дату рисует TopBar)
            map_engine._draw_ocean()
            map_engine._draw_provinces()
            map_engine._draw_info_panel()
            map_engine._draw_tooltip()

            # 7. Окна поверх карты: страны, затем фокусы, затем верхняя панель
            if country_window.visible:
                country_window.draw(map_engine.screen)
            if focus_window.visible:
                focus_window.draw(map_engine.screen)
            top_bar.draw(map_engine.screen)

            # 8. Поверх всего — окно активного ивента
            if game_state.active_event is not None:
                event_window.draw(map_engine.screen)

            pygame.display.flip()
            map_engine.clock.tick(FPS)

        print("\n👋 Завершение работы History of Homeland...")

    except Exception as exc:
        print(f"\n❌ Критическая ошибка: {exc}")
        traceback.print_exc()
        sys.exit(1)
    finally:
        try:
            pygame.quit()
        except Exception:
            pass

    sys.exit(0)


if __name__ == "__main__":
    main()
