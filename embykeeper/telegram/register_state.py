"""抢注任务运行状态与执行结果记录 (供面板「抢注与监控」页展示).

活跃任务保存在进程内存, 每次状态变更同步写入 cache (``register.history``),
进程重启后仍能查看最近结果; 上一次进程未结束的残留记录会标记为 interrupted.
"""

from __future__ import annotations

import time
import uuid
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional

from embykeeper.cache import cache

HISTORY_KEY = "register.history"
HISTORY_LIMIT = 50
TERMINAL_STATUSES = {"success", "failed", "timeout", "cancelled"}

_active: Dict[str, Dict[str, Any]] = {}
_history: Optional[List[Dict[str, Any]]] = None


def _now() -> str:
    return datetime.now().astimezone().isoformat()


def mask_phone(phone: str) -> str:
    value = str(phone or "").strip()
    if "*" in value:  # 已掩码过, 不再二次掩码
        return value
    if len(value) <= 8:
        return value
    return f"{value[:4]}******{value[-4:]}"


def _load_history() -> List[Dict[str, Any]]:
    global _history
    if _history is None:
        raw = cache.get(HISTORY_KEY, []) or []
        _history = [dict(item) for item in raw if isinstance(item, dict)] if isinstance(raw, list) else []
        for item in _history:
            if item.get("status") not in TERMINAL_STATUSES:
                item["status"] = "interrupted"
                item["message"] = item.get("message") or "进程重启，任务中断"
    return _history


def _persist(record: Dict[str, Any]) -> None:
    history = _load_history()
    for index, item in enumerate(history):
        if item.get("id") == record.get("id"):
            history[index] = dict(record)
            break
    else:
        history.insert(0, dict(record))
    del history[HISTORY_LIMIT:]
    try:
        cache.set(HISTORY_KEY, history)
    except Exception:
        pass


def create_task(
    *,
    bot: str,
    username: str,
    account: str = "",
    source: str = "static",
    reason: str = "",
    status: str = "running",
    duration: Optional[int] = None,
    delay_seconds: float = 0,
) -> str:
    """登记一条新的抢注任务, 返回任务 ID."""
    task_id = f"{int(time.time() * 1000)}-{uuid.uuid4().hex[:6]}"
    now = datetime.now().astimezone()
    record: Dict[str, Any] = {
        "id": task_id,
        "bot": bot,
        "username": username,
        "account": mask_phone(account),
        "source": source,
        "reason": reason,
        "status": status,
        "duration": duration,
        "created_at": now.isoformat(),
        "scheduled_at": (
            (now + timedelta(seconds=delay_seconds)).isoformat()
            if delay_seconds and delay_seconds > 0
            else None
        ),
        "started_at": None if status != "running" else now.isoformat(),
        "finished_at": None,
        "message": "",
    }
    _active[task_id] = record
    _persist(record)
    return task_id


def update_task(task_id: str, **fields: Any) -> None:
    """更新抢注任务状态; 进入终态后自动填写完成时间并移出活跃列表."""
    record = _active.get(task_id)
    if record is None:
        for item in _load_history():
            if item.get("id") == task_id:
                record = item
                break
    if record is None:
        return
    record.update(fields)
    if record.get("status") in TERMINAL_STATUSES:
        if not record.get("finished_at"):
            record["finished_at"] = _now()
        _active.pop(task_id, None)
    _persist(record)


def list_tasks() -> Dict[str, List[Dict[str, Any]]]:
    """返回 ``{"active": [...], "history": [...]}``, 均按创建时间倒序."""
    finished = [
        dict(item)
        for item in _load_history()
        if item.get("status") in TERMINAL_STATUSES or item.get("status") == "interrupted"
    ]
    finished.sort(key=lambda item: str(item.get("created_at") or ""), reverse=True)
    active = [dict(item) for item in _active.values()]
    active.sort(key=lambda item: str(item.get("created_at") or ""), reverse=True)
    return {"active": active, "history": finished}
