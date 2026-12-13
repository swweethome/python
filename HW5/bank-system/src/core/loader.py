from importlib.metadata import entry_points

from core.module import BankModule, ModuleContext


class ModuleLoader:
    def __init__(self, ctx: ModuleContext):
        self.ctx = ctx
        self.modules: list[BankModule] = []
        self.initialized: list[BankModule] = []

    def load(self, enabled_modules: list[str]) -> None:
        available = {
            ep.name: ep
            for ep in entry_points(group="bank.modules")
        }

        for name in enabled_modules:
            if name not in available:
                raise RuntimeError(
                    f"Модуль {name} не найден"
                )

            module_class = available[name].load()
            module = module_class()

            if not isinstance(module, BankModule):
                raise TypeError(
                    f"Модуль {name} не реализует BankModule"
                )

            self.modules.append(module)

        for module in self.modules:
            module.initialize(self.ctx)
            self.initialized.append(module)

        for module in self.initialized:
            module.start()

    def shutdown(self) -> None:
        for module in reversed(self.initialized):
            module.shutdown()

        self.initialized.clear()