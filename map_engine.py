"""
map_engine.py — Движок отрисовки карты HoH I (пре-бета v0.2)
Исправлено: проекция, game_state, _handle_single_event
"""
import pygame
import math
from datetime import datetime
from typing import Tuple
from data_loader import load_provinces
from country import create_hoh_countries
from game_state import GameState


SCREEN_WIDTH = 1280
SCREEN_HEIGHT = 720
INFO_PANEL_WIDTH = 300
MAP_WIDTH = SCREEN_WIDTH - INFO_PANEL_WIDTH
MAP_HEIGHT = SCREEN_HEIGHT
FPS = 60

COLOR_OCEAN = (20, 40, 80)
COLOR_BORDER = (30, 30, 30)
COLOR_HOVER = (255, 255, 100)
COLOR_SELECTED = (255, 200, 0)
COLOR_TEXT = (240, 240, 240)
COLOR_PANEL = (40, 40, 50)

HOH_COLORS = {
    'NI': (255, 215, 0),
    'LNR': (220, 50, 100),
    'RNR': (0, 0, 128),
    'SSO': (128, 0, 128),
    'DVSDR': (255, 140, 0),
    'BY': (50, 150, 50),
    'KZ': (0, 180, 180),
    'LV': (200, 180, 50),
    'LT': (200, 150, 50),
    'EE': (100, 180, 220),
    'NEUTRAL': (128, 128, 128),
}

# Даты ключевых событий лора (для перекраски по дате).
DATE_SSO_SECESSION = datetime(2027, 1, 15)
DATE_NI_PROCLAIMED = datetime(2027, 11, 24)
DATE_RNR_TO_LNR = datetime(2030, 12, 1)

# Претензия НИ на Хакасию: красная рамка вокруг спорной провинции.
CLAIM_FLAG = 'ni_claims_khakassia'
CLAIM_BORDER_COLOR = (255, 0, 0)
CLAIM_BORDER_WIDTH = 2


def simplify_polygon(coords, tolerance=0.3):
    if len(coords) < 4:
        return coords
    result = [coords[0]]
    for i in range(1, len(coords) - 1):
        x1, y1 = result[-1]
        x2, y2 = coords[i]
        if math.sqrt((x2 - x1) ** 2 + (y2 - y1) ** 2) >= tolerance:
            result.append(coords[i])
    result.append(coords[-1])
    return result


def polygon_to_screen(engine, coords):
    return [engine._geo_to_screen(lon, lat) for lon, lat in coords]


def _point_on_segment(lon, lat, x1, y1, x2, y2, eps=1e-12):
    """Точка лежит на отрезке (включительно, с малым допуском)."""
    cross = (lon - x1) * (y2 - y1) - (lat - y1) * (x2 - x1)
    if abs(cross) > eps:
        return False
    return (min(x1, x2) - eps <= lon <= max(x1, x2) + eps
            and min(y1, y2) - eps <= lat <= max(y1, y2) + eps)


def point_in_ring(lon, lat, ring):
    """Ray casting: чётное/нечётное число пересечений луча вправо."""
    if not ring or len(ring) < 3:
        return False

    inside = False
    j = len(ring) - 1
    for i in range(len(ring)):
        xi, yi = ring[i][0], ring[i][1]
        xj, yj = ring[j][0], ring[j][1]

        # Точка на границе кольца считается принадлежащей ему.
        if _point_on_segment(lon, lat, xi, yi, xj, yj):
            return True

        if (yi > lat) != (yj > lat):
            x_cross = xi + (lat - yi) * (xj - xi) / (yj - yi)
            if lon < x_cross:
                inside = not inside
        j = i
    return inside


def point_in_polygon_rings(lon, lat, rings):
    """Точка внутри внешнего кольца и вне колец-отверстий."""
    if not rings:
        return False
    if not point_in_ring(lon, lat, rings[0]):
        return False
    for hole in rings[1:]:
        if point_in_ring(lon, lat, hole):
            return False
    return True


def point_in_province(province, lon, lat):
    """Проверяет попадание точки в Polygon/MultiPolygon провинции."""
    geom = getattr(province, 'geometry', None)
    if not isinstance(geom, dict):
        return False

    geom_type = geom.get('type', '')
    coords = geom.get('coordinates', []) or []
    if geom_type == 'Polygon':
        return point_in_polygon_rings(lon, lat, coords)
    if geom_type == 'MultiPolygon':
        return any(
            point_in_polygon_rings(lon, lat, polygon)
            for polygon in coords
        )
    return False


class Camera:
    def __init__(self, map_width, map_height):
        self.map_width = map_width
        self.map_height = map_height
        self.zoom = 1.0
        self.offset_x = 0.0
        self.offset_y = 0.0
        self.dragging = False
        self.drag_start = (0, 0)

    def zoom_at(self, factor, px, py):
        old_zoom = self.zoom
        self.zoom = max(0.3, min(self.zoom * factor, 10.0))
        self.offset_x = px - (px - self.offset_x) * (self.zoom / old_zoom)
        self.offset_y = py - (py - self.offset_y) * (self.zoom / old_zoom)

    def start_drag(self, pos):
        self.dragging = True
        self.drag_start = pos

    def end_drag(self):
        self.dragging = False

    def move(self, pos):
        if self.dragging:
            dx = pos[0] - self.drag_start[0]
            dy = pos[1] - self.drag_start[1]
            self.offset_x += dx
            self.offset_y += dy
            self.drag_start = pos


class Projection:
    def __init__(self, min_lon, max_lon, min_lat, max_lat, width, height):
        self.min_lon = min_lon
        self.max_lon = max_lon
        self.min_lat = min_lat
        self.max_lat = max_lat
        self.width = width
        self.height = height
        avg_lat = (min_lat + max_lat) / 2
        self.lon_scale = math.cos(math.radians(avg_lat))
        self.phys_w = (max_lon - min_lon) * self.lon_scale
        self.phys_h = (max_lat - min_lat)
        self.fit = min(width / self.phys_w, height / self.phys_h)

    def lon_to_x(self, lon):
        return (lon - self.min_lon) * self.lon_scale * self.fit

    def lat_to_y(self, lat):
        return (self.max_lat - lat) * self.fit

    def geo_to_screen(self, lon, lat, camera):
        # Возвращаем float без int()-округления: иначе screen_to_geo
        # перестаёт быть строго обратным преобразованием.
        x = self.lon_to_x(lon) * camera.zoom + camera.offset_x
        y = self.lat_to_y(lat) * camera.zoom + camera.offset_y
        return x, y

    def screen_to_geo(self, px, py, camera):
        lon = ((px - camera.offset_x) / camera.zoom) / (self.lon_scale * self.fit) + self.min_lon
        lat = self.max_lat - ((py - camera.offset_y) / camera.zoom) / self.fit
        return lon, lat


class MapEngine:
    def __init__(self, music=None, game_state=None):
        pygame.init()
        if not pygame.font.get_init():
            pygame.font.init()

        self.screen = pygame.display.set_mode((SCREEN_WIDTH, SCREEN_HEIGHT))
        pygame.display.set_caption("History of Homeland I")
        self.clock = pygame.time.Clock()
        self.font = pygame.font.SysFont('Arial', 14)
        self.font_large = pygame.font.SysFont('Arial', 20)
        self.font_small = pygame.font.SysFont('Arial', 12)

        self.music = music

        print("🗺️ Загрузка провинций...")
        self.provinces = load_provinces()
        print(f"✅ Загружено {len(self.provinces)} провинций")

        print("🏳️ Создание стран по лору HoH I...")
        self.countries = create_hoh_countries(self.provinces)
        for code, c in self.countries.items():
            print(f"   {c}")

        self.game_state: GameState = game_state if game_state is not None else GameState()

        province_map: dict = {}
        for country in self.countries.values():
            for province in country.provinces:
                if province.id is not None:
                    province_map[int(province.id)] = country.code
        self.game_state.set_province_map(province_map)

        self.camera = Camera(MAP_WIDTH, MAP_HEIGHT)
        self.selected_province = None
        self.hovered_province = None

        self._init_projection()
        self._center_camera()

    def _init_projection(self):
        all_lons, all_lats = [], []
        for p in self.provinces:
            bbox = p.get_bounding_box()
            all_lons.extend([bbox[0], bbox[2]])
            all_lats.extend([bbox[1], bbox[3]])
        self.projection = Projection(
            min(all_lons), max(all_lons),
            min(all_lats), max(all_lats),
            MAP_WIDTH, MAP_HEIGHT
        )

    def _center_camera(self):
        # центрируем по физическому размеру при текущем zoom
        self.camera.offset_x = (MAP_WIDTH - self.projection.phys_w * self.projection.fit * self.camera.zoom) / 2
        self.camera.offset_y = (MAP_HEIGHT - self.projection.phys_h * self.projection.fit * self.camera.zoom) / 2

    def _geo_to_screen(self, lon, lat):
        return self.projection.geo_to_screen(lon, lat, self.camera)

    def _screen_to_geo(self, px, py):
        return self.projection.screen_to_geo(px, py, self.camera)

    # ------------------------------------------------------------------
    # Спорные территории: определение провинций и флаги
    # ------------------------------------------------------------------
    @staticmethod
    def _province_iso_code(province) -> str:
        """Региональный ISO-код провинции (RU-KK, RU-AL, RU-ALT, RU-KYA).

        В data_loader поле iso_code хранит двухбуквенный код страны (iso_a2),
        поэтому сначала проверяем возможное поле iso_3166_2, затем iso_code.
        """
        for attr in ('iso_3166_2', 'iso_code'):
            value = getattr(province, attr, None)
            if isinstance(value, str):
                code = value.strip().upper()
                if code.startswith('RU-'):
                    return code
        return ''

    @staticmethod
    def _province_names(province) -> Tuple[str, str]:
        """Возвращает русское и латинское название провинции (fallback)."""
        name_ru = getattr(province, 'name_ru', None) or ''
        name = getattr(province, 'name', None) or ''
        return str(name_ru), str(name)

    @classmethod
    def _is_khakassia(cls, province) -> bool:
        """Хакасия — спорная территория с претензией НИ."""
        if cls._province_iso_code(province) == 'RU-KK':
            return True
        name_ru, name = cls._province_names(province)
        return ('Хакас' in name_ru or 'Хакас' in name
                or name.strip().lower() == 'khakass')

    @classmethod
    def _is_altai(cls, province) -> bool:
        """Республика Алтай (RU-AL) и Алтайский край (RU-ALT)."""
        code = cls._province_iso_code(province)
        if code in ('RU-AL', 'RU-ALT'):
            return True
        name_ru, name = cls._province_names(province)
        name_lower = name.lower()
        return ('Алтай' in name_ru or 'Алтай' in name
                or 'altay' in name_lower or 'altai' in name_lower)

    @classmethod
    def _is_krasnoyarsk(cls, province) -> bool:
        """Красноярский край (RU-KYA) — целиком уходит ССО."""
        if cls._province_iso_code(province).startswith('RU-KYA'):
            return True
        name_ru, name = cls._province_names(province)
        return ('Красноярск' in name_ru or 'Красноярск' in name
                or 'krasnoyarsk' in name.lower())

    def _has_flag(self, flag: str) -> bool:
        """Проверяет наличие флага в game_state.flags."""
        flags = getattr(self.game_state, 'flags', None)
        if flags is None:
            return False
        try:
            return flag in flags
        except TypeError:
            return False

    def _khakassia_owner(self) -> str:
        """Текущий владелец Хакасии из game_state (по умолчанию 'LNR')."""
        return str(getattr(self.game_state, 'khakassia_owner', 'LNR') or 'LNR')

    def _has_ni_claim(self, province) -> bool:
        """Активна ли претензия НИ на Хакасию.

        Нужны: провинция — Хакасия, флаг ni_claims_khakassia установлен,
        и контроль ещё не перешёл к НИ (owner != 'NI' и нет флага сделки).
        """
        if not self._is_khakassia(province):
            return False
        if not self._has_flag(CLAIM_FLAG):
            return False
        if self._khakassia_owner() == 'NI':
            return False
        return not self._has_flag('khakassia_peacefully_acquired')

    # ------------------------------------------------------------------
    # Цвета провинций
    # ------------------------------------------------------------------
    def _get_province_color(self, province) -> Tuple[int, int, int]:
        """Цвет провинции с учётом дат лора и спорных территорий.

        Хакасия: НИ (золото) только после перехода по сделке
        (khakassia_owner == 'NI' или флаг khakassia_peacefully_acquired),
        иначе РНР (синий) до 01.12.2030 и ЛНР (малиновый) после.
        Алтай и Красноярский край красятся по датам событий.
        Остальные провинции — через game_state.get_owner_tag().
        """
        if self._is_khakassia(province):
            if (self._khakassia_owner() == 'NI'
                    or self._has_flag('khakassia_peacefully_acquired')):
                return HOH_COLORS['NI']
            if self.game_state.current_date >= DATE_RNR_TO_LNR:
                return HOH_COLORS['LNR']
            return HOH_COLORS['RNR']

        if self._is_altai(province) and self.game_state.current_date >= DATE_NI_PROCLAIMED:
            return HOH_COLORS['NI']

        if (self._is_krasnoyarsk(province)
                and self.game_state.current_date >= DATE_SSO_SECESSION):
            return HOH_COLORS['SSO']

        tag = self.game_state.get_owner_tag(province)
        return HOH_COLORS.get(tag, HOH_COLORS['NEUTRAL'])

    def _draw_claim_border(self, province) -> None:
        """Рисует красную рамку претензии НИ вокруг Хакасии (2px).

        Рамка показывается, пока провинция остаётся спорной: флаг
        ni_claims_khakassia установлен, а контроль ещё не перешёл к НИ.
        """
        if province is None or not self._has_ni_claim(province):
            return

        geom = province.geometry
        geom_type = geom.get('type', '')
        geom_coords = geom.get('coordinates', [])
        polygons = []
        if geom_type == 'Polygon':
            polygons = [geom_coords]
        elif geom_type == 'MultiPolygon':
            polygons = geom_coords
        else:
            return

        tolerance = 0.3 / self.camera.zoom
        for polygon in polygons:
            outer_ring = polygon[0] if polygon else []
            if len(outer_ring) < 3:
                continue
            simplified = simplify_polygon(outer_ring, tolerance)
            points = polygon_to_screen(self, simplified)
            if len(points) < 3:
                continue
            xs = [p[0] for p in points]
            ys = [p[1] for p in points]
            if (max(xs) < 0 or min(xs) > MAP_WIDTH or
                    max(ys) < 0 or min(ys) > MAP_HEIGHT):
                continue
            try:
                pygame.draw.lines(
                    self.screen, CLAIM_BORDER_COLOR, True, points,
                    CLAIM_BORDER_WIDTH
                )
            except ValueError:
                pass

    def _get_owner_name(self, province):
        return self.game_state.get_owner_name(province)

    def _draw_ocean(self):
        self.screen.fill(COLOR_OCEAN)

    def _draw_provinces(self):
        sorted_prov = sorted(self.provinces, key=lambda p: p.area_km2, reverse=True)
        for province in sorted_prov:
            geom = province.geometry
            geom_type = geom.get('type', '')
            geom_coords = geom.get('coordinates', [])

            color = self._get_province_color(province)
            if province == self.selected_province:
                color = COLOR_SELECTED
            elif province == self.hovered_province:
                color = COLOR_HOVER

            polygons = []
            if geom_type == 'Polygon':
                polygons = [geom_coords]
            elif geom_type == 'MultiPolygon':
                polygons = geom_coords

            tolerance = 0.3 / self.camera.zoom
            for polygon in polygons:
                outer_ring = polygon[0] if polygon else []
                if len(outer_ring) < 3:
                    continue
                simplified = simplify_polygon(outer_ring, tolerance)
                points = polygon_to_screen(self, simplified)
                xs = [p[0] for p in points]
                ys = [p[1] for p in points]
                if (max(xs) < 0 or min(xs) > MAP_WIDTH or
                        max(ys) < 0 or min(ys) > MAP_HEIGHT):
                    continue
                if len(points) >= 3:
                    try:
                        pygame.draw.polygon(self.screen, color, points)
                        pygame.draw.polygon(self.screen, COLOR_BORDER, points, 1)
                    except ValueError:
                        pass

        # Рамки претензий (Хакасия) рисуем поверх провинций
        for province in self.provinces:
            self._draw_claim_border(province)

    def _draw_info_panel(self):
        panel_rect = pygame.Rect(MAP_WIDTH, 0, INFO_PANEL_WIDTH, SCREEN_HEIGHT)
        pygame.draw.rect(self.screen, COLOR_PANEL, panel_rect)
        pygame.draw.line(self.screen, (80, 80, 80), (MAP_WIDTH, 0), (MAP_WIDTH, SCREEN_HEIGHT), 2)

        title = self.font_large.render("HoH I — Карта РНР", True, COLOR_TEXT)
        self.screen.blit(title, (MAP_WIDTH + 10, 10))

        y = 50
        if self.selected_province:
            p = self.selected_province
            owner_name = self._get_owner_name(p)
            lines = [
                f"Название: {p.display_name}",
                f"Владелец: {owner_name}",
                f"Исходная страна: {p.country}",
                f"Код: {p.iso_code}",
                f"Тип: {p.region_type}",
                f"Площадь: {p.area_km2:,.0f} км²",
                f"ID: {p.id}",
                f"Координаты: {p.center_lat:.2f}, {p.center_lon:.2f}",
            ]
            if self._has_ni_claim(p):
                lines.insert(2, "⚠️ Территориальная претензия НИ")
            for line in lines:
                text = self.font.render(line, True, COLOR_TEXT)
                self.screen.blit(text, (MAP_WIDTH + 10, y))
                y += 22
        else:
            text = self.font.render("Кликни по провинции", True, (150, 150, 150))
            self.screen.blit(text, (MAP_WIDTH + 10, y))

        y = SCREEN_HEIGHT - 120
        stats = [
            f"Всего провинций: {len(self.provinces)}",
            f"Стран HoH I: {len(self.countries)}",
            f"Масштаб: {self.camera.zoom:.2f}x",
            "Колёсико — зум",
            "ПКМ + тянуть — двигать",
            "ПРОБЕЛ — следующий ход",
        ]
        for line in stats:
            text = self.font.render(line, True, (150, 150, 150))
            self.screen.blit(text, (MAP_WIDTH + 10, y))
            y += 20

    def _draw_tooltip(self):
        if self.hovered_province and self.hovered_province != self.selected_province:
            p = self.hovered_province
            owner_name = self._get_owner_name(p)
            tooltip_text = f"{p.display_name} ({owner_name})"
            text = self.font.render(tooltip_text, True, (0, 0, 0))
            mx, my = pygame.mouse.get_pos()
            rect = text.get_rect()
            rect.x = mx + 15
            rect.y = my - 25
            bg_rect = rect.inflate(10, 10)
            pygame.draw.rect(self.screen, (255, 255, 200), bg_rect)
            pygame.draw.rect(self.screen, (0, 0, 0), bg_rect, 1)
            self.screen.blit(text, rect)

    def _draw_date(self):
        date_text = self.game_state.get_date_string()
        text = self.font_large.render(date_text, True, COLOR_TEXT)
        self.screen.blit(text, (10, 10))
        hint = self.font_small.render("ПРОБЕЛ — следующий ход (+1 месяц)", True, (150, 150, 150))
        self.screen.blit(hint, (10, 40))

    def _find_province_at(self, px, py):
        """Возвращает провинцию под экранной точкой (point-in-polygon)."""
        lon, lat = self._screen_to_geo(px, py)
        candidates = []
        for province in self.provinces:
            # Bbox — только быстрый отсев; попадание проверяем точно
            # ray casting-тестом по полигону провинции.
            bbox = province.get_bounding_box()
            min_lon, min_lat, max_lon, max_lat = bbox
            if not (min_lon <= lon <= max_lon and min_lat <= lat <= max_lat):
                continue
            if point_in_province(province, lon, lat):
                candidates.append(province)
        if not candidates:
            return None
        return min(candidates, key=lambda p: p.area_km2)

    def _handle_single_event(self, event) -> bool:
        """Обрабатывает одно событие. Возвращает False если нужно выйти."""
        if event.type == pygame.QUIT:
            return False
        elif event.type == pygame.KEYDOWN:
            if event.key == pygame.K_SPACE:
                self.game_state.advance_turn()
                print(f"📅 Ход: {self.game_state.get_date_string()}")
            elif event.key == pygame.K_m and self.music:
                self.music.toggle_pause()
            elif event.key == pygame.K_n and self.music:
                self.music.next_track()
        elif event.type == pygame.MOUSEBUTTONDOWN:
            if event.button == 1:
                px, py = event.pos
                if px < MAP_WIDTH:
                    prov = self._find_province_at(px, py)
                    self.selected_province = prov
                    if prov:
                        print(f"🖱️ Клик: {prov.display_name} → {self._get_owner_name(prov)}")
            elif event.button == 3:
                self.camera.start_drag(event.pos)
            elif event.button == 4:
                self.camera.zoom_at(1.2, event.pos[0], event.pos[1])
            elif event.button == 5:
                self.camera.zoom_at(1 / 1.2, event.pos[0], event.pos[1])
        elif event.type == pygame.MOUSEBUTTONUP:
            if event.button == 3:
                self.camera.end_drag()
        elif event.type == pygame.MOUSEMOTION:
            px, py = event.pos
            if px < MAP_WIDTH:
                self.hovered_province = self._find_province_at(px, py)
            else:
                self.hovered_province = None
            self.camera.move(event.pos)
        return True

    def _handle_events(self):
        for event in pygame.event.get():
            if not self._handle_single_event(event):
                return False
        return True

    def run(self):
        print("🎮 Запуск движка карты...")
        running = True
        while running:
            running = self._handle_events()
            if self.music:
                self.music.update()
            self._draw_ocean()
            self._draw_provinces()
            self._draw_info_panel()
            self._draw_tooltip()
            self._draw_date()
            pygame.display.flip()
            self.clock.tick(FPS)
        pygame.quit()
        print("👋 Движок закрыт")


if __name__ == "__main__":
    engine = MapEngine()
    engine.run()