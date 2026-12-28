import asyncio
import random
from pyrogram.types import Message
from pyrogram.errors import MessageIdInvalid

from ._templ_a import TemplateACheckin


class MeowCheckin(TemplateACheckin):
    name = "飞了个喵"
    bot_username = "gymeowfly_bot"

    async def message_handler(self, client, message: Message):
        text = message.caption or message.text
        # 带图成功回执会被基类 message_type() 判为验证码图片并送去 OCR,
        # 因此先按文本关键词处理, 避免成功消息被吞掉直到超时.
        if text and ("签到成功" in text or "签到日期" in text):
            await self.on_text(message, text)
            return
        if message.caption and "请先验证你不是机器人" in message.caption and message.reply_markup:
            keys = [k.text for r in message.reply_markup.inline_keyboard for k in r]
            for k in keys:
                if "我不是机器人" in k:
                    await asyncio.sleep(random.uniform(0.5, 1.5))
                    try:
                        await message.click(k)
                    except TimeoutError:
                        self.log.debug(f"点击签到按钮无响应, 可能按钮未正确处理点击回复. 一般来说不影响签到.")
                    except MessageIdInvalid:
                        pass
                    return
            else:
                self.log.warning(f"签到失败: 账户错误.")
                return await self.fail()
        else:
            return await super().message_handler(client, message)
