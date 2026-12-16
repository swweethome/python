import re
from dataclasses import dataclass, field


@dataclass
class Customer:
    customer_id: str
    full_name: str
    email: str
    account_ids: list[str] = field(default_factory=list)

    def __post_init__(self):
        if not self.customer_id.strip():
            raise ValueError("Идентификатор клиента не может быть пустым")

        if not self.full_name.strip():
            raise ValueError("ФИО клиента не может быть пустым")

        pattern = r"[^@\s]+@[^@\s]+\.[^@\s]+"

        if not re.fullmatch(pattern, self.email):
            raise ValueError("Некорректный формат email")