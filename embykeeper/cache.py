import atexit
import json
import os
import threading
from typing import Any, List

from loguru import logger

from .utils import CachedFuncProxy
from .config import config


class Cache:
    # 写盘节流间隔: 连续 set 合并为最多每 0.8 秒一次后台写盘 (不阻塞调用方)
    _FLUSH_DELAY = 0.8

    def __init__(self):
        self._mongo_client = None
        self._lock = threading.RLock()
        self._dirty = False
        self._flush_timer = None
        if hasattr(config, "mongodb") and config.mongodb:
            try:
                from pymongo import MongoClient

                self._mongo_client = MongoClient(config.mongodb)
                self._db = self._mongo_client.embykeeper
                self._collection = self._db.cache
            except ImportError:
                logger.warning("没有安装 pymongo 包, 将使用 JSON 存储缓存.")
                self._setup_json_cache()
        else:
            self._setup_json_cache()

    def _setup_json_cache(self):
        self._cache_file = config.basedir / "cache.json"
        self._data = {}
        if self._cache_file.exists():
            try:
                with open(self._cache_file, "r", encoding="utf-8") as f:
                    self._data = json.load(f)
            except json.JSONDecodeError:
                logger.warning("缓存文件损坏, 将使用全新缓存.")
        atexit.register(self.flush)

    def _schedule_flush(self):
        """标记脏数据并安排一次延后的后台写盘 (调用方需持有 self._lock)."""
        self._dirty = True
        if self._flush_timer is None:
            timer = threading.Timer(self._FLUSH_DELAY, self.flush)
            timer.daemon = True
            self._flush_timer = timer
            timer.start()

    def flush(self):
        """把内存快照序列化为字符串后原子写入磁盘 (I/O 不持锁, 不阻塞业务线程)."""
        if self._mongo_client:
            return
        with self._lock:
            self._flush_timer = None
            if not self._dirty:
                return
            self._dirty = False
            try:
                payload = json.dumps(self._data, ensure_ascii=False)
            except Exception as e:
                self._dirty = True
                logger.warning(f"序列化缓存失败: {e}")
                return
        try:
            tmp_path = self._cache_file.with_name(self._cache_file.name + ".tmp")
            with open(tmp_path, "w", encoding="utf-8") as f:
                f.write(payload)
            os.replace(tmp_path, self._cache_file)
        except Exception as e:
            with self._lock:
                self._dirty = True
            logger.warning(f"写入缓存文件失败: {e}")
        with self._lock:
            # 写盘期间又有新变更时, 继续安排下一次落盘
            if self._dirty and self._flush_timer is None:
                self._schedule_flush()

    def get(self, key: str, default: Any = None) -> Any:
        if self._mongo_client:
            result = self._collection.find_one({"_id": key})
            return result["value"] if result else default
        with self._lock:
            value = self._data
            try:
                for part in key.split("."):
                    value = value.get(part, {})
                return default if value == {} else value
            except (AttributeError, TypeError):
                return default

    def set(self, key: str, value: Any) -> None:
        if self._mongo_client:
            self._collection.update_one({"_id": key}, {"$set": {"value": value}}, upsert=True)
            return
        with self._lock:
            parts = key.split(".")
            current = self._data
            for part in parts[:-1]:
                current = current.setdefault(part, {})
            current[parts[-1]] = value
            self._schedule_flush()

    def delete(self, key: str) -> None:
        if self._mongo_client:
            self._collection.delete_one({"_id": key})
            return
        with self._lock:
            parts = key.split(".")
            current = self._data
            path = []

            # 遍历路径, 检查每一层
            for part in parts[:-1]:
                if not isinstance(current, dict) or part not in current:
                    return
                current = current[part]
                path.append((part, current))

            # 检查并删除最后一个键
            if isinstance(current, dict) and parts[-1] in current:
                del current[parts[-1]]

                # 清理空字典
                for part, parent in reversed(path):
                    if isinstance(parent, dict) and part in parent and not parent[part]:
                        del parent[part]
                    else:
                        break
                self._schedule_flush()

    def find_by_prefix(self, prefix: str) -> List[str]:
        if self._mongo_client:
            return [
                doc["_id"] for doc in self._collection.find({"_id": {"$regex": f"^{prefix}"}}, {"_id": 1})
            ]
        with self._lock:

            def get_keys_with_prefix(d, current_path="", keys=None):
                if keys is None:
                    keys = []
                for k, v in d.items():
                    path = f"{current_path}.{k}" if current_path else k
                    if isinstance(v, dict):
                        get_keys_with_prefix(v, path, keys)
                    else:
                        if path.startswith(prefix):
                            keys.append(path)
                return keys

            return get_keys_with_prefix(self._data)

    def delete_by_prefix(self, prefix: str) -> None:
        keys = self.find_by_prefix(prefix)
        for key in keys:
            self.delete(key)

    def delete_many(self, keys: List[str]) -> None:
        """批量删除多个键的缓存

        Args:
            keys: 要删除的键列表
        """
        if self._mongo_client:
            self._collection.delete_many({"_id": {"$in": keys}})
            return
        with self._lock:
            # 批量删除所有键, 只写入一次文件
            changed = False
            for key in keys:
                parts = key.split(".")
                current = self._data
                path = []

                # 遍历路径, 检查每一层
                for part in parts[:-1]:
                    if not isinstance(current, dict) or part not in current:
                        break
                    current = current[part]
                    path.append((part, current))

                # 检查并删除最后一个键
                if isinstance(current, dict) and parts[-1] in current:
                    del current[parts[-1]]
                    changed = True

                    # 清理空字典
                    for part, parent in reversed(path):
                        if isinstance(parent, dict) and part in parent and not parent[part]:
                            del parent[part]
                        else:
                            break

            # 只在有改动时写入一次文件
            if changed:
                self._schedule_flush()


cache: Cache = CachedFuncProxy(lambda: Cache())
