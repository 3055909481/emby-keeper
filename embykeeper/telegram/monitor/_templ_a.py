import asyncio
from datetime import datetime, timedelta
import json
import random
import re
import string
from typing import List, Optional, Union
from loguru import logger
from pydantic import BaseModel, ValidationError
from pyrogram.types import Message

from . import Monitor
from ..embyboss import EmbybossRegister
from ..link import Link
from ..register_state import create_task as register_create_task
from ..register_state import update_task as register_update_task

__ignore__ = True


class TemplateAMonitorConfig(BaseModel):
    name: str = None
    chat_name: Optional[Union[str, int]] = None  # 监控的群聊名称
    chat_allow_outgoing: bool = False  # 是否支持自己发言触发
    chat_user: Union[str, List[str]] = []  # 仅被列表中用户的发言触发 (支持 username / userid)
    chat_keyword: Union[str, List[str]] = []  # 仅当消息含有列表中的关键词时触发, 支持 regex
    chat_except_keyword: Union[str, List[str]] = []  # 消息含有列表中的关键词时不触发, 支持 regex
    chat_probability: float = 1.0  # 发信概率 (0最低, 1最高)
    chat_delay: int = 0  # 发信延迟 (s)
    chat_follow_user: int = 0  # 需要等待 N 个用户发送 {chat_reply} 方可回复
    chat_reply: Optional[str] = None  # 回复的内容, 可以为恒定字符串或函数或异步函数
    allow_edit: bool = False  # 编辑消息内容后也触发
    trigger_interval: float = 2  # 每次触发的最低时间间隔
    trigger_sim: int = 1  # 同时触发的最大并行数
    trigger_max_time: float = 120  # 触发后处理的最长时间
    allow_caption: bool = True  # 是否允许带照片的消息
    allow_text: bool = True  # 是否允许不带照片的消息
    send: bool = True  # 是否发送通知
    send_immediately: bool = True  # 是否发送即时日志, 不等待每日推送时间
    try_register_bot: Optional[str] = (
        None  # 尝试注册的机器人名称 (需为: https://github.com/berry8838/Sakura_embyboss)
    )
    llm_register: Optional[bool] = None  # 用 LLM 从公告解析 bot/开注时间, 动态抢注 (格式不固定的资讯频道)
    register_username: Optional[str] = None  # 抢注用户名, 留空则用 unique_name/自动生成
    register_password: Optional[str] = None  # 抢注密码, 留空则随机生成
    register_lead_seconds: Optional[int] = None  # 定时抢注提前秒数, 默认 30
    register_duration: Optional[int] = None  # 单个 bot 抢注轮询持续秒数, 默认 600


class TemplateAMonitor(Monitor):
    init_first = True
    additional_auth = ["prime"]
    notify_create_name = True

    async def init(self):
        try:
            self.t_config = TemplateAMonitorConfig.model_validate(self.config)
        except ValidationError as e:
            self.log.warning(f"初始化失败: 监控器自定义模板 A 的配置错误:\n{e}")
            return False
        self.name = self.t_config.name or "自定义"
        self.chat_name = self.t_config.chat_name
        self.chat_allow_outgoing = self.t_config.chat_allow_outgoing
        self.chat_user = self.t_config.chat_user
        self.chat_keyword = self.t_config.chat_keyword
        self.chat_except_keyword = self.t_config.chat_except_keyword
        self.chat_probability = self.t_config.chat_probability
        self.chat_delay = self.t_config.chat_delay
        self.chat_follow_user = self.t_config.chat_follow_user
        self.chat_reply = self.t_config.chat_reply
        self.allow_edit = self.t_config.allow_edit
        self.trigger_interval = self.t_config.trigger_interval
        self.trigger_sim = self.t_config.trigger_sim
        self.trigger_max_time = self.t_config.trigger_max_time
        self.allow_caption = self.t_config.allow_caption
        self.allow_text = self.t_config.allow_text
        self.llm_register = bool(self.t_config.llm_register)
        self.register_username = self.t_config.register_username
        self.register_password = self.t_config.register_password
        lead = self.t_config.register_lead_seconds
        duration = self.t_config.register_duration
        self.register_lead_seconds = 30 if lead is None else max(0, lead)
        self.register_duration = 600 if duration is None else max(1, duration)
        self._register_tasks = {}  # bot -> asyncio.Task, 防止同一 bot 重复抢注
        if (not self.chat_keyword) and (not self.chat_user) and (not self.chat_name):
            self.log.warning(f"初始化失败: 没有定义任何监控项, 请参考教程进行配置.")
            return False
        self.log = logger.bind(scheme="telemonitor", name=self.name, username=self.client.me.full_name)
        return True

    async def start(self):
        # 监控器停止/重载时一并取消仍在轮询的抢注任务, 避免遗留任务持有已关闭的 client.
        try:
            return await super().start()
        finally:
            for task in list(self._register_tasks.values()):
                if not task.done():
                    task.cancel()
            self._register_tasks.clear()

    async def on_trigger(self, message: Message, key, reply):
        # 先发通知
        content = message.text or message.caption
        if self.t_config.send and content:
            if message.from_user:
                msg = f'监控器收到来自 "{message.from_user.full_name}" 的关键消息: {content}'
            else:
                msg = f"监控器收到关键消息: {content}"
            (self.log.bind(msg=True) if self.t_config.send_immediately else self.log.bind(log=True)).info(msg)

        # LLM 动态解析公告 -> 抢注 (格式不固定的资讯频道)
        if self.llm_register and content:
            handled = await self._llm_dispatch(content)
            if handled:
                return

        # 传统: 静态配置 bot 抢注
        if self.t_config.try_register_bot:
            bot = self._normalize_bot(self.t_config.try_register_bot) or self.t_config.try_register_bot
            username = self.unique_name or self.client.me.username or f"user_{self.client.me.id}"
            random_code = "".join(random.choices(string.ascii_letters + string.digits, k=4))
            task_id = register_create_task(
                bot=bot,
                username=username,
                account=getattr(self.client, "phone_number", "") or "",
                source="static",
                reason="监控关键词触发",
                status="running",
                duration=None,
            )
            try:
                ok = await EmbybossRegister(self.client, self.log, self.unique_name, random_code).run(bot)
            except Exception as e:
                register_update_task(task_id, status="failed", message=f"{e.__class__.__name__}: {e}")
                self.log.warning(f"静态抢注 @{bot} 异常: {e.__class__.__name__}: {e}")
            else:
                if ok:
                    register_update_task(task_id, status="success", message="注册成功")
                    self.log.bind(log=True).info(f"监控器成功注册机器人 {self.t_config.try_register_bot}.")
                else:
                    register_update_task(
                        task_id, status="failed", message="单次注册未成功 (未开注/无席位/已注册)"
                    )
        elif reply and not self.llm_register:
            await self.client.send_message(message.chat.id, reply)
            self.log.info(f"已向 {message.chat.username or message.chat.full_name} 发送: {reply}.")

    async def _llm_dispatch(self, content: str) -> bool:
        """LLM 解析公告 -> 立即抢 + 定时抢. 返回是否成功分派 (失败则回退到静态分支)."""
        data = await self._parse_notice(content)
        if not data:
            return False
        bot = self._normalize_bot(data.get("bot") or data.get("bot_username"))
        if not bot:
            self.log.info("LLM 未解析出有效 bot 用户名, 跳过抢注.")
            return False

        is_open = bool(data.get("is_open") or data.get("open_now") or data.get("open"))
        open_at = self._parse_open_at(data.get("open_at") or data.get("open_time"))
        now = datetime.now()
        scheduled = False

        # 立即抢: 公告明确已开放, 或解析到的时间点已到/已过.
        # 未识别到任何时间且公告未说已开放时不要盲抢, 避免白跑一个完整轮询周期.
        if is_open or (open_at is not None and open_at <= now):
            self.log.bind(msg=True).info(f"公告解析: @{bot} 疑似已开放, 立即开始抢注.")
            await self._start_register_task(bot, 0, "公告显示已开放", source="llm")
            scheduled = True

        # 定时抢: 解析到未来时间点, 提前 lead 秒启动轮询
        if open_at and open_at > now:
            delay = max(0, (open_at - now).total_seconds() - self.register_lead_seconds)
            self.log.bind(msg=True).info(
                f"公告解析: @{bot} 计划 {open_at:%Y-%m-%d %H:%M} 开注, 提前 {self.register_lead_seconds} 秒抢注."
            )
            await self._start_register_task(bot, delay, f"定时 {open_at:%Y-%m-%d %H:%M}", source="llm")
            scheduled = True

        if not scheduled:
            self.log.info(f"公告解析: @{bot} 未识别到开注时机, 跳过.")
        return scheduled

    async def _parse_notice(self, content: str):
        """调用 LLM 把非结构化公告解析成 {bot, open_at, is_open, slots}."""
        prompt = (
            "你在监控 Emby 公益服的资讯频道。请从下面的公告文本中抽取抢注所需信息, 只输出 JSON, 不要任何解释.\n"
            '字段: {"bot": "机器人用户名(不带@)", "open_at": "开注时间 YYYY-MM-DD HH:MM, 无法确定为 null", '
            '"is_open": true/false (公告是否表示现在/已经开放注册), "slots": 名额数字或null}\n'
            '若公告只是教程/闲聊/与开注无关, 输出 {"bot": null}.\n\n'
            f"公告文本:\n{content[:2000]}"
        )
        answer, by = await Link(self.client).gpt(prompt)
        if not answer:
            self.log.info(f"LLM 解析公告失败 ({by}), 跳过抢注.")
            return None
        self.log.debug(f"LLM 解析公告 ({by}): {str(answer)[:200]}")
        cleaned = re.sub(r"^```(?:json)?\s*|\s*```$", "", str(answer).strip())
        try:
            data = json.loads(cleaned)
        except (json.JSONDecodeError, TypeError):
            m = re.search(r"\{[\s\S]*\}", cleaned)
            if not m:
                self.log.warning(f"LLM 返回无法解析: {str(answer)[:120]}")
                return None
            try:
                data = json.loads(m.group(0))
            except json.JSONDecodeError:
                self.log.warning(f"LLM 返回无法解析: {str(answer)[:120]}")
                return None
        return data if isinstance(data, dict) else None

    @staticmethod
    def _normalize_bot(raw) -> Optional[str]:
        """提取干净的 bot 用户名 (去掉 @ / t.me 链接)."""
        if not raw:
            return None
        s = str(raw).strip()
        s = re.sub(r"^https?://t\.me/", "", s, flags=re.I).strip("/")
        m = re.search(r"([A-Za-z0-9_]{5,32})", s)
        return m.group(1) if m else None

    @staticmethod
    def _parse_open_at(raw):
        """解析 LLM 给的绝对时间 (北京时间) 为 naive datetime."""
        if not raw:
            return None
        s = str(raw).strip()
        for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M", "%Y/%m/%d %H:%M", "%Y-%m-%dT%H:%M:%S"):
            try:
                return datetime.strptime(s[:19], fmt)
            except ValueError:
                continue
        return None

    async def _start_register_task(
        self, bot: str, delay_seconds: float = 0, reason: str = "", source: str = "static"
    ):
        """启动/复用一个 bot 的抢注轮询任务 (复用 EmbybossRegister.run_continuous)."""
        if bot in self._register_tasks and not self._register_tasks[bot].done():
            self.log.info(f"机器人 @{bot} 的抢注任务已在运行, 跳过重复启动.")
            return
        username = (
            self.register_username
            or getattr(self, "unique_name", None)
            or (self.client.me.username or f"user_{self.client.me.id}")
        )
        password = self.register_password or "".join(
            random.choices(string.ascii_letters + string.digits, k=8)
        )
        task_id = register_create_task(
            bot=bot,
            username=username,
            account=getattr(self.client, "phone_number", "") or "",
            source=source,
            reason=reason,
            status="scheduled" if delay_seconds > 0 else "running",
            duration=self.register_duration,
            delay_seconds=delay_seconds,
        )

        async def runner():
            try:
                if delay_seconds > 0:
                    self.log.info(f"机器人 @{bot} 抢注将在 {delay_seconds:.0f} 秒后开始 ({reason}).")
                    await asyncio.sleep(delay_seconds)
                    register_update_task(
                        task_id,
                        status="running",
                        started_at=datetime.now().astimezone().isoformat(),
                    )
                self.log.bind(msg=True).info(
                    f"开始抢注 @{bot} (用户名 {username}, 持续 {self.register_duration} 秒)."
                )
                register = EmbybossRegister(self.client, self.log, username, password)
                ok = await asyncio.wait_for(
                    register.run_continuous(bot, interval_seconds=1), timeout=self.register_duration
                )
                if ok:
                    register_update_task(task_id, status="success", message="注册成功")
                    self.log.bind(msg=True, log=True).info(f"抢注 @{bot} 成功!")
                else:
                    register_update_task(task_id, status="failed", message="时段内未开放或无席位")
                    self.log.info(f"抢注 @{bot} 未成功 (时段内未开放或无席位).")
            except asyncio.TimeoutError:
                register_update_task(
                    task_id, status="timeout", message=f"达到持续时间上限 ({self.register_duration} 秒)"
                )
                self.log.info(f"抢注 @{bot} 达到持续时间上限, 停止轮询.")
            except asyncio.CancelledError:
                register_update_task(task_id, status="cancelled", message="监控停止，抢注任务被取消")
                raise
            except Exception as e:
                register_update_task(task_id, status="failed", message=f"{e.__class__.__name__}: {e}")
                self.log.warning(f"抢注 @{bot} 异常: {e.__class__.__name__}: {e}")

        task = asyncio.create_task(runner())
        self._register_tasks[bot] = task

        def _cleanup(t, b=bot):
            if self._register_tasks.get(b) is t:
                self._register_tasks.pop(b, None)

        task.add_done_callback(_cleanup)

    def get_unique_name(self):
        # llm_register 模式同样需要唯一用户名: 名额有限, 用户名重复会注册失败.
        if not (self.t_config.try_register_bot or self.llm_register):
            return None
        unique_name = self.config.get("unique_name", None)
        if unique_name:
            self.log.info(f'根据您的设置, 当监控到开注时, 该站点将以用户名 "{unique_name}" 注册.')
            if not re.search(r"^\w+$", unique_name):
                self.log.warning(f"用户名含有除 a-z, A-Z, 0-9, 以及下划线之外的字符, 可能导致注册失败.")
            return unique_name
        else:
            return Monitor.unique_cache[self.client.me]


def use(**kw):
    return type("TemplatedClass", (TemplateAMonitor,), kw)
