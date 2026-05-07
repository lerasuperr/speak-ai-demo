from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.utils.keyboard import InlineKeyboardBuilder

from app.bot.database.default import DEFAULT_LEVEL, DEFAULT_SPEED, DEFAULT_VOICE, CHECK
from app.bot.keyboards.const import *

def _with_check(options, selected: str | None, default_selected: str | None):
    sel = (selected if selected is not None else default_selected)
    out = []
    for key, label in options:
        base = label.replace(CHECK, "").rstrip()
        if sel is None:
            out.append((key, base))
        else:
            out.append((key, f"{base}{CHECK}" if key == sel else base))
    return out

def _cb_nav(target: str) -> str:
    return f"go_back:{target}"
        
def _add_nav(kb: InlineKeyboardBuilder, *, root: bool) -> None:
    if root:
        kb.row(InlineKeyboardButton(text=TXT_BACK_TO_DIALOG, callback_data=_cb_nav("close")))
    else:
        kb.row(InlineKeyboardButton(text=TXT_BACK,  callback_data=_cb_nav("settings_root")),
               InlineKeyboardButton(text=TXT_CLOSE, callback_data=_cb_nav("close")))

class KB:
    @staticmethod
    async def settings(*, root: bool) -> InlineKeyboardMarkup:
        kb = InlineKeyboardBuilder()
        for key, text in SETTINGS_BUTTONS:
            kb.add(InlineKeyboardButton(text=text, callback_data=f"settings_{key}"))
        kb.adjust(1)
        _add_nav(kb, root=root)
        return kb.as_markup()

    @staticmethod
    async def level(selected: str | None = None) -> InlineKeyboardMarkup:
        kb = InlineKeyboardBuilder()
        for key, text in _with_check(LEVEL_BUTTONS, selected, DEFAULT_LEVEL):
            kb.add(InlineKeyboardButton(text=text, callback_data=f"level_{key}"))
        kb.adjust(1)
        _add_nav(kb, root=False)
        return kb.as_markup()

    @staticmethod
    async def speed(selected: str | None = None) -> InlineKeyboardMarkup:
        kb = InlineKeyboardBuilder()
        for key, text in _with_check(SPEED_BUTTONS, selected, DEFAULT_SPEED):
            kb.add(InlineKeyboardButton(text=text, callback_data=f"speed_{key}"))
        kb.adjust(1)
        _add_nav(kb, root=False)
        return kb.as_markup()

    @staticmethod
    async def voice(selected: str | None = None) -> InlineKeyboardMarkup:
        kb = InlineKeyboardBuilder()
        for key, text in _with_check(VOICE_BUTTONS, selected, DEFAULT_VOICE):
            kb.add(InlineKeyboardButton(text=text, callback_data=f"voice_{key}"))
        kb.adjust(2)
        _add_nav(kb, root=False)
        return kb.as_markup()

    @staticmethod
    async def communication(greeting: bool| None = None) -> InlineKeyboardMarkup:
        kb = InlineKeyboardBuilder()
        for key, text in COMMUNICATION_BUTTONS:
            kb.add(InlineKeyboardButton(text=text, callback_data=key))
        kb.adjust(1)
        if not greeting:
            _add_nav(kb, root=False)
        return kb.as_markup()
    
    @staticmethod
    async def end_dialog(two_buttons: bool = False) -> InlineKeyboardMarkup:
        kb = InlineKeyboardBuilder()
        kb.button(text="💌 Продолжить разговор", callback_data="end:continue")
        if two_buttons: 
            kb.button(text="🕗 Вернуться позже", callback_data="end:later")
        kb.adjust(1)
        return kb.as_markup()
    
    @staticmethod
    async def topics_root() -> InlineKeyboardMarkup:
        kb = InlineKeyboardBuilder()
        for sec_key, sec_label in TOPIC_BUTTONS:
            kb.add(InlineKeyboardButton(
                text=sec_label,
                callback_data=f"topics_section:{sec_key}"
            ))
        kb.adjust(1)
        kb.row(InlineKeyboardButton(text=TXT_BACK, callback_data="start:topics"))
        return kb.as_markup()
    
    @staticmethod
    async def topics_section(section: str, selected: str | None = None) -> InlineKeyboardMarkup:
        kb = InlineKeyboardBuilder()
        for key, text in _with_check(TOPIC_ITEMS[section], selected, default_selected=None):
            kb.add(InlineKeyboardButton(text=text,
                                        callback_data=f"topic_{key}:{section}"))
        kb.adjust(1)
        kb.row(InlineKeyboardButton(text=TXT_BACK,  callback_data=_cb_nav("topics_root")))
        return kb.as_markup()

    @staticmethod
    async def price() -> InlineKeyboardMarkup:
        kb = InlineKeyboardBuilder()
        kb.add(InlineKeyboardButton(text="Оформить подписку", callback_data="price"))
        return kb.adjust(1).as_markup()
    
    @staticmethod
    async def cancel_subscription() -> InlineKeyboardMarkup:
        kb = InlineKeyboardBuilder()
        kb.add(InlineKeyboardButton(text="Отменить подписку", callback_data="autopay:cancel"))
        return kb.adjust(1).as_markup()
    
    @staticmethod
    async def cancel_subscription_confirm() -> InlineKeyboardMarkup:
        kb = InlineKeyboardBuilder()
        kb.add(InlineKeyboardButton(text="Да, отменить", callback_data="autopay:confirm"))
        kb.add(InlineKeyboardButton(text="Отмена", callback_data="autopay:back"))
        return kb.adjust(1).as_markup()

    @staticmethod
    async def plan() -> InlineKeyboardMarkup:
        kb = InlineKeyboardBuilder()
        for key, text in PAY_BUTTONS:
            kb.add(InlineKeyboardButton(text=text, callback_data=f"plan:{key}"))
        return kb.adjust(1).as_markup()
    
    @staticmethod
    async def payment(payment_url) -> InlineKeyboardMarkup:
        kb = InlineKeyboardBuilder()
        kb.add(InlineKeyboardButton(text="Оплатить", url=payment_url))
        return kb.adjust(1).as_markup()
    
    @staticmethod
    async def mock_payment() -> InlineKeyboardMarkup:
        kb = InlineKeyboardBuilder()
        kb.add(InlineKeyboardButton(text="Оплатить", callback_data="mock_pay"))
        return kb.adjust(1).as_markup()
    
    @staticmethod
    async def explanation_show(mid: int) -> InlineKeyboardMarkup:
        kb = InlineKeyboardBuilder()
        kb.add(InlineKeyboardButton(text="💡 Объяснить",
                                    callback_data=f"explanation_show:{mid}"))
        return kb.adjust(1).as_markup()

    @staticmethod
    async def explanation_hide(mid: int) -> InlineKeyboardMarkup:
        kb = InlineKeyboardBuilder()
        kb.add(InlineKeyboardButton(text="Скрыть",
                                    callback_data=f"explanation_hide:{mid}"))
        return kb.adjust(1).as_markup()

    @staticmethod
    async def for_voice(voice_msg_id: int) -> InlineKeyboardMarkup:
        kb = InlineKeyboardBuilder()
        kb.add(InlineKeyboardButton(text="Показать текст",   callback_data=f"show_text:{voice_msg_id}"))
        return kb.as_markup()

    @staticmethod
    async def for_text(original_shown: bool, voice_msg_id: int) -> InlineKeyboardMarkup:
        kb = InlineKeyboardBuilder()
        if original_shown:
            kb.row(InlineKeyboardButton(text="Перевод", callback_data=f"show_trans:{voice_msg_id}"),
                   InlineKeyboardButton(text="Скрыть",  callback_data=f"hide:{voice_msg_id}"))
        else:
            kb.row(InlineKeyboardButton(text="Показать оригинал", callback_data=f"show_text:{voice_msg_id}"),
                   InlineKeyboardButton(text="Скрыть",            callback_data=f"hide:{voice_msg_id}"))
        return kb.as_markup()

kb = KB()