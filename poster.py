"""/poster : Before ও After ছবি থেকে Preset-এর প্রচার-পোস্টার (শুধু অ্যাডমিন)।"""
import asyncio
import io
import time

from aiogram import Bot, Router
from aiogram.filters import Command, CommandObject
from aiogram.types import BufferedInputFile, Message
from PIL import Image, ImageDraw, ImageFont, ImageOps

import publisher
from admins import is_admin

router = Router()
PRIORITY = 3  # সাধারণ ছবি-হ্যান্ডলারের আগে
_wait: dict = {}  # uid -> {"t": সময়, "before": bytes|None}
TTL = 600
GOLD = (255, 200, 30)


def make_poster(before: bytes, after: bytes, title: str = "Lightroom Preset") -> bytes:
    if not title.isascii():  # ডিফল্ট ফন্টে বাংলা নেই, বাক্স দেখায়
        title = "Lightroom Preset"
    canvas = Image.new("RGB", (1536, 1024), (10, 10, 10))
    draw = ImageDraw.Draw(canvas)
    for x, raw in ((0, before), (772, after)):
        img = ImageOps.exif_transpose(Image.open(io.BytesIO(raw))).convert("RGB")
        canvas.paste(ImageOps.pad(img, (764, 880), color=(10, 10, 10)), (x, 0))  # ছবি কাটা হয় না
    draw.rectangle((764, 0, 771, 880), fill=GOLD)
    for x, text, bg, fg in ((30, "Before", (40, 40, 40), "white"), (802, "After", GOLD, "black")):
        draw.rounded_rectangle((x, 30, x + 170, 94), 32, fill=bg)
        draw.text((x + 85, 62), text, font=ImageFont.load_default(38), fill=fg, anchor="mm")
    draw.text((768, 952), title, font=ImageFont.load_default(72), fill=GOLD, anchor="mm")
    draw.text((768, 1003), "MAX IDEATOR  |  t.me/Max_Editor12", font=ImageFont.load_default(24),
              fill="white", anchor="mm")
    out = io.BytesIO()
    canvas.save(out, "JPEG", quality=92)
    return out.getvalue()


@router.message(Command("poster"))
async def start(message: Message, command: CommandObject):
    uid = message.from_user.id
    if not is_admin(uid) or message.chat.type != "private":
        return
    name = (command.args or "").strip()[:40]
    if name.lower() == "cancel":
        _wait.pop(uid, None)
        return await message.answer("বাতিল করা হলো।")
    _wait[uid] = {"t": time.time(), "before": None, "title": name or "Lightroom Preset"}
    await message.answer("১/২: Before ছবিটি পাঠান। (বাতিল: /poster cancel)")


def _waiting(message: Message) -> bool:
    user = message.from_user
    state = _wait.get(user.id) if user else None
    return bool(state and message.photo and message.chat.type == "private"
                and time.time() - state["t"] < TTL)


@router.message(_waiting)
async def receive(message: Message, bot: Bot):
    uid = message.from_user.id
    data = (await bot.download(message.photo[-1])).read()
    state = _wait.get(uid)
    if not state:
        return
    if state["before"] is None:
        state.update(before=data, t=time.time())
        return await message.answer("২/২: এবার After (এডিট করা) ছবিটি পাঠান।")
    _wait.pop(uid, None)
    result = await asyncio.to_thread(make_poster, state["before"], data, state["title"])
    sent = await message.answer_photo(BufferedInputFile(result, "poster.jpg"), caption="🤖 AI ক্যাপশন লিখছে...")
    await publisher.stage_poster(bot, uid, message.chat.id, sent.message_id, sent.photo[-1].file_id, state["title"])
