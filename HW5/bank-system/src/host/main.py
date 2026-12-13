import json
import shlex
import tomllib

from pathlib import Path

from core.module import ModuleContext
from core.registry import Registry
from core.events import EventBus
from core.cli import CommandRegistry
from core.loader import ModuleLoader


def main():
    config_path = Path("config.toml")

    with config_path.open("rb") as file:
        config = tomllib.load(file)

    ctx = ModuleContext(
        registry=Registry(),
        events=EventBus(),
        commands=CommandRegistry(),
        config=config
    )

    loader = ModuleLoader(ctx)

    try:
        loader.load(config["modules"]["enabled"])

        print("=" * 50)
        print("БАНКОВСКАЯ СИСТЕМА")
        print("=" * 50)

        print("Загруженные модули:")

        for module in loader.modules:
            print(f"  + {module.name}")

        print("\nhelp — список команд")
        print("exit — завершение работы")

        while True:
            try:
                line = input("\nbank> ").strip()

                if not line:
                    continue

                parts = shlex.split(line)
                command, *args = parts

                if command == "exit":
                    break

                if command == "help":
                    for name, description in (
                        ctx.commands.list_commands().items()
                    ):
                        print(f"{name}: {description}")

                    continue

                result = ctx.commands.execute(
                    command,
                    *args
                )

                if isinstance(result, (dict, list)):
                    print(json.dumps(
                        result,
                        ensure_ascii=False,
                        indent=4,
                        default=str
                    ))

                elif result is not None:
                    print(result)

            except (EOFError, KeyboardInterrupt):
                break

            except Exception as error:
                print(f"Ошибка: {error}")

    finally:
        loader.shutdown()
        print("Работа банковской системы завершена.")


if __name__ == "__main__":
    main()