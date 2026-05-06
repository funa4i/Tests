def main() -> None:
    try:
        from ui_pyside import PySideTestApp
    except ImportError as exc:
        if not _is_pyside_import_error(exc):
            raise
        _run_console_fallback()
        return

    PySideTestApp().run()


def _is_pyside_import_error(exc: ImportError) -> bool:
    text = str(exc)
    return exc.name in {"PySide6", "PySide6.QtCore", "PySide6.QtWidgets"} or "PySide6" in text


def _run_console_fallback() -> None:
    from ui_console import ConsoleApp

    print("PySide6 не установлен. Запускаю консольный режим, чтобы приложение всё равно работало.")
    print("Для GUI поставь PySide6: pip install PySide6")
    ConsoleApp().run()


if __name__ == "__main__":
    main()
