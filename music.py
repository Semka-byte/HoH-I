"""
music.py — Фоновая музыка HoH I (Смешарики)
Отдельный модуль, не зависит от map_engine
"""
import pygame
import os
import random


class MusicManager:
    """Управление фоновой музыкой"""
    
    def __init__(self, music_folder="assets/music", volume=0.4):
        # ВАЖНО: не вызываем pygame.init() здесь!
        # Микшер должен быть инициализирован в main.py ДО создания MusicManager
        self.music_folder = music_folder
        self.playlist = []
        self.current_index = 0
        self.playing = False
        self.volume = volume
        
        self._load_playlist()
        pygame.mixer.music.set_volume(self.volume)

    def load_playlist(self, tracks):
        """Публичный метод загрузки плейлиста из списка имён файлов"""
        self.playlist = []
        for t in tracks:
            path = os.path.join(self.music_folder, t)
            if os.path.exists(path):
                self.playlist.append(path)
            else:
                print(f"⚠️ Нет файла: {path}")
        if self.playlist:
            print(f"🎵 Плейлист: {len(self.playlist)} треков")
        else:
            print("❌ Плейлист пуст")
    
    def _load_playlist(self):
        """Загружает список треков"""
        tracks = [
            "balamut_i_obormot.mp3",          # Крош
            "kuda_ukhodit_staryy_god.mp3",    # Куда уходит Старый год?
            "marafonets.mp3",                 # Бараш
            "samaya_pervaya_melodiya.mp3",    # Самая первая мелодия (1-я серия)
            "vodnye_protsedury.mp3",          # Водные процедуры
            "zhizn_prohodit.mp3"             # Нюша
        ]
        
        for track in tracks:
            path = os.path.join(self.music_folder, track)
            if os.path.exists(path):
                self.playlist.append(path)
            else:
                print(f"⚠️ Трек не найден: {track}")
        
        if self.playlist:
            print(f"🎵 Плейлист: {len(self.playlist)} треков")
        else:
            print("❌ Плейлист пуст — игра без музыки")
    
    def play(self, shuffle=False):
        """Запускает воспроизведение"""
        if not self.playlist:
            return
        
        if shuffle:
            random.shuffle(self.playlist)
            print("🔀 Плейлист перемешан")
        
        self.current_index = 0
        self._load_and_play(self.playlist[0])
    
    def _load_and_play(self, path):
        """Загружает и играет трек"""
        try:
            pygame.mixer.music.load(path)
            pygame.mixer.music.play()
            self.playing = True
            print(f"▶️ Играет: {os.path.basename(path)}")
        except Exception as e:
            print(f"❌ Ошибка воспроизведения: {e}")
    
    def next_track(self):
        """Следующий трек"""
        if not self.playlist:
            return
        
        self.current_index = (self.current_index + 1) % len(self.playlist)
        self._load_and_play(self.playlist[self.current_index])
    
    def toggle_pause(self):
        """Пауза/возобновление"""
        if self.playing:
            pygame.mixer.music.pause()
            self.playing = False
            print("⏸️ Музыка на паузе")
        else:
            pygame.mixer.music.unpause()
            self.playing = True
            print("▶️ Музыка возобновлена")
    
    def set_volume(self, volume):
        """Громкость 0.0 - 1.0"""
        self.volume = max(0.0, min(1.0, volume))
        pygame.mixer.music.set_volume(self.volume)
    
    def update(self):
        """Вызывать каждый кадр в главном цикле"""
        if self.playing and not pygame.mixer.music.get_busy():
            self.next_track()