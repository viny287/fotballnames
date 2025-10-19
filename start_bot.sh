#!/bin/bash
# Скрипт для запуска бота

echo "🤖 Запуск Telegram бота Футбольные Codenames..."
echo ""

# Проверка наличия Python
if ! command -v python3 &> /dev/null; then
    echo "❌ Python 3 не найден. Установите Python 3.7 или выше."
    exit 1
fi

# Проверка наличия pip
if ! command -v pip3 &> /dev/null; then
    echo "❌ pip не найден. Установите pip."
    exit 1
fi

# Установка зависимостей
echo "📦 Проверка зависимостей..."
pip3 install -r requirements.txt

# Проверка конфигурации
if grep -q "YOUR_BOT_TOKEN_HERE" config.py; then
    echo ""
    echo "⚠️  ВНИМАНИЕ! Вы не настроили config.py"
    echo ""
    echo "Откройте файл config.py и укажите:"
    echo "1. BOT_TOKEN - токен от @BotFather"
    echo "2. WEB_APP_URL - URL вашего веб-приложения"
    echo ""
    read -p "Хотите открыть config.py сейчас? (y/n) " -n 1 -r
    echo
    if [[ $REPLY =~ ^[Yy]$ ]]; then
        ${EDITOR:-nano} config.py
    else
        exit 1
    fi
fi

# Запуск бота
echo ""
echo "✅ Запуск бота..."
echo "💡 Для остановки нажмите Ctrl+C"
echo ""
python3 bot.py
