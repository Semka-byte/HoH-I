"""
event_system.py — Система сюжетных и фокусных ивентов HoH I.

EventSystem не создаёт собственную очередь ивентов: он только наполняет
game_state.pending_events через game_state.trigger_event(event), а
game_state.get_next_event() забирает ивенты в главном цикле map_engine.py.

Даты ивентов из story_events.json местами записаны как 1926–1930,
поэтому при сравнении они нормализуются к 2026–2030 (см. _date_key).
"""
import json
import logging
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional, Set

logger = logging.getLogger(__name__)


# Соответствие action из JSON строке действия, которую возвращает handle_option
ACTION_MAP: Dict[str, str] = {
    'start_game': 'START_GAME',
    'choose_country_ni': 'CHOOSE_COUNTRY_NI',
    'choose_country_lnr': 'CHOOSE_COUNTRY_LNR',
    'choose_country_sso': 'CHOOSE_COUNTRY_SSO',
    'choose_country_dvsdr': 'CHOOSE_COUNTRY_DVSDR',
    'trade_kravtsov_for_khakassia': 'TRADE_KHAVASSIA',
    'trade_khavassia': 'TRADE_KHAVASSIA',
    'extradite_with_conditions': 'EXTRADITE_WITH_CONDITIONS',
    'delay_extradition': 'DELAY_EXTRADITION',
    'refuse_extradition': 'REFUSE_EXTRADITION',
    'imprison_kravtsov_in_ni': 'IMPRISON_KRAVTSOV',
    'imprison_kravtsov': 'IMPRISON_KRAVTSOV',
    'vassalize_lnr': 'VASSALIZE_LNR',
    'annex_lnr': 'ANNEX_LNR',
    'partition_lnr': 'PARTITION_LNR',
    'close_event': 'CLOSE_EVENT',
    # «Продолжить наблюдение» просто закрывает окно ивента
    'continue_observer': 'CLOSE_EVENT',
}


# Числовые эффекты, которые складываются с текущим значением
NUMERIC_ADD_KEYS = {
    'political_power_per_day',
    'tension',
    'prestige',
    'army_experience',
    'culture',
    'manpower',
    'core_defense',
    'military_factory',
    'civilian_factory',
    'research_slot',
    'diplomacy_slot',
    'trade',
    'money',
}

# Эффекты, которые присваиваются напрямую (без сложения)
DIRECT_SET_KEYS = {
    'encirclement_complete',
    'flank_attack',
    'center_defense',
    'tactical_positions',
    'lnr_debuff',
}


class EventSystem:
    """Загрузка и обработка story_events.json и focus_events.json."""

    def __init__(self, story_path: str, focus_path: str) -> None:
        self.story_path: str = story_path
        self.focus_path: str = focus_path

        # Зеркало показанных ивентов (для reset); основное хранилище —
        # game_state.shown_events, как требует контракт.
        self.shown_events: Set[str] = set()
        self._last_game_state: Optional[Any] = None

        self.story_data: Any = self._load_json(story_path)
        self.focus_data: Any = self._load_json(focus_path)
        self.story_events: List[Dict[str, Any]] = self._extract_events(self.story_data)
        self.focus_events: List[Dict[str, Any]] = self._extract_events(self.focus_data)

        # Хронологический порядок: при пропуске нескольких дат за один шаг
        # (advance_turn идёт по 30 дней) ивенты обрабатываются по порядку.
        self.story_events.sort(key=lambda e: self._date_key(e.get('date', '')))

        logger.info(
            "EventSystem загружен: сюжетных ивентов — %d, фокусных — %d",
            len(self.story_events),
            len(self.focus_events),
        )

    # ------------------------------------------------------------------
    # Работа с game_state (поддерживаем и объект, и dict-подобное состояние)
    # ------------------------------------------------------------------
    @staticmethod
    def _state_get(game_state, key: str, default: Any = None) -> Any:
        """Читает значение из game_state: атрибут объекта или элемент словаря."""
        if isinstance(game_state, dict):
            return game_state.get(key, default)

        sentinel = object()
        try:
            value = getattr(game_state, key, sentinel)
        except Exception:
            value = sentinel
        if value is not sentinel:
            return value

        getter = getattr(game_state, 'get', None)
        if callable(getter):
            try:
                return getter(key, default)
            except Exception:
                pass

        try:
            return game_state[key]
        except (KeyError, IndexError, TypeError, AttributeError):
            return default

    @staticmethod
    def _state_set(game_state, key: str, value: Any) -> None:
        """Записывает значение в game_state: атрибут объекта и/или элемент словаря."""
        if isinstance(game_state, dict):
            game_state[key] = value
            return

        try:
            setattr(game_state, key, value)
        except (AttributeError, TypeError):
            pass

        if hasattr(game_state, '__setitem__'):
            try:
                game_state[key] = value
            except (KeyError, IndexError, TypeError, AttributeError):
                pass

    def _add_numeric(self, game_state, key: str, value: Any) -> None:
        """Прибавляет числовое значение к полю game_state."""
        if not isinstance(value, (int, float)) or isinstance(value, bool):
            return
        current = self._state_get(game_state, key, 0)
        if not isinstance(current, (int, float)) or isinstance(current, bool):
            current = 0
        self._state_set(game_state, key, current + value)

    def _ensure_dict(self, game_state, attr_name: str) -> Dict[str, Any]:
        """Возвращает dict-поле game_state, создавая его при отсутствии."""
        mapping = self._state_get(game_state, attr_name, None)
        if isinstance(mapping, dict):
            return mapping

        if mapping is None:
            new_mapping: Dict[str, Any] = {}
        else:
            try:
                new_mapping = dict(mapping)
            except (TypeError, ValueError):
                new_mapping = {}
        self._state_set(game_state, attr_name, new_mapping)
        return new_mapping

    def _ensure_list(self, game_state, attr_name: str) -> List[Any]:
        """Возвращает list-поле game_state, создавая его при отсутствии."""
        value = self._state_get(game_state, attr_name, None)
        if isinstance(value, list):
            return value

        if value is None:
            new_list: List[Any] = []
        elif isinstance(value, str):
            new_list = [value] if value.strip() else []
        else:
            try:
                new_list = list(value)
            except TypeError:
                new_list = []
        self._state_set(game_state, attr_name, new_list)
        return new_list

    # ------------------------------------------------------------------
    # Загрузка и очистка JSON
    # ------------------------------------------------------------------
    def _load_json(self, path: str) -> Any:
        """Читает JSON в UTF-8 и рекурсивно очищает строки через _clean_dict."""
        try:
            with open(path, 'r', encoding='utf-8') as f:
                data = json.load(f)
            return self._clean_dict(data)
        except (OSError, json.JSONDecodeError) as exc:
            logger.error("Не удалось загрузить JSON %s: %s", path, exc)
            return {'events': []}

    @staticmethod
    def _extract_events(data: Any) -> List[Dict[str, Any]]:
        """Достаёт список ивентов из структуры {'events': [...]} или списка."""
        if isinstance(data, dict):
            events = data.get('events', [])
        elif isinstance(data, list):
            events = data
        else:
            events = []
        if not isinstance(events, list):
            return []
        return [event for event in events if isinstance(event, dict)]

    def _clean_dict(self, d: Any) -> Any:
        """Рекурсивно очищает от пробелов ключи, строки и элементы списков."""
        if isinstance(d, str):
            return d.strip()
        if isinstance(d, list):
            return [self._clean_dict(item) for item in d]
        if isinstance(d, tuple):
            return [self._clean_dict(item) for item in d]
        if isinstance(d, dict):
            cleaned: Dict[Any, Any] = {}
            for key, value in d.items():
                new_key = key.strip() if isinstance(key, str) else key
                cleaned[new_key] = self._clean_dict(value)
            return cleaned
        return d

    # ------------------------------------------------------------------
    # Проверка ивентов
    # ------------------------------------------------------------------
    def check_daily(self, current_date: str, game_state) -> None:
        """Проверяет сюжетные ивенты, дата которых наступила к current_date.

        Сравнение через «>»: advance_turn() шагает на 30 дней, поэтому
        дата ивента может не совпасть с текущей, а оказаться раньше неё.
        """
        self._last_game_state = game_state
        shown = self._ensure_shown_events(game_state)
        target_key = self._date_key(current_date)

        for event in self.story_events:
            event_id = event.get('id')
            if not event_id or event_id in shown:
                continue

            event_date = event.get('date')
            if event_date is None:
                continue

            # Пропускаем только ивенты из будущего; прошедшие даты не теряем.
            if self._date_key(event_date) > target_key:
                continue

            # Проверка страны-триггера
            trigger_country = event.get('trigger_country')
            if trigger_country:
                player_country = str(
                    getattr(game_state, 'player_country', '') or ''
                ).upper()
                observer_mode = getattr(game_state, 'observer_mode', False)
                # Ивент показывается только если игрок за указанной страной
                # ИЛИ в режиме наблюдателя
                if (not observer_mode
                        and player_country != str(trigger_country).upper()):
                    continue

            self._dispatch_event(event, game_state)
            shown.add(event_id)
            self.shown_events.add(event_id)
            logger.info(
                "Сюжетный ивент %s сработал по дате %s",
                event_id,
                event_date,
            )

    def check_focus_events(self, completed_focus_id: str, game_state) -> None:
        """Запускает фокусные ивенты для завершённого фокуса."""
        self._last_game_state = game_state
        shown = self._ensure_shown_events(game_state)

        if completed_focus_id is None:
            return
        focus_id = str(completed_focus_id).strip()
        if not focus_id:
            return

        for event in self.focus_events:
            event_id = event.get('id')
            if not event_id or event_id in shown:
                continue

            trig = event.get('trigger_focus')
            matched = (
                trig == focus_id
                or (isinstance(trig, list) and focus_id in trig)
            )
            if not matched:
                continue

            self._dispatch_event(event, game_state)
            shown.add(event_id)
            self.shown_events.add(event_id)
            logger.info(
                "Фокусный ивент %s сработал по фокусу %s",
                event_id,
                focus_id,
            )

    # ------------------------------------------------------------------
    # Эффекты
    # ------------------------------------------------------------------
    def apply_effects(self, event: dict, game_state) -> None:
        """Применяет эффекты ивента или готового словаря effects к game_state."""
        if not isinstance(event, dict):
            return

        # Поддерживаем оба варианта вызова: и полный ивент с ключом 'effects',
        # и уже извлечённый словарь эффектов.
        effects = event.get('effects') if isinstance(event.get('effects'), dict) else event
        if isinstance(effects, dict):
            self._apply_effect_map(effects, game_state)

    def _apply_effect_map(self, effects: Dict[str, Any], game_state) -> None:
        """Рекурсивно применяет один словарь эффектов."""
        for key, value in effects.items():
            if not isinstance(key, str):
                continue

            if key in ('flags', 'flag'):
                self._add_flags(game_state, value)
            elif key in ('transforms_country', 'transform_country'):
                if isinstance(value, str) and value:
                    self._state_set(game_state, 'country_tag', value)
            elif key == 'transfer_territory_from_LNR':
                self._add_to_collection(game_state, 'transferred_territories', value)
            elif key == 'casus_belli':
                self._add_casus_belli(game_state, value)
            elif key.startswith('casus_belli_against_'):
                if value:
                    target = key[len('casus_belli_against_'):]
                    if target:
                        casus_belli = self._ensure_dict(game_state, 'casus_belli')
                        if target == 'NI':
                            casus_belli['LNR_vs_NI'] = True
                        else:
                            casus_belli[f'LNR_vs_{target}'] = True
            elif key in ('national_spirit', 'national_spirit_added'):
                self._append_values(game_state, 'national_spirits', value)
            elif key == 'relations_all':
                # Изменяет отношения со всеми странами сразу. Ветка обязана
                # идти раньше relations_*, иначе создался бы ключ 'all'.
                if isinstance(value, (int, float)) and not isinstance(value, bool):
                    relations = self._ensure_dict(game_state, 'relations')
                    for tag in list(relations):
                        current = relations[tag]
                        if (not isinstance(current, (int, float))
                                or isinstance(current, bool)):
                            current = 0
                        relations[tag] = current + value
            elif key in ('triggers_event', 'event'):
                # Эффект фокуса запускает фокусный ивент по его id.
                target = str(value).strip()
                for ev in self.focus_events:
                    if str(ev.get('id', '')).strip() == target:
                        # В game_state метод называется _trigger_event,
                        # _dispatch_event сам выбирает доступный способ.
                        self._dispatch_event(ev, game_state)
                        break
            elif key.startswith('relations_'):
                if isinstance(value, (int, float)) and not isinstance(value, bool):
                    relation_key = key[len('relations_'):]
                    relations = self._ensure_dict(game_state, 'relations')
                    current = relations.get(relation_key, 0)
                    if not isinstance(current, (int, float)) or isinstance(current, bool):
                        current = 0
                    relations[relation_key] = current + value
            elif key == 'add_elite_divisions':
                self._add_numeric(game_state, 'elite_divisions', value)
            elif key.startswith('alliance_with_'):
                country = key[len('alliance_with_'):]
                if country:
                    self._append_values(game_state, 'alliances', country)
            elif key == 'forms_Baltic_Entente':
                if value:
                    self._add_flags(game_state, 'baltic_entente_formed')
            elif key.startswith('claims_on_'):
                region = key[len('claims_on_'):]
                if region:
                    self._append_values(game_state, 'claims', region)
            elif key == 'annexed_by_dual_monarchy':
                self._state_set(game_state, 'annexed_by_dual_monarchy', True)
            elif key == 'requires_focus_from_ni':
                # Проверяется в ui_focus_window — здесь пропускаем
                continue
            elif key in DIRECT_SET_KEYS:
                self._state_set(game_state, key, value)
            elif key == 'division_attack':
                self._add_numeric(game_state, 'division_attack', value)
            elif key in NUMERIC_ADD_KEYS:
                self._add_numeric(game_state, key, value)
            elif isinstance(value, dict):
                # Вложенные блоки эффектов по странам: {"NI": {...}, "LNR": {...}}.
                # В однопользовательском состоянии оба блока применяются к
                # единому game_state, поэтому их эффекты взаимно сокращаются
                # (например, relations_LNR: -30 в NI и relations_NI: -30 в LNR
                # учитываются в общей таблице отношений).
                self._apply_effect_map(value, game_state)
            elif isinstance(value, bool):
                # bool — это не числовой бонус (например, технические флаги)
                continue
            elif isinstance(value, (int, float)):
                self._add_numeric(game_state, key, value)
            else:
                logger.debug("Неизвестный эффект %s=%r пропущен", key, value)

    def _add_flags(self, game_state, value: Any) -> None:
        """Добавляет флаг(и) в game_state.flags (set)."""
        flags = self._state_get(game_state, 'flags', None)
        if not isinstance(flags, set):
            if flags is None:
                flags = set()
            elif isinstance(flags, str):
                flags = {flags}
            else:
                try:
                    flags = set(flags)
                except TypeError:
                    flags = set()
            self._state_set(game_state, 'flags', flags)

        items = self._collection_items(value)
        for item in items:
            if isinstance(item, str):
                item = item.strip()
                if item:
                    flags.add(item)
            elif item is not None:
                flags.add(item)

    def _append_values(self, game_state, attr_name: str, value: Any) -> None:
        """Добавляет значение(я) в list-поле game_state через append/расширение."""
        items = self._collection_items(value)
        if not items:
            return
        target = self._ensure_list(game_state, attr_name)
        for item in items:
            target.append(item)

    def _add_casus_belli(self, game_state, value: Any) -> None:
        """Добавляет casus belli в словарь game_state.casus_belli."""
        casus_belli = self._ensure_dict(game_state, 'casus_belli')
        if isinstance(value, str):
            stripped = value.strip()
            if stripped:
                casus_belli[stripped] = True
        elif isinstance(value, dict):
            for cb_key, cb_value in value.items():
                key_text = str(cb_key).strip()
                if key_text:
                    casus_belli[key_text] = bool(cb_value)
        elif isinstance(value, (list, tuple, set)):
            for item in value:
                if isinstance(item, str) and item.strip():
                    casus_belli[item.strip()] = True
        elif value is True:
            casus_belli['casus_belli'] = True

    def _add_to_collection(self, game_state, attr_name: str, value: Any) -> None:
        """Добавляет значение в коллекцию game_state (set или list)."""
        items = self._collection_items(value)
        if not items:
            return

        collection = self._state_get(game_state, attr_name, None)
        if collection is None:
            collection = set()
            self._state_set(game_state, attr_name, collection)
        elif isinstance(collection, str):
            collection = {collection} if collection.strip() else set()
            self._state_set(game_state, attr_name, collection)
        elif not isinstance(collection, (set, list)):
            try:
                collection = set(collection)
            except TypeError:
                collection = set()
            self._state_set(game_state, attr_name, collection)

        if isinstance(collection, set):
            collection.update(items)
        else:
            for item in items:
                if item not in collection:
                    collection.append(item)

    @staticmethod
    def _collection_items(value: Any) -> List[Any]:
        """Приводит значение эффекта к списку элементов коллекции."""
        if value is None or isinstance(value, bool):
            return []
        if isinstance(value, str):
            stripped = value.strip()
            return [stripped] if stripped else []
        if isinstance(value, (list, tuple, set)):
            items: List[Any] = []
            for item in value:
                if item is None or isinstance(item, bool):
                    continue
                if isinstance(item, str):
                    stripped = item.strip()
                    if stripped:
                        items.append(stripped)
                else:
                    items.append(item)
            return items
        if isinstance(value, dict):
            return [
                str(k).strip()
                for k, v in value.items()
                if v and str(k).strip()
            ]
        return [value]

    # ------------------------------------------------------------------
    # Обработка выбранного варианта
    # ------------------------------------------------------------------
    def handle_option(self, option: dict, game_state) -> str:
        """Применяет effects варианта и возвращает строковое действие."""
        if not isinstance(option, dict):
            return 'CLOSE_EVENT'

        raw_action = option.get('action', 'close_event')
        action = str(raw_action).strip().lower() if raw_action is not None else ''
        result = ACTION_MAP.get(action)
        if result is None:
            # Неизвестные/служебные варианты (grant_asylum, taunt_monika и т.п.)
            # просто закрывают окно ивента.
            logger.debug("Неизвестное действие варианта: %r — закрываем ивент", raw_action)
            result = 'CLOSE_EVENT'

        if 'effects' in option:
            self.apply_effects({'effects': option['effects']}, game_state)

        if result == 'TRADE_KHAVASSIA':
            self._state_set(game_state, 'khakassia_owner', 'NI')
            self._add_flags(game_state, 'khakassia_peacefully_acquired')
        elif result == 'DELAY_EXTRADITION':
            current_date = self._state_get(game_state, 'current_date', None)
            if current_date is None:
                current_date = datetime.now()
            self._state_set(
                game_state,
                'ultimatum_date',
                self._add_days(current_date, 14),
            )

        return result

    # ------------------------------------------------------------------
    # Вспомогательные методы
    # ------------------------------------------------------------------
    def _ensure_shown_events(self, game_state) -> Set[str]:
        """Возвращает game_state.shown_events, создавая set при отсутствии."""
        shown = self._state_get(game_state, 'shown_events', None)
        if isinstance(shown, set):
            return shown

        converted: Set[str] = set()
        if shown is not None:
            try:
                converted = set(shown)
            except TypeError:
                converted = set()
        self._state_set(game_state, 'shown_events', converted)
        if self._state_get(game_state, 'shown_events', None) is converted:
            return converted
        self.shown_events.update(converted)
        return self.shown_events

    def _dispatch_event(self, event: Dict[str, Any], game_state) -> None:
        """Передаёт ивент в штатную очередь game_state через trigger_event."""
        trigger = self._state_get(game_state, 'trigger_event', None)
        if callable(trigger):
            trigger(event)
            return

        # Совместимость с текущей версией game_state.py (там метод приватный)
        trigger = self._state_get(game_state, '_trigger_event', None)
        if callable(trigger):
            trigger(event)
            return

        # Крайний случай: объект не имеет метода — кладём в pending_events сами
        pending = self._state_get(game_state, 'pending_events', None)
        if isinstance(pending, list):
            pending.append(event)
        triggered = self._state_get(game_state, 'triggered_events', None)
        event_id = event.get('id')
        if isinstance(triggered, list) and event_id and event_id not in triggered:
            triggered.append(event_id)

    def _add_days(self, date_str: str, days: int) -> str:
        """Прибавляет days дней к дате YYYY-MM-DD через datetime + timedelta."""
        if not isinstance(date_str, str) and hasattr(date_str, 'strftime'):
            try:
                return (date_str + timedelta(days=days)).strftime('%Y-%m-%d')
            except TypeError:
                pass

        text = str(date_str).strip()
        for fmt in ('%Y-%m-%d', '%d.%m.%Y', '%Y-%m-%d %H:%M:%S'):
            try:
                dt = datetime.strptime(text, fmt)
                return (dt + timedelta(days=days)).strftime('%Y-%m-%d')
            except ValueError:
                continue
        raise ValueError(f"Неподдерживаемый формат даты: {date_str!r}")

    def _date_key(self, value: Any) -> str:
        """Нормализует дату к YYYY-MM-DD; годы 19xx трактуются как 20xx."""
        if hasattr(value, 'strftime'):
            try:
                value = value.strftime('%Y-%m-%d')
            except (AttributeError, ValueError):
                value = str(value)

        text = str(value).strip()
        for fmt in ('%Y-%m-%d', '%d.%m.%Y', '%Y/%m/%d'):
            try:
                dt = datetime.strptime(text, fmt)
            except ValueError:
                continue
            year = dt.year + 100 if dt.year < 2000 else dt.year
            return f"{year:04d}-{dt.month:02d}-{dt.day:02d}"
        return text

    def reset(self) -> None:
        """Очищает список показанных ивентов."""
        self.shown_events.clear()
        game_state = self._last_game_state
        if game_state is not None:
            shown = self._state_get(game_state, 'shown_events', None)
            if isinstance(shown, (set, list, dict)):
                shown.clear()
