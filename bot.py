#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Telegram бот для игры Codenames на футбольную тематику
"""

import telebot
from telebot import types
import random
import json
from typing import Dict, List, Set
import logging

# Импорт конфигурации
try:
    from config import BOT_TOKEN, WEB_APP_URL, FOOTBALL_WORDS, LOG_LEVEL, LOG_FORMAT, MESSAGES
except ImportError:
    print("⚠️ Файл config.py не найден!")
    print("Создайте файл config.py на основе config.py.example")
    exit(1)

# Проверка наличия токена
if BOT_TOKEN == "YOUR_BOT_TOKEN_HERE":
    print("⚠️ ОШИБКА: Вы не указали BOT_TOKEN в config.py!")
    print("Получите токен у @BotFather и укажите его в config.py")
    exit(1)

if WEB_APP_URL == "https://your-domain.com/web_app.html":
    print("⚠️ ПРЕДУПРЕЖДЕНИЕ: Вы не указали WEB_APP_URL в config.py!")
    print("Разместите web_app.html на хостинге и укажите URL в config.py")
    print("Бот запустится, но команда /play не будет работать.")

# Настройка логирования
logging.basicConfig(
    level=getattr(logging, LOG_LEVEL),
    format=LOG_FORMAT
)
logger = logging.getLogger(__name__)

bot = telebot.TeleBot(BOT_TOKEN)

# Хранилище игр
games: Dict[int, dict] = {}

class Game:
    """Класс для управления игрой Codenames"""
    
    def __init__(self, chat_id: int):
        self.chat_id = chat_id
        self.words = random.sample(FOOTBALL_WORDS, 25)
        self.grid = self.generate_grid()
        self.red_team: Set[int] = set()
        self.blue_team: Set[int] = set()
        self.red_spymaster: int = None
        self.blue_spymaster: int = None
        self.current_turn = "RED"  # RED или BLUE
        self.revealed: Set[int] = set()  # индексы открытых карт
        self.game_over = False
        self.winner = None
        self.clue = None  # текущая подсказка
        self.clue_count = 0  # количество слов для подсказки
        self.guesses_left = 0  # оставшееся количество попыток
        
    def generate_grid(self) -> List[str]:
        """Генерирует сетку с типами карт"""
        # 9 карт первой команды, 8 второй, 7 нейтральных, 1 ассасин
        grid_types = ["RED"] * 9 + ["BLUE"] * 8 + ["NEUTRAL"] * 7 + ["ASSASSIN"]
        random.shuffle(grid_types)
        return grid_types
    
    def add_player(self, user_id: int, team: str):
        """Добавляет игрока в команду"""
        if team == "RED":
            self.red_team.add(user_id)
            if user_id in self.blue_team:
                self.blue_team.remove(user_id)
        else:
            self.blue_team.add(user_id)
            if user_id in self.red_team:
                self.red_team.remove(user_id)
    
    def set_spymaster(self, user_id: int, team: str):
        """Назначает шпиона-водителя"""
        if team == "RED":
            self.red_spymaster = user_id
        else:
            self.blue_spymaster = user_id
    
    def is_spymaster(self, user_id: int) -> bool:
        """Проверяет, является ли пользователь шпионом"""
        return user_id == self.red_spymaster or user_id == self.blue_spymaster
    
    def get_player_team(self, user_id: int) -> str:
        """Возвращает команду игрока"""
        if user_id in self.red_team or user_id == self.red_spymaster:
            return "RED"
        elif user_id in self.blue_team or user_id == self.blue_spymaster:
            return "BLUE"
        return None
    
    def give_clue(self, user_id: int, clue: str, count: int) -> bool:
        """Шпион дает подсказку"""
        team = self.get_player_team(user_id)
        if team != self.current_turn:
            return False
        if not self.is_spymaster(user_id):
            return False
        
        self.clue = clue
        self.clue_count = count
        self.guesses_left = count + 1  # можно угадать на 1 больше
        return True
    
    def make_guess(self, user_id: int, card_index: int) -> dict:
        """Игрок делает угадывание"""
        if card_index in self.revealed:
            return {"success": False, "message": "Карта уже открыта"}
        
        team = self.get_player_team(user_id)
        if team != self.current_turn:
            return {"success": False, "message": "Не ваша очередь"}
        
        if self.is_spymaster(user_id):
            return {"success": False, "message": "Шпион не может угадывать"}
        
        if self.guesses_left <= 0:
            return {"success": False, "message": "Попытки закончились"}
        
        self.revealed.add(card_index)
        card_type = self.grid[card_index]
        
        result = {
            "success": True,
            "card_type": card_type,
            "word": self.words[card_index]
        }
        
        # Проверка на ассасина
        if card_type == "ASSASSIN":
            self.game_over = True
            self.winner = "BLUE" if team == "RED" else "RED"
            result["game_over"] = True
            result["winner"] = self.winner
            return result
        
        # Проверка правильности угадывания
        if card_type == team:
            self.guesses_left -= 1
            result["correct"] = True
            # Проверка на победу
            if self.check_win(team):
                self.game_over = True
                self.winner = team
                result["game_over"] = True
                result["winner"] = self.winner
        else:
            result["correct"] = False
            self.switch_turn()
        
        return result
    
    def check_win(self, team: str) -> bool:
        """Проверяет, выиграла ли команда"""
        team_cards = [i for i, card_type in enumerate(self.grid) if card_type == team]
        return all(i in self.revealed for i in team_cards)
    
    def switch_turn(self):
        """Переключает ход"""
        self.current_turn = "BLUE" if self.current_turn == "RED" else "RED"
        self.guesses_left = 0
        self.clue = None
        self.clue_count = 0
    
    def end_turn(self, user_id: int) -> bool:
        """Завершает ход игрока"""
        team = self.get_player_team(user_id)
        if team != self.current_turn:
            return False
        if self.is_spymaster(user_id):
            return False
        
        self.switch_turn()
        return True
    
    def get_game_state(self, user_id: int) -> dict:
        """Возвращает состояние игры для пользователя"""
        is_spymaster = self.is_spymaster(user_id)
        team = self.get_player_team(user_id)
        
        cards = []
        for i in range(25):
            card = {
                "index": i,
                "word": self.words[i],
                "revealed": i in self.revealed
            }
            
            if i in self.revealed or is_spymaster:
                card["type"] = self.grid[i]
            else:
                card["type"] = "HIDDEN"
            
            cards.append(card)
        
        return {
            "chat_id": self.chat_id,
            "cards": cards,
            "current_turn": self.current_turn,
            "player_team": team,
            "is_spymaster": is_spymaster,
            "clue": self.clue,
            "clue_count": self.clue_count,
            "guesses_left": self.guesses_left,
            "game_over": self.game_over,
            "winner": self.winner,
            "red_score": len([i for i in self.revealed if self.grid[i] == "RED"]),
            "blue_score": len([i for i in self.revealed if self.grid[i] == "BLUE"]),
            "red_total": 9,
            "blue_total": 8
        }


@bot.message_handler(commands=['start', 'help'])
def send_welcome(message):
    """Приветственное сообщение"""
    bot.reply_to(message, MESSAGES['welcome'], parse_mode='Markdown')


@bot.message_handler(commands=['rules'])
def send_rules(message):
    """Отправка правил игры"""
    rules_text = """
⚽ *Правила игры Футбольные Codenames*

*Цель игры:*
Первой открыть все карты своей команды.

*Команды и роли:*
• Две команды: 🔴 Красная и 🔵 Синяя
• В каждой команде есть Шпион-водитель и Агенты
• Шпион знает, какие слова принадлежат его команде

*Игровое поле:*
• 25 карт с футбольными терминами
• 9 карт красной команды
• 8 карт синей команды
• 7 нейтральных карт
• 1 карта-ассасин ☠️

*Ход игры:*
1. Шпион дает подсказку: одно слово + число
   Например: "СТАДИОН 3"
2. Агенты обсуждают и выбирают карты
3. Если карта своя - ход продолжается
4. Если нейтральная - ход переходит сопернику
5. Если карта соперника - ход переходит и соперник получает очко
6. Если ассасин ☠️ - команда проигрывает!

*Победа:*
Первая команда, открывшая все свои карты, побеждает!

*Подсказки:*
• Только одно слово
• Нельзя использовать слова с поля
• Нельзя использовать части слов с поля
"""
    bot.reply_to(message, rules_text, parse_mode='Markdown')


@bot.message_handler(commands=['newgame'])
def new_game(message):
    """Создание новой игры"""
    chat_id = message.chat.id
    
    if chat_id in games and not games[chat_id].game_over:
        bot.reply_to(message, "⚠️ Игра уже идет! Используйте /endgame чтобы завершить её.")
        return
    
    games[chat_id] = Game(chat_id)
    
    markup = types.InlineKeyboardMarkup(row_width=2)
    markup.add(
        types.InlineKeyboardButton("🔴 Красная команда", callback_data="join_red"),
        types.InlineKeyboardButton("🔵 Синяя команда", callback_data="join_blue")
    )
    
    bot.reply_to(
        message,
        "⚽ *Новая игра создана!*\n\n"
        "Игроки, выберите свою команду:\n"
        "🔴 Красная команда\n"
        "🔵 Синяя команда\n\n"
        "После выбора команд, назначьте шпионов:\n"
        "/spymaster_red - стать шпионом красных\n"
        "/spymaster_blue - стать шпионом синих\n\n"
        "Когда все готовы, используйте /play",
        parse_mode='Markdown',
        reply_markup=markup
    )


@bot.message_handler(commands=['join_red'])
def join_red(message):
    """Присоединение к красной команде"""
    chat_id = message.chat.id
    user_id = message.from_user.id
    
    if chat_id not in games:
        bot.reply_to(message, "⚠️ Нет активной игры. Создайте новую: /newgame")
        return
    
    games[chat_id].add_player(user_id, "RED")
    username = message.from_user.first_name or "Игрок"
    bot.reply_to(message, f"🔴 {username} присоединился к красной команде!")


@bot.message_handler(commands=['join_blue'])
def join_blue(message):
    """Присоединение к синей команде"""
    chat_id = message.chat.id
    user_id = message.from_user.id
    
    if chat_id not in games:
        bot.reply_to(message, "⚠️ Нет активной игры. Создайте новую: /newgame")
        return
    
    games[chat_id].add_player(user_id, "BLUE")
    username = message.from_user.first_name or "Игрок"
    bot.reply_to(message, f"🔵 {username} присоединился к синей команде!")


@bot.message_handler(commands=['spymaster_red'])
def spymaster_red(message):
    """Назначение шпиона красной команды"""
    chat_id = message.chat.id
    user_id = message.from_user.id
    
    if chat_id not in games:
        bot.reply_to(message, "⚠️ Нет активной игры. Создайте новую: /newgame")
        return
    
    games[chat_id].set_spymaster(user_id, "RED")
    games[chat_id].add_player(user_id, "RED")
    username = message.from_user.first_name or "Игрок"
    bot.reply_to(message, f"🔴🕵️ {username} стал шпионом красной команды!")


@bot.message_handler(commands=['spymaster_blue'])
def spymaster_blue(message):
    """Назначение шпиона синей команды"""
    chat_id = message.chat.id
    user_id = message.from_user.id
    
    if chat_id not in games:
        bot.reply_to(message, "⚠️ Нет активной игры. Создайте новую: /newgame")
        return
    
    games[chat_id].set_spymaster(user_id, "BLUE")
    games[chat_id].add_player(user_id, "BLUE")
    username = message.from_user.first_name or "Игрок"
    bot.reply_to(message, f"🔵🕵️ {username} стал шпионом синей команды!")


@bot.message_handler(commands=['play'])
def play_game(message):
    """Открыть игровое поле"""
    chat_id = message.chat.id
    user_id = message.from_user.id
    
    if chat_id not in games:
        bot.reply_to(message, "⚠️ Нет активной игры. Создайте новую: /newgame")
        return
    
    game = games[chat_id]
    
    if game.get_player_team(user_id) is None:
        bot.reply_to(message, "⚠️ Сначала присоединитесь к команде!")
        return
    
    # Создаем Web App кнопку
    markup = types.ReplyKeyboardMarkup(resize_keyboard=True)
    web_app = types.WebAppInfo(url=WEB_APP_URL + f"?chat_id={chat_id}&user_id={user_id}")
    button = types.KeyboardButton(text="⚽ Открыть игровое поле", web_app=web_app)
    markup.add(button)
    
    bot.send_message(
        chat_id,
        "⚽ Нажмите кнопку ниже, чтобы открыть игровое поле:",
        reply_markup=markup
    )


@bot.message_handler(commands=['status'])
def game_status(message):
    """Статус текущей игры"""
    chat_id = message.chat.id
    
    if chat_id not in games:
        bot.reply_to(message, "⚠️ Нет активной игры. Создайте новую: /newgame")
        return
    
    game = games[chat_id]
    
    status_text = f"""
⚽ *Статус игры*

🔴 Красная команда: {len(game.red_team)} игроков
   Шпион: {'назначен' if game.red_spymaster else 'не назначен'}
   Открыто карт: {len([i for i in game.revealed if game.grid[i] == 'RED'])}/9

🔵 Синяя команда: {len(game.blue_team)} игроков
   Шпион: {'назначен' if game.blue_spymaster else 'не назначен'}
   Открыто карт: {len([i for i in game.revealed if game.grid[i] == 'BLUE'])}/8

Текущий ход: {'🔴 Красные' if game.current_turn == 'RED' else '🔵 Синие'}
"""
    
    if game.clue:
        status_text += f"\nТекущая подсказка: *{game.clue} {game.clue_count}*"
    
    if game.game_over:
        winner_emoji = "🔴" if game.winner == "RED" else "🔵"
        status_text += f"\n\n🏆 Победа: {winner_emoji} {game.winner}"
    
    bot.reply_to(message, status_text, parse_mode='Markdown')


@bot.message_handler(commands=['endgame'])
def end_game(message):
    """Завершение игры"""
    chat_id = message.chat.id
    
    if chat_id in games:
        del games[chat_id]
        bot.reply_to(message, "✅ Игра завершена. Создайте новую: /newgame")
    else:
        bot.reply_to(message, "⚠️ Нет активной игры.")


@bot.callback_query_handler(func=lambda call: True)
def callback_handler(call):
    """Обработчик inline кнопок"""
    chat_id = call.message.chat.id
    user_id = call.from_user.id
    
    if call.data == "join_red":
        if chat_id in games:
            games[chat_id].add_player(user_id, "RED")
            username = call.from_user.first_name or "Игрок"
            bot.answer_callback_query(call.id, f"🔴 {username} в красной команде!")
    
    elif call.data == "join_blue":
        if chat_id in games:
            games[chat_id].add_player(user_id, "BLUE")
            username = call.from_user.first_name or "Игрок"
            bot.answer_callback_query(call.id, f"🔵 {username} в синей команде!")


# API для веб-приложения
@bot.message_handler(content_types=['web_app_data'])
def handle_web_app_data(message):
    """Обработка данных от веб-приложения"""
    try:
        data = json.loads(message.web_app_data.data)
        action = data.get('action')
        chat_id = data.get('chat_id')
        user_id = message.from_user.id
        
        if chat_id not in games:
            bot.send_message(chat_id, "⚠️ Игра не найдена.")
            return
        
        game = games[chat_id]
        
        if action == 'get_state':
            # Отправка состояния игры
            state = game.get_game_state(user_id)
            bot.send_message(chat_id, json.dumps(state))
        
        elif action == 'give_clue':
            clue = data.get('clue')
            count = data.get('count')
            
            if game.give_clue(user_id, clue, count):
                username = message.from_user.first_name or "Шпион"
                team_emoji = "🔴" if game.current_turn == "RED" else "🔵"
                bot.send_message(
                    chat_id,
                    f"{team_emoji} Подсказка от {username}: *{clue} {count}*",
                    parse_mode='Markdown'
                )
            else:
                bot.send_message(chat_id, "⚠️ Вы не можете дать подсказку сейчас.")
        
        elif action == 'make_guess':
            card_index = data.get('card_index')
            result = game.make_guess(user_id, card_index)
            
            if result['success']:
                username = message.from_user.first_name or "Игрок"
                word = result['word']
                card_type = result['card_type']
                
                if card_type == 'ASSASSIN':
                    bot.send_message(
                        chat_id,
                        f"💀 {username} открыл АССАСИНА! Игра окончена!\n"
                        f"🏆 Победа: {'🔴 Красных' if result['winner'] == 'RED' else '🔵 Синих'}"
                    )
                elif result.get('game_over'):
                    bot.send_message(
                        chat_id,
                        f"✅ {username} открыл карту: *{word}*\n"
                        f"🏆 Победа: {'🔴 Красных' if result['winner'] == 'RED' else '🔵 Синих'}!",
                        parse_mode='Markdown'
                    )
                elif result.get('correct'):
                    bot.send_message(
                        chat_id,
                        f"✅ {username} угадал карту своей команды: *{word}*",
                        parse_mode='Markdown'
                    )
                else:
                    card_emoji = {"RED": "🔴", "BLUE": "🔵", "NEUTRAL": "⚪"}.get(card_type, "❓")
                    bot.send_message(
                        chat_id,
                        f"❌ {username} открыл {card_emoji} карту: *{word}*\nХод переходит!",
                        parse_mode='Markdown'
                    )
        
        elif action == 'end_turn':
            if game.end_turn(user_id):
                team_emoji = "🔴" if game.current_turn == "RED" else "🔵"
                bot.send_message(
                    chat_id,
                    f"Ход завершен. Ходят {team_emoji} {'Красные' if game.current_turn == 'RED' else 'Синие'}"
                )
    
    except Exception as e:
        logger.error(f"Error handling web app data: {e}")
        bot.send_message(message.chat.id, f"⚠️ Ошибка: {str(e)}")


if __name__ == '__main__':
    logger.info("Bot started...")
    bot.infinity_polling()
