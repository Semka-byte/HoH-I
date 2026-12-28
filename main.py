"""
main.py — Точка входа HoH I (пре-бета v0.2).

Сборка всей цепочки:
GameState -> EventSystem -> MapEngine -> EventWindow.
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


WINDOW_TITLE = "HoH I — Новосибирская Империя"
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

# Принудительный ивент выбора страны для наблюдателя
COUNTRY_CHOICE_EVENT_ID = "event_country_choice"
COUNTRY_CHOICE_FORCE_DATE = datetime(2030, 5, 1)


def print_banner() -> None:
    """Печатает заголовок запуска в консоль."""
    print("=" * 60)
    print("  HISTORY OF HOMELAND (HoH I)")
    print("  Пре-бета v0.2")
    print(f"  Запуск: {datetime.now().strftime('%d.%m.%Y %H:%M')}")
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

    screen = pygame.display.set_mode((SCREEN_WIDTH, SCREEN_HEIGHT))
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


def create_event_window(game_state, event_system):
    """Создаёт EventWindow с явной передачей EventSystem."""
    print("🎭 Инициализация EventWindow...")
    from ui_event import EventWindow

    window = EventWindow(
        SCREEN_WIDTH, SCREEN_HEIGHT, game_state, event_system=event_system
    )
    print("✅ EventWindow создан")
    return window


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

        print("🚀 Запуск игрового цикла...")
        print("=" * 60)
        print("🎮 Управление:")
        print("   ПРОБЕЛ — следующий ход (+30 дней)")
        print("   ЛКМ — выбрать провинцию")
        print("   ПКМ + тянуть — двигать карту")
        print("   Колёсико — зум")
        print("   M — пауза музыки, N — трек")
        print("   В ивенте: ↑/↓ — выбор варианта, Enter — подтвердить")
        print("   ESC — выход")
        print("=" * 60)

        # Начальная проверка: ивент стартовой даты (01.11.2026)
        _check_date_events(event_system, game_state)

        running = True
        last_turn = game_state.turn
        last_date = game_state.current_date
        last_active_event: Optional[Dict[str, Any]] = None

        while running:
            # 1. Обработка ввода
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    running = False
                    break
                if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
                    running = False
                    break

                if game_state.active_event is not None:
                    # Окно ивента блокирует карту и возвращает строку действия
                    action = event_window.handle_event(event)
                    process_action(action, game_state)
                else:
                    if not map_engine._handle_single_event(event):
                        running = False
                        break

            if not running:
                break

            # 2. Ход продвинут (ПРОБЕЛ -> advance_turn в map_engine):
            # проверяем сюжетные ивенты по новой дате
            if (game_state.turn != last_turn
                    or game_state.current_date != last_date):
                last_turn = game_state.turn
                last_date = game_state.current_date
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

            # 6. Отрисовка карты
            map_engine._draw_ocean()
            map_engine._draw_provinces()
            map_engine._draw_info_panel()
            map_engine._draw_tooltip()
            map_engine._draw_date()

            # 7. Поверх карты — окно активного ивента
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
