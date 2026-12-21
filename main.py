"""
main.py — Точка входа HoH I (пре-бета v0.2)
Интеграция: карта + UI + ивенты + выбор страны
"""
import pygame
import sys
from datetime import datetime


WINDOW_TITLE = "History of Homeland (HoH I) — Пре-бета v0.2"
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


def print_banner():
    print("=" * 60)
    print("  HISTORY OF HOMELAND (HoH I)")
    print("  Пре-бета v0.2")
    print(f"  Запуск: {datetime.now().strftime('%d.%m.%Y %H:%M')}")
    print("=" * 60)


def init_pygame():
    print("⚙️ Инициализация Pygame...")
    pygame.init()
    pygame.mixer.init()
    pygame.font.init()
    pygame.display.set_caption(WINDOW_TITLE)
    print("✅ Pygame инициализирован")


def create_music():
    print("🎵 Загрузка саундтрека...")
    try:
        from music import MusicManager
        music = MusicManager(music_folder=MUSIC_FOLDER, volume=MUSIC_VOLUME)
        music.load_playlist(MUSIC_TRACKS)
        music.play(shuffle=True)
        print("✅ Музыка запущена")
        return music
    except Exception as e:
        print(f"⚠️ Музыка не загружена: {e}")
        return None


def create_game_state():
    print("🎮 Инициализация GameState...")
    from game_state import GameState
    gs = GameState()
    print(f"✅ GameState создан (дата: {gs.get_date_string()})")
    print(f"   Режим наблюдателя: {gs.observer_mode}")
    return gs


def create_map_engine(music, game_state):
    print("🗺️ Инициализация MapEngine...")
    from map_engine import MapEngine
    engine = MapEngine(music=music, game_state=game_state)
    print("✅ MapEngine создан")
    return engine


def create_ui(game_state):
    """Создаёт все UI-модули"""
    print("🎨 Инициализация UI...")
    ui = {}

    # TopBar
    try:
        from ui_topbar import TopBar
        ui['topbar'] = TopBar(SCREEN_WIDTH, game_state)
        print("✅ ui_topbar.py загружен")
    except Exception as e:
        ui['topbar'] = None
        print(f"⚠️ ui_topbar.py: {e}")

    # CountryWindow
    try:
        from ui_country import CountryWindow
        ui['country'] = CountryWindow(SCREEN_WIDTH, SCREEN_HEIGHT)
        print("✅ ui_country.py загружен")
    except Exception as e:
        ui['country'] = None
        print(f"⚠️ ui_country.py: {e}")

    # EventWindow
    try:
        from ui_event import EventWindow
        ui['event'] = EventWindow(SCREEN_WIDTH, SCREEN_HEIGHT, game_state)
        print("✅ ui_event.py загружен")
    except Exception as e:
        ui['event'] = None
        print(f"⚠️ ui_event.py: {e}")

    # FocusWindow
    try:
        from ui_focus_window import FocusWindow
        ui['focus'] = FocusWindow(SCREEN_WIDTH, SCREEN_HEIGHT, game_state)
        print("✅ ui_focus_window.py загружен")
    except Exception as e:
        ui['focus'] = None
        print(f"⚠️ ui_focus_window.py: {e}")

    return ui


def handle_ui_event(ui, event, game_state) -> bool:
    """UI перехватывает событие, если окно открыто"""
    # EventWindow — блокирует всё
    ew = ui.get('event')
    if ew and game_state.active_event:
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            result = ew.handle_click(event.pos)
            if result is not None:
                return True

    # FocusWindow
    fw = ui.get('focus')
    if fw and getattr(fw, 'visible', False):
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            if fw.handle_click(event.pos):
                return True
        elif event.type == pygame.MOUSEMOTION:
            fw.handle_hover(event.pos)
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button in (4, 5):
            direction = 'up' if event.button == 4 else 'down'
            fw.handle_scroll(direction)
            return True

    # CountryWindow
    cw = ui.get('country')
    if cw and getattr(cw, 'visible', False):
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            if cw.handle_click(event.pos):
                return True

    # TopBar
    tb = ui.get('topbar')
    if tb and hasattr(tb, 'handle_click'):
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            if tb.handle_click(event.pos):
                return True

    return False


def update_ui(ui, game_state, selected_province):
    """Обновляет UI каждый кадр"""
    # CountryWindow: показываем/скрываем по выбранной провинции
    cw = ui.get('country')
    if cw:
        if selected_province and not cw.visible:
            cw.show(selected_province)
        elif not selected_province and cw.visible:
            cw.hide()

    # TopBar
    tb = ui.get('topbar')
    if tb and hasattr(tb, 'update'):
        tb.update(game_state)

    # EventWindow
    ew = ui.get('event')
    if ew and hasattr(ew, 'update'):
        ew.update(game_state)


def draw_ui(ui, screen, game_state):
    """Рисует UI поверх карты"""
    # TopBar
    tb = ui.get('topbar')
    if tb:
        tb.draw(screen)

    # CountryWindow
    cw = ui.get('country')
    if cw:
        cw.draw(screen)

    # EventWindow
    ew = ui.get('event')
    if ew and game_state.active_event:
        ew.draw(screen)

    # FocusWindow
    fw = ui.get('focus')
    if fw and getattr(fw, 'visible', False):
        fw.draw(screen)

    # Индикатор режима наблюдателя
    if game_state.observer_mode:
        font = pygame.font.SysFont('Arial', 16, bold=True)
        text = font.render("РЕЖИМ НАБЛЮДАТЕЛЯ", True, (255, 200, 0))
        screen.blit(text, (SCREEN_WIDTH // 2 - 100, SCREEN_HEIGHT - 30))


def main():
    print_banner()

    try:
        init_pygame()
        music = create_music()
        game_state = create_game_state()
        map_engine = create_map_engine(music, game_state)
        ui = create_ui(game_state)

        print("🚀 Запуск игрового цикла...")
        print("=" * 60)
        print("🎮 Управление:")
        print("   ПРОБЕЛ — следующий ход (+1 месяц)")
        print("   F — древо фокусов")
        print("   ЛКМ — выбрать провинцию")
        print("   ПКМ + тянуть — двигать карту")
        print("   Колёсико — зум")
        print("   M — пауза музыки, N — трек")
        print("   ESC — выход")
        print("=" * 60)
        print("💡 Ивент выбора страны появится 1 мая 2030 (за 0.5 года до выборов)")
        print("=" * 60)

        running = True
        while running:
            for event in pygame.event.get():
                # Сначала UI
                if handle_ui_event(ui, event, game_state):
                    continue

                # Глобальные горячие клавиши
                if event.type == pygame.KEYDOWN:
                    fw = ui.get('focus')
                    if event.key == pygame.K_f and fw:
                        fw.toggle()
                    elif event.key == pygame.K_ESCAPE:
                        running = False

                # Передаём в map_engine
                if not map_engine._handle_single_event(event):
                    running = False

            # Обновление UI
            update_ui(ui, game_state, map_engine.selected_province)

            # Отрисовка
            map_engine._draw_ocean()
            map_engine._draw_provinces()
            map_engine._draw_info_panel()
            map_engine._draw_tooltip()
            map_engine._draw_date()
            draw_ui(ui, map_engine.screen, game_state)

            pygame.display.flip()
            map_engine.clock.tick(60)

        print("\n👋 Завершение работы History of Homeland...")

    except Exception as e:
        print(f"\n❌ Критическая ошибка: {e}")
        import traceback
        traceback.print_exc()
        input("\nНажмите Enter для выхода...")
        sys.exit(1)

    finally:
        pygame.quit()
        sys.exit(0)


if __name__ == "__main__":
    main()