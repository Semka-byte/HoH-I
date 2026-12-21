"""
country.py — Классы стран для HoH I (History of Homeland)
Адаптировано под лор: НИ, ЛНР, РНР, ССО, ДВСДР
"""
from typing import List, Dict, Optional, Tuple


# =============================================================================
# ИДЕОЛОГИИ
# =============================================================================
IDEOLOGY_COLORS = {
    "monarchy":       (255, 215, 0),    # Золото — НИ
    "literary_com":   (220, 50, 100),   # Малиновый — ЛНР
    "chaotic_demo":   (50, 100, 220),   # Синий — РНР
    "tribal":         (128, 0, 128),    # Фиолетовый — ССО
    "social_demo":    (255, 140, 0),    # Оранжевый — ДВСДР
    "neutral":        (128, 128, 128),  # Серый — нейтралы
}


# =============================================================================
# КЛАСС СТРАНЫ
# =============================================================================
class Country:
    """Страна в HoH I"""

    def __init__(self, name: str, code: str, ideology: str,
                 leader: str, capital_id: int, color: Tuple[int, int, int],
                 provinces: Optional[List] = None):
        self.name = name
        self.code = code
        self.ideology = ideology
        self.leader = leader
        self.capital_id = capital_id
        self.color = color
        self.provinces = provinces or []

        # === Ресурсы ===
        self.money = 1000.0
        self.stability = 75.0
        self.war_support = 50.0
        self.political_power = 100.0
        self.manpower = 0
        self.industrial_capacity = 0
        self.research_speed = 1.0
        self.culture_power = 0.0

        # === Дипломатия ===
        self.allies: List[str] = []
        self.enemies: List[str] = []
        self.relations: Dict[str, float] = {}

        # === Фокусы ===
        self.focus_tree: List[Dict] = []
        self.current_focus: Optional[Dict] = None
        self.focus_progress = 0.0
        self.completed_focuses: set = set()

        # === Национальные духи ===
        self.spirits: List[Dict] = []

        # === Флаги состояния ===
        self.is_at_war = False
        self.is_major = True
        self.is_player = False

    # ---------------------------------------------------------------------
    # Свойства
    # ---------------------------------------------------------------------
    @property
    def total_area(self) -> float:
        return sum(p.area_km2 for p in self.provinces)

    @property
    def total_population(self) -> int:
        return sum(p.population for p in self.provinces)

    @property
    def ideology_color(self) -> Tuple[int, int, int]:
        return IDEOLOGY_COLORS.get(self.ideology, (128, 128, 128))

    # ---------------------------------------------------------------------
    # Провинции
    # ---------------------------------------------------------------------
    def add_province(self, province):
        self.provinces.append(province)
        province.owner = self.code
        self._recalculate()

    def remove_province(self, province):
        if province in self.provinces:
            self.provinces.remove(province)
            province.owner = None
            self._recalculate()

    def _recalculate(self):
        self.manpower = int(sum(p.population for p in self.provinces))
        self.industrial_capacity = sum(
            p.area_km2 * 0.01 for p in self.provinces
        )

    # ---------------------------------------------------------------------
    # Дипломатия
    # ---------------------------------------------------------------------
    def declare_war(self, target_code: str):
        if target_code not in self.enemies:
            self.enemies.append(target_code)
            self.war_support = min(100, self.war_support + 10)
            self.stability = max(0, self.stability - 5)

    def make_peace(self, target_code: str):
        if target_code in self.enemies:
            self.enemies.remove(target_code)

    def form_alliance(self, target_code: str):
        if target_code not in self.allies:
            self.allies.append(target_code)

    def set_relation(self, target_code: str, value: float):
        self.relations[target_code] = max(-100, min(100, value))

    # ---------------------------------------------------------------------
    # Фокусы (исправленная версия — без ошибок Pylance)
    # ---------------------------------------------------------------------
    def get_focus(self, focus_id: str) -> Optional[Dict]:
        for f in self.focus_tree:
            if f.get('id') == focus_id:
                return f
        return None

    def can_start_focus(self, focus_id: str) -> bool:
        focus = self.get_focus(focus_id)
        if focus is None:
            return False
        if focus_id in self.completed_focuses:
            return False
        for prereq_id in focus.get('prerequisites', []):
            if prereq_id not in self.completed_focuses:
                return False
        return True

    def start_focus(self, focus_id: str) -> bool:
        focus = self.get_focus(focus_id)
        # Явная проверка — Pylance теперь знает, что focus не None
        if focus is None or not self.can_start_focus(focus_id):
            return False
        self.current_focus = focus
        self.focus_progress = 0.0
        return True

    def advance_focus(self, days: int = 1) -> Optional[Dict]:
        focus = self.current_focus
        if focus is None:
            return None
        self.focus_progress += days
        required = focus.get('cost_days', 70)
        if self.focus_progress >= required:
            return self._complete_focus()
        return None

    def _complete_focus(self) -> Optional[Dict]:
        focus = self.current_focus
        if focus is None:          # ← ключевая строка: type narrowing для Pylance
            return None
        self.completed_focuses.add(focus['id'])
        effects = focus.get('effects') or {}
        self._apply_effects(effects)
        self.current_focus = None
        self.focus_progress = 0.0
        return effects

    def _apply_effects(self, effects: Dict):
        for effect, value in effects.items():
            if effect == 'stability':
                self.stability = max(0, min(100, self.stability + value))
            elif effect == 'war_support':
                self.war_support = max(0, min(100, self.war_support + value))
            elif effect == 'political_power':
                self.political_power += value
            elif effect == 'money':
                self.money += value
            elif effect == 'research_speed':
                self.research_speed += value / 100
            elif effect == 'culture_power':
                self.culture_power += value
            elif effect.startswith('relations_'):
                target = effect.split('_', 1)[1]
                self.set_relation(target, self.relations.get(target, 0) + value)
            elif effect == 'declare_war_on':
                self.declare_war(value)
            elif effect == 'add_infantry_divisions':
                self.manpower += value * 10000
            elif effect == 'add_tank_divisions':
                self.manpower += value * 5000
                self.industrial_capacity += value * 100

    # ---------------------------------------------------------------------
    # Национальные духи
    # ---------------------------------------------------------------------
    def add_spirit(self, spirit: Dict):
        self.spirits.append(spirit)
        self._apply_spirit_effects(spirit)

    def _apply_spirit_effects(self, spirit: Dict):
        for effect, value in spirit.get('effects', {}).items():
            if effect == 'stability':
                self.stability += value
            elif effect == 'political_power_gain':
                self.political_power += value

    # ---------------------------------------------------------------------
    # Сериализация
    # ---------------------------------------------------------------------
    def to_dict(self) -> dict:
        return {
            'name': self.name,
            'code': self.code,
            'ideology': self.ideology,
            'leader': self.leader,
            'capital_id': self.capital_id,
            'provinces_count': len(self.provinces),
            'stability': self.stability,
            'war_support': self.war_support,
            'political_power': self.political_power,
            'money': self.money,
            'manpower': self.manpower,
            'allies': self.allies,
            'enemies': self.enemies,
            'completed_focuses': list(self.completed_focuses),
            'is_major': self.is_major,
        }

    def __repr__(self) -> str:
        return (f"Country({self.name}, {self.leader}, "
                f"{len(self.provinces)} пров., стаб={self.stability:.0f})")


# =============================================================================
# ПРЕДУСТАНОВЛЕННЫЕ СТРАНЫ HoH I
# =============================================================================
def create_hoh_countries(provinces: List) -> Dict[str, Country]:
    """
    Создаёт 5 ключевых стран HoH I из списка провинций.
    Лор: ноябрь 2026, распад РНР.
    """
    countries = {}

    # Группируем провинции по стране-владельцу
    by_country: Dict[str, List] = {}
    for p in provinces:
        if p.country not in by_country:
            by_country[p.country] = []
        by_country[p.country].append(p)

    # --- НИ (Новосибирская Империя) ---
    ni_provinces = []
    for p in by_country.get('Russia', []):
        if p.name_ru in ('Новосибирская область', 'Республика Алтай',
                     'Алтайский край', 'Томская область',
                     'Кемеровская область', 'Омская область',
                     'Республика Хакасия'):  # ✅ ДОБАВЛЕНО
            ni_provinces.append(p)
    for p in by_country.get('Kazakhstan', []):
        if p.name_ru == 'Павлодарская область':
            ni_provinces.append(p)

    ni = Country(
        name="Новосибирская Империя",
        code="NI",
        ideology="monarchy",
        leader="Семён I Ермаков",
        capital_id=88,
        color=(255, 215, 0),
        provinces=ni_provinces,
    )
    ni.political_power = 150
    ni.stability = 85
    ni.research_speed = 1.2
    ni.add_spirit({
        'name': 'Технократическая монархия',
        'effects': {'stability': 5, 'political_power_gain': 0.5}
    })
    countries['NI'] = ni

    # --- РНР (Российская Народная Республика) ---
    rnr_provinces = []
    skip_names = {'Новосибирская область', 'Республика Алтай',
              'Алтайский край', 'Томская область',
              'Кемеровская область', 'Омская область',
              'Республика Хакасия',  # ✅ ДОБАВЛЕНО
              'Красноярский край', 'Якутия', 'Sakha (Yakutia)',
              'Камчатский край', 'Магаданская область',
              'Чукотский автономный округ',
              'Приморский край', 'Хабаровский край',
              'Амурская область', 'Забайкальский край',
              'Бурятия', 'Тыва', 'Иркутская область'}
    for p in by_country.get('Russia', []):
        if p.name_ru not in skip_names:
            rnr_provinces.append(p)

    rnr = Country(
        name="Российская Народная Республика",
        code="RNR",
        ideology="chaotic_demo",
        leader="Александр Кравцов",
        capital_id=229,
        color=(50, 100, 220),
        provinces=rnr_provinces,
    )
    rnr.political_power = 200
    rnr.stability = 35
    rnr.war_support = 30
    rnr.add_spirit({
        'name': 'Чем ближе крах империи, тем безумнее её законы',
        'effects': {'stability': -15, 'political_power_gain': 1.0}
    })
    countries['RNR'] = rnr

    # --- ЛНР (Литературная Народная Республика) ---
    lnr = Country(
        name="Литературная Народная Республика",
        code="LNR",
        ideology="literary_com",
        leader="Моника (Председатель)",
        capital_id=229,
        color=(220, 50, 100),
        provinces=[],  # Спящий агент — активируется событием
    )
    lnr.political_power = 50
    lnr.stability = 70
    lnr.culture_power = 100
    lnr.is_major = True
    lnr.add_spirit({
        'name': 'Литературная Революция',
        'effects': {'stability': 10, 'political_power_gain': -0.3}
    })
    countries['LNR'] = lnr

    # --- ССО (Северно-Сибирская Орда) ---
    sso_provinces = []
    for p in by_country.get('Russia', []):
        if p.name_ru in ('Якутия', 'Sakha (Yakutia)',
                         'Ненецкий автономный округ',
                         'Ямало-Ненецкий автономный округ'):
            sso_provinces.append(p)
    for p in by_country.get('Russia', []):
        if p.name_ru == 'Красноярский край':
            sso_provinces.append(p)
            break

    sso = Country(
        name="Северно-Сибирская Орда",
        code="SSO",
        ideology="tribal",
        leader="Хан Орды",
        capital_id=108,
        color=(128, 0, 128),
        provinces=sso_provinces,
    )
    sso.political_power = 80
    sso.stability = 65
    sso.is_major = False
    sso.add_spirit({
        'name': 'Суровый край',
        'effects': {'stability': 5}
    })
    countries['SSO'] = sso

    # --- ДВСДР (Дальневосточная Социал-Демократическая Республика) ---
    dvsdr_provinces = []
    for p in by_country.get('Russia', []):
        if p.name_ru in ('Камчатский край', 'Приморский край',
                         'Хабаровский край', 'Амурская область',
                         'Забайкальский край', 'Магаданская область',
                         'Чукотский автономный округ',
                         'Еврейская автономная область',
                         'Сахалинская область'):
            dvsdr_provinces.append(p)

    dvsdr = Country(
        name="Дальневосточная Социал-Демократическая Республика",
        code="DVSDR",
        ideology="social_demo",
        leader="Президент ДВСДР",
        capital_id=132,
        color=(255, 140, 0),
        provinces=dvsdr_provinces,
    )
    dvsdr.political_power = 120
    dvsdr.stability = 60
    dvsdr.is_major = False
    dvsdr.add_spirit({
        'name': 'Окно в АТР',
        'effects': {'political_power_gain': 0.5}
    })
    countries['DVSDR'] = dvsdr

    # --- Нейтралы ---
    for code, name, leader, color in [
        ('BY', 'Беларусь', 'Президент Беларуси', (50, 150, 50)),
        ('KZ', 'Казахстан', 'Президент Казахстана', (0, 180, 180)),
        ('LV', 'Латвия', 'Премьер Латвии', (200, 180, 50)),
        ('LT', 'Литва', 'Президент Литвы', (200, 150, 50)),
        ('EE', 'Эстония', 'Президент Эстонии', (100, 180, 220)),
    ]:
        c = Country(
            name=name, code=code, ideology="neutral",
            leader=leader, capital_id=0, color=color,
            provinces=by_country.get(
                {'BY': 'Belarus', 'KZ': 'Kazakhstan',
                 'LV': 'Latvia', 'LT': 'Lithuania',
                 'EE': 'Estonia'}[code], []
            ),
        )
        c.is_major = False
        c.stability = 70
        countries[code] = c

    return countries


# =============================================================================
# ДЕРЕВЬЯ ФОКУСОВ (заготовки)
# =============================================================================

LNR_FOCUS_TREE = [
    {
        'id': 'monika_rises',
        'name': 'Победа Моники',
        'desc': 'Неизвестная кандидат побеждает на выборах с огромным отрывом.',
        'x': 0, 'y': 0,
        'cost_days': 365,
        'effects': {'stability': 25, 'political_power': 150, 'culture_power': 50},
    },
    {
        'id': 'literary_revolution',
        'name': 'Литературная революция',
        'desc': 'Книга и серп! Культура становится основой идеологии.',
        'x': 0, 'y': 2,
        'prerequisites': ['monika_rises'],
        'cost_days': 180,
        'effects': {'culture_power': 100, 'stability': 10},
    },
    {
        'id': 'cultural_expansion',
        'name': 'Культурная экспансия',
        'desc': 'Литературные кружки по всему миру.',
        'x': -2, 'y': 4,
        'prerequisites': ['literary_revolution'],
        'cost_days': 200,
        'effects': {'culture_power': 150, 'relations_RNR': 20},
    },
    {
        'id': 'just_monika',
        'name': 'Партийная цензура',
        'desc': 'Все остальные партии маргинализированы. Есть только Моника и ЛКРНР.',
        'x': 2, 'y': 4,
        'prerequisites': ['literary_revolution'],
        'cost_days': 250,
        'effects': {'stability': 20, 'political_power': -50, 'culture_power': 200},
    },
]

RNR_FOCUS_TREE = [
    {
        'id': 'emergency_measures',
        'name': 'Чрезвычайное положение',
        'desc': 'Попытка удержать страну железной рукой.',
        'x': 0, 'y': 0,
        'cost_days': 60,
        'effects': {'stability': 10, 'political_power': -30},
    },
    {
        'id': 'print_rubles',
        'name': 'Печатать рубли без остановки',
        'desc': 'Гиперинфляция уничтожит экономику, но мы протянем ещё месяц.',
        'x': -2, 'y': 2,
        'prerequisites': ['emergency_measures'],
        'cost_days': 30,
        'effects': {'money': 500, 'stability': -15},
    },
    {
        'id': 'sell_kurils',
        'name': 'Продать Курилы Японии',
        'desc': 'Унизительно, но даст временную передышку.',
        'x': 2, 'y': 2,
        'prerequisites': ['emergency_measures'],
        'cost_days': 90,
        'effects': {'money': 1000, 'relations_JP': 30, 'stability': -20},
    },
    {
        'id': 'release_sfo',
        'name': 'Отпустить СФО',
        'desc': 'Признать неизбежность. Сохранить хотя бы европейскую часть.',
        'x': 0, 'y': 4,
        'prerequisites': ['emergency_measures'],
        'cost_days': 120,
        'effects': {'stability': -25, 'political_power': -100},
    },
]

SSO_FOCUS_TREE = [
    {
        'id': 'turko_mongol_revival',
        'name': 'Тюрко-монгольское возрождение',
        'desc': 'Возвращение к корням. Орда объединяется.',
        'x': 0, 'y': 0,
        'cost_days': 120,
        'effects': {'stability': 15, 'culture_power': 30},
    },
    {
        'id': 'resource_development',
        'name': 'Разработка ресурсов',
        'desc': 'Алмазы, золото, редкоземельные металлы Якутии.',
        'x': -2, 'y': 2,
        'prerequisites': ['turko_mongol_revival'],
        'cost_days': 150,
        'effects': {'money': 2000, 'industrial_capacity': 50},
    },
    {
        'id': 'china_alliance',
        'name': 'Союз с Китаем',
        'desc': 'Пекин предлагает протекторат в обмен на ресурсы.',
        'x': 2, 'y': 2,
        'prerequisites': ['turko_mongol_revival'],
        'cost_days': 180,
        'effects': {'relations_CN': 50, 'money': 1000, 'stability': -10},
    },
]

DVSDR_FOCUS_TREE = [
    {
        'id': 'atr_orientation',
        'name': 'Ориентация на АТР',
        'desc': 'Дальний Восток смотрит на восток, а не на запад.',
        'x': 0, 'y': 0,
        'cost_days': 100,
        'effects': {'relations_JP': 20, 'relations_KR': 20, 'money': 500},
    },
    {
        'id': 'social_dem_reform',
        'name': 'Социал-демократические реформы',
        'desc': 'Строим общество скандинавского типа на краю земли.',
        'x': -2, 'y': 2,
        'prerequisites': ['atr_orientation'],
        'cost_days': 150,
        'effects': {'stability': 20, 'political_power': 50},
    },
    {
        'id': 'pacific_fleet',
        'name': 'Тихоокеанский флот',
        'desc': 'Владивосток становится главной военно-морской базой.',
        'x': 2, 'y': 2,
        'prerequisites': ['atr_orientation'],
        'cost_days': 180,
        'effects': {'war_support': 15, 'manpower': 20000},
    },
]


# =============================================================================
# ТЕСТОВЫЙ ЗАПУСК
# =============================================================================
if __name__ == "__main__":
    print("=" * 60)
    print("Тест country.py")
    print("=" * 60)
    # Для теста передаём пустой список — функция не упадёт
    countries = create_hoh_countries([])
    print(f"\n🏳️ Создано {len(countries)} стран:")
    for code, c in countries.items():
        print(f"   {c}")
    print("\n✅ Тест завершён!")