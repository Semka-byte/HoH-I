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
        # Претензия НИ на Хакасию (флаг ni_claims_khakassia) появляется
        # только после ивента event_ni_proclamation (24.11.2027).
        # khakassia_owner меняется только по событиям (например, обмен Кравцова).
        self.flags: Set[str] = set()
        self.khakassia_owner: str = 'LNR'

        # === ФОКУСЫ ===
        self.completed_focuses: set = set()
        self.current_focus: Optional[str] = None
        self.focus_progress: float = 0.0

        # === ИВЕНТЫ ===
        # triggered_events — журнал ивентов, когда-либо поставленных в очередь.
        # shown_events — единый набор показанных/поставленных в очередь id:
        # используется EventSystem, main.py и очередью для защиты от повторов.
        self.triggered_events: List[str] = []
        self.shown_events: Set[str] = set()
        self.pending_events: List[Dict] = []
        self.active_event: Optional[Dict] = None
        # id ивентов, только что добавленных через trigger_event(): нужны,
        # чтобы get_next_event() отличил свежий ивент от уже показанного
        # дубля (EventSystem помечает id в shown_events сразу при постановке).
        self._fresh_event_ids: Set[str] = set()

        # === МАППИНГ ПРОВИНЦИЯ → ВЛАДЕЛЕЦ ===
        self._province_map: Dict[int, str] = {}

    def set_province_map(self, province_map: Dict[int, str]) -> None:
        self._province_map = province_map

    def select_country(self, country_code: str) -> None:
        """Игрок выбирает страну и окончательно выходит из режима наблюдателя.

        observer_mode = False обязателен: иначе main.force_country_choice()
        будет повторно ставить event_country_choice после каждого хода.
        """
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

        # Сюжетные ивенты теперь ставит в очередь EventSystem.check_daily()
        # из main.py. Старый TIMELINE с теми же событиями (game_start,
        # choose_country, rnr_to_lnr и т.д.) не запускаем, иначе каждый
        # сюжетный ивент дублировался бы вторым, «таймлайнным» ивентом.
        # self._check_timeline()

    def _check_timeline(self) -> None:
        """Проверяет, не наступило ли время для события"""
        for event in TIMELINE:
            if event['id'] not in self.triggered_events:
                if self.current_date >= event['date']:
                    self._trigger_event(event)

    @staticmethod
    def _event_id(event: Optional[Dict]) -> str:
        """Возвращает нормализованный id ивента (пустую строку, если его нет)."""
        if not isinstance(event, dict):
            return ''
        raw_id = event.get('id')
        return str(raw_id).strip() if raw_id is not None else ''

    def trigger_event(self, event: Dict) -> bool:
        """Ставит ивент в очередь, если он ещё не показывался и не в очереди.

        Возвращает True, если ивент действительно добавлен в pending_events.
        """
        if not isinstance(event, dict):
            return False

        event_id = self._event_id(event)
        if event_id:
            # shown_events — единый источник правды: уже показанный ивент
            # (или уже поставленный EventSystem в shown_events) не дублируем.
            if event_id in self.shown_events:
                return False
            if (self.active_event is not None
                    and self._event_id(self.active_event) == event_id):
                return False
            if any(self._event_id(queued) == event_id
                   for queued in self.pending_events):
                return False

            if event_id not in self.triggered_events:
                self.triggered_events.append(event_id)
            self._fresh_event_ids.add(event_id)

        self.pending_events.append(event)
        return True

    def _trigger_event(self, event: Dict) -> None:
        """Совместимость со старым приватным именем trigger_event()."""
        self.trigger_event(event)

    def get_next_event(self) -> Optional[Dict]:
        """Берёт следующий валидный ивент из очереди.

        Ивенты, чей id уже есть в shown_events, пропускаются (защита от
        дублей в pending_events). Свежий ивент, только что поставленный
        trigger_event(), показывается один раз и также отмечается в shown_events.
        """
        while self.pending_events:
            event = self.pending_events.pop(0)
            event_id = self._event_id(event)

            if event_id:
                is_fresh = event_id in self._fresh_event_ids
                self._fresh_event_ids.discard(event_id)
                if event_id in self.shown_events and not is_fresh:
                    continue
                self.shown_events.add(event_id)

            self.active_event = event
            return event

        return None

    def close_event(self) -> None:
        """Закрывает текущий ивент, сохраняя отметку «показан».

        Ивент НЕ возвращается в pending_events; его id остаётся в
        shown_events, чтобы он не всплыл повторно.
        """
        event = self.active_event
        event_id = self._event_id(event)
        if event_id:
            self.shown_events.add(event_id)
            self._fresh_event_ids.discard(event_id)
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