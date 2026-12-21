"""
province.py — Модель провинции для HoH I
Описывает одну административную единицу РНР
"""

from dataclasses import dataclass, field
from typing import Optional, List, Tuple
from shapely.geometry import Polygon, MultiPolygon, Point


@dataclass
class Province:
    """Одна провинция на карте HoH I"""
    
    # Основные идентификаторы
    id: int                          # fid из GeoPackage (уникальный)
    name: str                        # Название на английском
    name_ru: str                     # Название на русском
    country: str                     # Страна-владелец (Russia, Belarus...)
    iso_code: str                    # Двухбуквенный код (RU, BY, KZ...)
    region_type: str                 # Тип (Oblast, Republic, Krai...)
    
    # География
    area_km2: float                  # Площадь в км²
    center_lat: float                # Широта центра (EPSG:4326)
    center_lon: float                # Долгота центра (EPSG:4326)
    
    # Геометрия (список полигонов)
    polygons: List[Polygon] = field(default_factory=list)
    
    # Игровые данные (заполняются позже)
    owner: Optional[str] = None      # Кто владеет (None = нейтральная)
    population: int = 0              # Население (пока 0)
    stability: float = 100.0         # Стабильность 0-100
    resources: dict = field(default_factory=dict)  # Ресурсы
    
    def __post_init__(self):
        """Инициализация после создания объекта"""
        # Если русское название пустое — берём английское
        if not self.name_ru or self.name_ru.strip() == '':
            self.name_ru = self.name
        
        # Владелец по умолчанию = страна
        if self.owner is None:
            self.owner = self.country
    
    @property
    def display_name(self) -> str:
        """Название для отображения в игре (русское)"""
        return self.name_ru
    
    @property
    def short_type(self) -> str:
        """Сокращённый тип для UI"""
        type_map = {
            'Oblast': 'Обл.',
            'Republic': 'Респ.',
            'Krai': 'Край',
            'Okrug': 'Округ',
            'City': 'Город',
            'Autonomous': 'АО',
            'Voblasts': 'Вобл.',
            'Apskritis': 'Уезд',
            'Respublika': 'Респ.',
        }
        return type_map.get(self.region_type, self.region_type)
    
    def get_bounding_box(self) -> Tuple[float, float, float, float]:
        """Возвращает (min_lon, min_lat, max_lon, max_lat)"""
        if not self.polygons:
            return (self.center_lon, self.center_lat, 
                    self.center_lon, self.center_lat)
        
        min_lon = min_lat = float('inf')
        max_lon = max_lat = float('-inf')
        
        for poly in self.polygons:
            bounds = poly.bounds  # (minx, miny, maxx, maxy)
            min_lon = min(min_lon, bounds[0])
            min_lat = min(min_lat, bounds[1])
            max_lon = max(max_lon, bounds[2])
            max_lat = max(max_lat, bounds[3])
        
        return (min_lon, min_lat, max_lon, max_lat)
    
    def contains_point(self, lat: float, lon: float) -> bool:
        """Проверяет, находится ли точка внутри провинции"""
        point = Point(lon, lat)
        for poly in self.polygons:
            if poly.contains(point):
                return True
        return False
    
    def to_dict(self) -> dict:
        """Сериализация в словарь (для JSON)"""
        return {
            'id': self.id,
            'name': self.name,
            'name_ru': self.name_ru,
            'country': self.country,
            'iso_code': self.iso_code,
            'type': self.region_type,
            'area_km2': self.area_km2,
            'center': {'lat': self.center_lat, 'lon': self.center_lon},
            'owner': self.owner,
            'population': self.population,
            'stability': self.stability,
        }
    
    def __repr__(self) -> str:
        return f"Province({self.name_ru}, {self.country}, {self.area_km2:.0f} км²)"