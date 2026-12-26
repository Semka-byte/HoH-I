"""
data_loader.py — Загрузка карты РНР из GeoJSON для HoH I
ИСПРАВЛЕННАЯ ВЕРСИЯ: рабочая функция расчёта площади
"""
import json
import math
from pathlib import Path
from typing import List, Optional, Tuple


RNR_COUNTRIES = ('Russia', 'Belarus', 'Kazakhstan', 
                 'Latvia', 'Lithuania', 'Estonia')

DEFAULT_GEOJSON = Path(__file__).parent / "rnr_regional_map.geojson"

# Возможные имена ключа регионального ISO-кода в properties GeoJSON.
ISO_3166_2_KEYS = ('iso_3166_2', 'iso3166_2', 'adm2_code', 'iso_3166_2_code')


class Province:
    def __init__(self, fid: int, name: str, name_ru: str, country: str,
                 iso_code: str, region_type: str, area_km2: float,
                 center_lat: float, center_lon: float, geometry: dict,
                 iso_3166_2: str = ''):
        self.id = fid
        self.name = name or ""
        self.name_ru = name_ru or name or ""
        self.country = country
        self.iso_code = iso_code
        # Региональный ISO-код (например RU-KK, RU-AL, RU-ALT, RU-KYA).
        # Может отсутствовать в GeoJSON — тогда остаётся пустая строка.
        self.iso_3166_2 = (iso_3166_2 or '').strip().upper()
        self.region_type = region_type or "Unknown"
        self.area_km2 = area_km2
        self.center_lat = center_lat
        self.center_lon = center_lon
        self.geometry = geometry
        self.owner = country
        self.population = 0
        self.stability = 100.0
    
    @property
    def display_name(self) -> str:
        return self.name_ru
    
    def get_bounding_box(self) -> Tuple[float, float, float, float]:
        coords = self._extract_all_coords()
        if not coords:
            return (self.center_lon, self.center_lat, 
                    self.center_lon, self.center_lat)
        lons = [c[0] for c in coords]
        lats = [c[1] for c in coords]
        return (min(lons), min(lats), max(lons), max(lats))
    
    def _extract_all_coords(self) -> List[Tuple[float, float]]:
        coords = []
        geom_type = self.geometry.get('type', '')
        geom_coords = self.geometry.get('coordinates', [])
        
        if geom_type == 'Polygon':
            for ring in geom_coords:
                coords.extend(ring)
        elif geom_type == 'MultiPolygon':
            for polygon in geom_coords:
                for ring in polygon:
                    coords.extend(ring)
        return coords
    
    def to_dict(self) -> dict:
        return {
            'id': self.id, 'name': self.name, 'name_ru': self.name_ru,
            'country': self.country, 'iso_code': self.iso_code,
            'iso_3166_2': self.iso_3166_2,
            'type': self.region_type, 'area_km2': self.area_km2,
            'center': {'lat': self.center_lat, 'lon': self.center_lon},
            'owner': self.owner,
        }
    
    def __repr__(self) -> str:
        return f"Province({self.name_ru}, {self.country}, {self.area_km2:,.0f} км²)"


def safe_str(val, default: str = '') -> str:
    return str(val).strip() if val is not None else default


def safe_num(val, default=0) -> float:
    if val is None:
        return default
    try:
        return float(val)
    except (ValueError, TypeError):
        return default


def _extract_coords(geom: dict) -> List[Tuple[float, float]]:
    coords = []
    geom_type = geom.get('type', '')
    geom_coords = geom.get('coordinates', [])
    
    if geom_type == 'Polygon':
        for ring in geom_coords:
            coords.extend(ring)
    elif geom_type == 'MultiPolygon':
        for polygon in geom_coords:
            for ring in polygon:
                coords.extend(ring)
    return coords


def _calc_area_from_bbox(geom: dict, center_lat: float) -> float:
    coords = _extract_coords(geom)
    if not coords:
        return 0.0
    
    lons = [c[0] for c in coords]
    lats = [c[1] for c in coords]
    
    min_lon, max_lon = min(lons), max(lons)
    min_lat, max_lat = min(lats), max(lats)
    
    width_km = (max_lon - min_lon) * 111.32 * abs(math.cos(math.radians(center_lat)))
    height_km = (max_lat - min_lat) * 110.54
    area_km2_bbox = width_km * height_km
    
    # Динамический коэффициент: чем больше bbox, тем меньше коэффициент
    if area_km2_bbox > 1_000_000:  # > 1 млн км² (гиганты)
        shape_factor = 0.45
    elif area_km2_bbox > 100_000:  # 100k - 1M (крупные)
        shape_factor = 0.55
    elif area_km2_bbox > 10_000:   # 10k - 100k (средние)
        shape_factor = 0.65
    else:                          # < 10k (мелкие)
        shape_factor = 0.75
    
    return area_km2_bbox * shape_factor


def load_provinces(
    geojson_path: str | Path = DEFAULT_GEOJSON,
    countries: Optional[tuple] = None
) -> List[Province]:
    if countries is None:
        countries = RNR_COUNTRIES
    
    geojson_path = Path(geojson_path)
    if not geojson_path.exists():
        raise FileNotFoundError(f"GeoJSON не найден: {geojson_path}")
    
    with open(geojson_path, 'r', encoding='utf-8') as f:
        data = json.load(f)
    
    provinces = []
    skipped = 0
    feature_index = 0
    
    for feature in data.get('features', []):
        props = feature.get('properties', {})
        geom = feature.get('geometry', {})
        
        name = safe_str(props.get('name'))
        name_ru = safe_str(props.get('name_ru'))
        admin = safe_str(props.get('admin'))
        iso_a2 = safe_str(props.get('iso_a2'))

        # Региональный ISO-код: берём первый непустой ключ из известных,
        # отсутствующие ключи и пустые значения игнорируем.
        iso_3166_2 = ''
        for iso_key in ISO_3166_2_KEYS:
            candidate = safe_str(props.get(iso_key))
            if candidate:
                iso_3166_2 = candidate.upper()
                break

        region_type = safe_str(props.get('type'))
        area_sqkm = safe_num(props.get('area_sqkm'), 0)
        lat = safe_num(props.get('latitude'), 0)
        lon = safe_num(props.get('longitude'), 0)
        
        fid = feature_index
        feature_index += 1
        
        if admin not in countries:
            continue
        
        if not name and not name_ru:
            skipped += 1
            continue
        
        # Площадь
        if area_sqkm > 0:
            area = area_sqkm
        else:
            area = _calc_area_from_bbox(geom, lat if lat else 55.0)
        
        # Центр
        if not lat or not lon:
            coords = _extract_coords(geom)
            if coords:
                lons = [c[0] for c in coords]
                lats = [c[1] for c in coords]
                lon = sum(lons) / len(lons)
                lat = sum(lats) / len(lats)
        
        province = Province(
            fid=fid, name=name, name_ru=name_ru, country=admin,
            iso_code=iso_a2, region_type=region_type, 
            area_km2=round(area, 2),
            center_lat=float(lat), center_lon=float(lon), geometry=geom,
            iso_3166_2=iso_3166_2
        )
        provinces.append(province)
    
    print(f"✅ Загружено {len(provinces)} провинций (пропущено: {skipped})")
    return provinces


def save_to_json(provinces: List[Province], 
                 output_path: str | Path = "rnr_regions_data.json") -> None:
    data = [p.to_dict() for p in provinces]
    with open(output_path, 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    print(f"💾 Сохранено {len(data)} провинций в {output_path}")


def get_by_country(provinces: List[Province], country: str) -> List[Province]:
    return [p for p in provinces if p.country == country]


def get_by_id(provinces: List[Province], province_id: int) -> Optional[Province]:
    for p in provinces:
        if p.id == province_id:
            return p
    return None


if __name__ == "__main__":
    print("=" * 60)
    print("Тест data_loader.py (ИСПРАВЛЕННАЯ ВЕРСИЯ)")
    print("=" * 60)
    
    provinces = load_provinces()
    
    print("\n📊 Статистика по странам:")
    for country in RNR_COUNTRIES:
        country_prov = get_by_country(provinces, country)
        total_area = sum(p.area_km2 for p in country_prov)
        print(f"  {country}: {len(country_prov)} регионов, {total_area:,.0f} км²")
    
    print("\n🗺️ Первые 10 провинций:")
    for p in provinces[:10]:
        print(f"  ID={p.id:3d} | {p}")
    
    if provinces:
        save_to_json(provinces)
    
    print("\n✅ Тест завершён!")