from pydantic import BaseModel

class Message(BaseModel):
    content: str
    user_id: str
    thread_id: str
    message_id: str
    ts_seq: dict[str, float] | None = None