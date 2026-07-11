from pathlib import Path


def build_logging_config(log_dir: Path, log_level: str = "INFO") -> dict:
    log_dir.mkdir(parents=True, exist_ok=True)
    level = log_level.upper()

    return {
        "version": 1,
        "disable_existing_loggers": False,
        "formatters": {
            "standard": {
                "format": "%(asctime)s %(levelname)s [%(name)s] %(message)s",
            },
            "console": {
                "format": "%(levelname)s %(name)s: %(message)s",
            },
        },
        "handlers": {
            "console": {
                "class": "logging.StreamHandler",
                "formatter": "console",
                "level": level,
            },
            "file": {
                "class": "logging.handlers.RotatingFileHandler",
                "filename": str(log_dir / "app.log"),
                "formatter": "standard",
                "level": level,
                "maxBytes": 5 * 1024 * 1024,
                "backupCount": 5,
            },
        },
        "root": {
            "handlers": ["console", "file"],
            "level": level,
        },
        "loggers": {
            "django": {
                "handlers": ["console", "file"],
                "level": level,
                "propagate": False,
            },
            "eggs": {
                "handlers": ["console", "file"],
                "level": level,
                "propagate": False,
            },
        },
    }
