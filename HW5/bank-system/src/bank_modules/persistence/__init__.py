import json
from pathlib import Path
from copy import deepcopy

from core.module import BankModule, ModuleContext
from core.protocols import Repository


class MemoryRepository:
    def __init__(self):
        self.data = {}

    def save(self, collection, key, data):
        self.data.setdefault(collection, {})[key] = deepcopy(data)

    def get(self, collection, key):
        return deepcopy(self.data.get(collection, {}).get(key))

    def list(self, collection):
        return deepcopy(
            list(self.data.get(collection, {}).values())
        )

    def delete(self, collection, key):
        self.data.get(collection, {}).pop(key, None)


class JsonRepository(MemoryRepository):
    def __init__(self, path):
        super().__init__()
        self.path = Path(path)

        if self.path.exists():
            self.data = json.loads(
                self.path.read_text(encoding="utf-8")
            )

    def flush(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)

        temporary = self.path.with_suffix(".tmp")

        temporary.write_text(
            json.dumps(
                self.data,
                ensure_ascii=False,
                indent=2
            ),
            encoding="utf-8"
        )

        temporary.replace(self.path)

    def save(self, collection, key, data):
        super().save(collection, key, data)
        self.flush()

    def delete(self, collection, key):
        super().delete(collection, key)
        self.flush()


class PersistenceModule(BankModule):
    name = "persistence"

    def initialize(self, ctx: ModuleContext):
        config = ctx.config.get("persistence", {})
        backend = config.get("backend", "json")

        if backend == "memory":
            repository = MemoryRepository()
        elif backend == "json":
            repository = JsonRepository(
                config.get("path", "bank_data.json")
            )
        else:
            raise ValueError(
                f"Неизвестное хранилище: {backend}"
            )

        ctx.registry.register(Repository, repository)