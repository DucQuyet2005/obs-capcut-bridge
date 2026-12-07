import sys


def main() -> None:
    if len(sys.argv) == 3 and sys.argv[1] == "--native-picker":
        from app.integrations.native_picker import run_picker_helper

        raise SystemExit(run_picker_helper(folder=sys.argv[2] == "folder"))

    import uvicorn

    from app.core.config import settings
    from app.main import app

    uvicorn.run(app, host=settings.host, port=settings.port, access_log=True)


if __name__ == "__main__":
    main()
