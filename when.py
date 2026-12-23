"""ধাপে ধাপে সময় নেওয়া: সাল → মাস → তারিখ → সময় (/schedule, /target_schedule, /post later)।"""
from calendar import monthrange
from datetime import datetime

from aiogram import F, Router
from aiogram.types import Message

from config import config

router = Router()
PRIORITY = 3
_pending: dict = {}  # uid -> {"done": কাজ, "parts": [সাল, মাস, তারিখ]}
_MONTHS = ("জানুয়ারি", "ফেব্রুয়ারি", "মার্চ", "এপ্রিল", "মে", "জুন",
           "জুলাই", "আগস্ট", "সেপ্টেম্বর", "অক্টোবর", "নভেম্বর", "ডিসেম্বর")


ASK = (
    "📅 কোন সালে পোস্ট হবে? (যেমন {year})",
    "📅 কোন মাসে? (1 থেকে 12, বা মাসের নাম)",
    "📅 কত তারিখে? (যেমন 25)",
    "⏰ কয়টায়? ২৪ ঘণ্টার হিসাবে লিখুন (যেমন 21:30)",
)


async def start(message, done, uid: int = None):
    """done("YYYY-MM-DD HH:MM") — চারটি উত্তর পাওয়া হলে চলবে।"""
    _pending[uid or message.from_user.id] = {"done": done, "parts": []}
    await message.answer(ASK[0].format(year=datetime.now(config.tz).year) + '\nবাদ দিতে "বাতিল" লিখুন।')


def _check(parts, text):
    """উত্তরটি ঠিক হলে সংখ্যা/সময় ফেরত দেয়, না হলে ValueError।"""
    today = datetime.now(config.tz).date()
    step = len(parts)
    if step == 0:
        year = int(text)
        if not today.year <= year <= today.year + 5:
            raise ValueError
        return year
    if step == 1:
        month = _MONTHS.index(text) + 1 if text in _MONTHS else int(text)
        if not 1 <= month <= 12 or (parts[0], month) < (today.year, today.month):
            raise ValueError
        return month
    if step == 2:
        day = int(text)
        if today.replace(year=parts[0], month=parts[1], day=day) < today:
            raise ValueError
        return day
    hour, minute = (int(x) for x in text.replace(".", ":").split(":"))
    when = datetime(*parts, hour, minute, tzinfo=config.tz)
    if when <= datetime.now(config.tz):
        raise ValueError
    return f"{when:%Y-%m-%d %H:%M}"


def _typing(message: Message) -> bool:
    user = message.from_user
    return bool(user and user.id in _pending and message.chat.type == "private"
                and message.text and not message.text.startswith("/"))


@router.message(_typing)
async def typed(message: Message):
    uid, text = message.from_user.id, message.text.strip()
    state = _pending[uid]
    if text == "বাতিল":
        _pending.pop(uid)
        return await message.answer("বাতিল করা হলো।")
    try:
        value = _check(state["parts"], text)
    except ValueError:
        return await message.answer("❌ ঠিক হয়নি বা সময়টা পেরিয়ে গেছে।\n"
                                    + ASK[len(state["parts"])].format(year=datetime.now(config.tz).year))
    if len(state["parts"]) == 3:
        _pending.pop(uid)
        return await state["done"](value)
    state["parts"].append(value)
    await message.answer(ASK[len(state["parts"])])
