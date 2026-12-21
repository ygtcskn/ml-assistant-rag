import json
import uuid
from datetime import datetime

from ml_assistant_rag.config import CHATS_DIR


def new_chat_id():
    """A new, unique name for a chat, like '3f2a9c...'."""
    return uuid.uuid4().hex


def save_chat(chat_id, messages):
    """Write one chat to data/chats/<chat_id>.json (overwrites the old file)."""
    CHATS_DIR.mkdir(parents=True, exist_ok=True)
    chat = {"id": chat_id,
            "updated": datetime.now().isoformat(timespec="seconds"),
            "messages": messages}
    with open(CHATS_DIR / f"{chat_id}.json", "w", encoding="utf-8") as f:
        json.dump(chat, f, ensure_ascii=False, indent=2)


def load_chats(folder=CHATS_DIR):
    """All chats in a folder as {chat_id: messages}, oldest first."""
    chats = []
    for path in folder.glob("*.json"):
        with open(path, encoding="utf-8") as f:
            chats.append(json.load(f))
    chats.sort(key=lambda chat: chat["updated"])
    return {chat["id"]: chat["messages"] for chat in chats}