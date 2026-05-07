SHEET_NAME = "Отчет"

WORKSHEET_REPORT = "Отчет"
HEADERS_REPORT = [
    "ID пользователя",
    "Никнейм",
    "Дата запуска бота",
    "Количество голосовых сообщений",
    "Количество текстовых сообщений",
    "Количество сообщений бота",
    "Вход",
    "Выход",
    "Общее количество потраченных токенов",
]

KEY_TO_HEADER_REPORT = {
    "user_id": "ID пользователя",
    "username": "Никнейм",
    "start_date": "Дата запуска бота",
    "voice_messages": "Количество голосовых сообщений",
    "text_messages": "Количество текстовых сообщений",
    "bot_messages": "Количество сообщений бота",
    "prompt_tokens": "Вход",
    "completion_tokens": "Выход",
    "total_tokens": "Общее количество потраченных токенов",
}

WORKSHEET_PAID = "Платные пользователи"

HEADERS_PAID = [
    "ID пользователя",
    "Никнейм",
    "Дата запуска бота",
    "Дата покупки подписки",
    "Cумма",
    "Способ оплаты",
]

KEY_TO_HEADER_PAID = {
    "user_id": "ID пользователя",
    "username": "Никнейм",
    "start_date": "Дата запуска бота",
    "subscription_date": "Дата покупки подписки",
    "purchase_amount": "Cумма",
    "payment_method": "Способ оплаты",
}

WORKSHEET_ADS = "Реклама"

AUX_HEADERS_ADS = ["Ссылка", "ID пользователя"]

AUX_KEY_TO_HEADER_ADS = {
    "link": "Ссылка",
    "tg_id": "ID пользователя",
}

RES_HEADERS_ADS = ["Ссылка", "Количество переходов"]

RES_KEY_TO_HEADER_ADS = {
    "link": "Ссылка",
    "count": "Количество переходов",
}

AUX_START_COL_ADS = 1  # A
RES_START_COL_ADS = 5  # E