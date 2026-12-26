"""
game_state.py — Состояние игры HoH I + таймлайн распада РНР
Добавлено: режим наблюдателя, выбор страны, ивент за 0.5 года до выборов
"""
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Set


# =============================================================================
# ТАЙМЛАЙН КЛЮЧЕВЫХ СОБЫТИЙ
# =============================================================================
TIMELINE = [
    {
        'date': datetime(2026, 11, 1),
        'id': 'game_start',
        'title': 'Начало кризиса РНР',
        'desc': 'Рубль падает до исторических минимумов. Анархия проникает в каждый уголок страны.',
    },
    {
        'date': datetime(2026, 12, 1),
        'id': 'dvsdr_secedes',
        'title': 'Откол ДВСДР',
        'desc': 'Дальневосточная Социал-Демократическая Республика объявляет независимость. Столица — Петропавловск-Камчатский.',
    },
    {
        'date': datetime(2027, 1, 15),
        'id': 'sso_secedes',
        'title': 'Откол ССО',
        'desc': 'Северно-Сибирская Орда занимает Якутию и весь Красноярский край. Столица — Якутск.',
    },
    {
        'date': datetime(2027, 11, 10),
        'id': 'duma_elections',
        'title': 'Выборы в ГосДуму РНР',
        'desc': 'Моника побеждает с огромным отрывом. Партия "Огурец" — на 5-м месте. "Пенсионеры РНР" снова не прошли барьер.',
    },
    {
        'date': datetime(2027, 11, 24),
        'id': 'ni_proclaimed',
        'title': 'Провозглашение НИ',
        'desc': 'Глава СФО Семён объявляет о создании Новосибирской Империи. Новосибирская область, Алтай, Томская, Кемеровская, Омская области и Павлодар (Казахстан) присоединяются к НИ.',
    },
    {
        'date': datetime(2030, 5, 1),  # ✅ За 0.5 года до президентских выборов
        'id': 'choose_country',
        'title': 'Выбор стороны',
        'desc': 'Президентские выборы приближаются. Моника набирает 69% поддержки. Пора выбрать, за кого вы будете играть в этой истории.',
        'type': 'country_selection',  # ✅ Специальный тип ивента
    },
    {
        'date': datetime(2030, 11, 1),
        'id': 'presidential_elections',
        'title': 'Президентские выборы',
        'desc': 'Моника побеждает с 69% голосов. Кандидат от "Огурца" — 20%, от "Груши" — 9%.',
    },
    {
        'date': datetime(2030, 12, 1),
        'id': 'rnr_to_lnr',
        'title': 'Трансформация РНР в ЛНР',
        'desc': 'РНР официально становится Литературной Народной Республикой. Моника — Председатель.',
    },
]


# =============================================================================
# КЛАСС СОСТОЯНИЯ ИГРЫ
# =============================================================================
class GameState:
    """Состояние игры HoH I"""

    def __init__(self):
        # === ВРЕМЯ ===
        self.current_date: datetime = datetime(2026, 11, 1)
        self.turn: int = 0
        self.days_per_turn: int = 30

        # === ИГРОК ===
        self.player_country: str = 'NI'
        self.player_country_chosen: bool = False  # ✅ Выбрана ли страна
        self.observer_mode: bool = True  # ✅ Режим наблюдателя до выбора

        # === РЕСУРСЫ ===
        self.stability: float = 75.0
        self.political_power: float = 100.0
        self.war_support: float = 50.0
        self.money: float = 5000.0

        # === СКОРОСТЬ ИГРЫ ===
        self.game_speed: int = 1

        # === ФЛАГИ И ТЕРРИТОРИИ ===
        # НИ претендует на Хакасию, но контролирует её не автоматически:
        # khakassia_owner меняется только по событиям (например, обмен Кравцова).
        self.flags: Set[str] = {'ni_claims_khakassia'}
        self.khakassia_owner: str = 'LNR'

        # === ФОКУСЫ ===
        self.completed_focuses: set = set()
        self.current_focus: Optional[str] = None
        self.focus_progress: float = 0.0

        # === ИВЕНТЫ ===
        self.triggered_events: List[str] = []
        self.pending_events: List[Dict] = []
        self.active_event: Optional[Dict] = None

        # === МАППИНГ ПРОВИНЦИЯ → ВЛАДЕЛЕЦ ===
        self._province_map: Dict[int, str] = {}

    def set_province_map(self, province_map: Dict[int, str]) -> None:
        self._province_map = province_map

    def select_country(self, country_code: str) -> None:
        """Игрок выбирает страну"""
        self.player_country = country_code
        self.player_country_chosen = True
        self.observer_mode = False
        print(f"🎮 Игрок выбрал: {country_code}")

    def advance_turn(self, days: Optional[int] = None) -> None:
        """Продвинуть время на N дней"""
        if days is None:
            days = self.days_per_turn

        self.current_date += timedelta(days=days)
        self.turn += 1

        # Пассивный прирост ПП (только если страна выбрана)
        if not self.observer_mode:
            self.political_power += 1.5 * (days / 30)

        # Проверяем таймлайн
        self._check_timeline()

    def _check_timeline(self) -> None:
        """Проверяет, не наступило ли время для события"""
        for event in TIMELINE:
            if event['id'] not in self.triggered_events:
                if self.current_date >= event['date']:
                    self._trigger_event(event)

    def _trigger_event(self, event: Dict) -> None:
        """Активирует событие"""
        self.triggered_events.append(event['id'])
        self.pending_events.append(event)
        print(f"📅 [{self.current_date.strftime('%d.%m.%Y')}] {event['title']}")

    def get_next_event(self) -> Optional[Dict]:
        """Берёт следующий ивент из очереди"""
        if self.pending_events:
            self.active_event = self.pending_events.pop(0)
            return self.active_event
        return None

    def close_event(self) -> None:
        """Закрывает текущий ивент"""
        self.active_event = None

    def get_date_string(self) -> str:
        """Форматированная дата"""
        months_ru = [
            'января', 'февраля', 'марта', 'апреля', 'мая', 'июня',
            'июля', 'августа', 'сентября', 'октября', 'ноября', 'декабря'
        ]
        return f"{self.current_date.day} {months_ru[self.current_date.month - 1]} {self.current_date.year}"

    def get_owner_tag(self, province) -> str:
        """Возвращает тег страны-владельца провинции на текущую дату"""
        prov_id = province.id
        if prov_id is None:
            base_tag: str = 'RNR'
        else:
            base_tag = self._province_map.get(int(prov_id), 'RNR')

        name_ru = province.name_ru

        # Хакасия — спорная территория: фактически под контролем РНР/ЛНР,
        # НИ имеет претензию. Контроль переходит к НИ только после сделки
        # (khakassia_owner == 'NI') или при флаге khakassia_peacefully_acquired.
        if name_ru in ('Хакасия', 'Республика Хакасия'):
            if (self.khakassia_owner == 'NI'
                    or 'khakassia_peacefully_acquired' in self.flags):
                return 'NI'
            return 'LNR' if self.current_date >= datetime(2030, 12, 1) else 'RNR'

        # ДВСДР: откалывается 1 декабря 2026
        dvsdr_names = {
            'Камчатский край', 'Приморский край', 'Хабаровский край',
            'Амурская область', 'Забайкальский край', 'Магаданская область',
            'Чукотский автономный округ', 'Еврейская автономная область',
            'Сахалинская область', 'Бурятия', 'Тыва', 'Иркутская область',
        }
        if name_ru in dvsdr_names:
            return 'DVSDR' if self.current_date >= datetime(2026, 12, 1) else 'RNR'

        # ССО: откалывается 15 января 2027
        sso_names = {
            'Якутия', 'Sakha (Yakutia)', 'Ненецкий автономный округ',
            'Ямало-Ненецкий автономный округ', 'Красноярский край',
        }
        if name_ru in sso_names:
            return 'SSO' if self.current_date >= datetime(2027, 1, 15) else 'RNR'

        # НИ: провозглашается 24 ноября 2027
        # (Хакасия сюда не входит — она спорная, см. отдельную ветку выше)
        ni_names = {
            'Новосибирская область', 'Республика Алтай', 'Алтайский край',
            'Томская область', 'Кемеровская область', 'Омская область',
            'Павлодарская область',
        }
        if name_ru in ni_names:
            return 'NI' if self.current_date >= datetime(2027, 11, 24) else 'RNR'

        # ЛНР: трансформация РНР 1 декабря 2030
        if base_tag == 'RNR':
            return 'LNR' if self.current_date >= datetime(2030, 12, 1) else 'RNR'

        return base_tag

    def get_owner_name(self, province) -> str:
        """Название страны-владельца для UI"""
        tag = self.get_owner_tag(province)
        names = {
            'NI': 'Новосибирская Империя',
            'LNR': 'Литературная Народная Республика',
            'RNR': 'Российская Народная Республика',
            'SSO': 'Северно-Сибирская Орда',
            'DVSDR': 'Дальневосточная СДР',
            'BY': 'Беларусь',
            'KZ': 'Казахстан',
            'LV': 'Латвия',
            'LT': 'Литва',
            'EE': 'Эстония',
        }
        return names.get(tag, 'Нейтральная территория')