from datetime import datetime, timezone
from typing import Any, Dict, List, Optional
from pymongo import MongoClient, DESCENDING
from pymongo.errors import PyMongoError

from app.config import MONGO_URI, MONGO_DB_NAME, MONGO_COLLECTION_NAME


class MongoService:
    def __init__(self):
        self.client: Optional[MongoClient] = None
        self.collection = None
        self.connected: bool = False

    def connect(self):
        try:
            self.client = MongoClient(MONGO_URI, serverSelectionTimeoutMS=2500)
            self.client.admin.command("ping")
            db = self.client[MONGO_DB_NAME]
            self.collection = db[MONGO_COLLECTION_NAME]
            self.connected = True
            print(f"[DB] MongoDB bağlantısı başarılı: {MONGO_DB_NAME}.{MONGO_COLLECTION_NAME}")
        except Exception as exc:
            self.connected = False
            self.collection = None
            print(f"[DB UYARI] MongoDB bağlantısı kurulamadı (API tahmin vermeye devam edecek): {exc}")

    def close(self):
        if self.client is not None:
            self.client.close()
            self.connected = False

    def is_alive(self) -> bool:
        if not self.connected or self.client is None:
            return False
        try:
            self.client.admin.command("ping")
            return True
        except Exception:
            self.connected = False
            return False

    def save_scan(self, record: Dict[str, Any]) -> bool:
        if not self.connected or self.collection is None:
            return False
        try:
            doc = dict(record)
            doc["created_at"] = datetime.now(timezone.utc)
            self.collection.insert_one(doc)
            return True
        except PyMongoError as exc:
            print(f"[DB HATA] Kayıt yazılamadı: {exc}")
            return False

    def get_recent_scans(self, limit: int = 15) -> List[Dict[str, Any]]:
        if not self.connected or self.collection is None:
            return []
        try:
            cursor = self.collection.find().sort("created_at", DESCENDING).limit(limit)
            items = []
            for doc in cursor:
                doc["id"] = str(doc.pop("_id"))
                if isinstance(doc.get("created_at"), datetime):
                    doc["created_at"] = doc["created_at"].isoformat()
                items.append(doc)
            return items
        except PyMongoError:
            return []

    def get_stats(self) -> Dict[str, Any]:
        if not self.connected or self.collection is None:
            return {"db_connected": False, "total_scans": 0, "safe_count": 0, "threat_count": 0, "by_class": {}}
        try:
            total = self.collection.count_documents({})
            safe_count = self.collection.count_documents({"is_safe": True})
            threat_count = total - safe_count
            pipeline = [{"$group": {"_id": "$predicted_class", "count": {"$sum": 1}}}]
            by_class = {row["_id"]: row["count"] for row in self.collection.aggregate(pipeline)}
            return {
                "db_connected": True,
                "total_scans": total,
                "safe_count": safe_count,
                "threat_count": threat_count,
                "by_class": by_class,
            }
        except PyMongoError:
            return {"db_connected": False, "total_scans": 0, "safe_count": 0, "threat_count": 0, "by_class": {}}


mongo_service = MongoService()