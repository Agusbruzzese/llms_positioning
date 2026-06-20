import json
import logging
import logging.handlers
from datetime import datetime
from pathlib import Path

from rich.logging import RichHandler


class AuditLogger:
    def __init__(self, log_level: str = "INFO", logs_dir: str = "./logs") -> None:
        self._logs_dir = Path(logs_dir)
        self._logs_dir.mkdir(parents=True, exist_ok=True)
        self._log_level = getattr(logging, log_level.upper(), logging.INFO)
        self._audit_file = self._logs_dir / f"audit_{datetime.now().strftime('%Y%m%d')}.jsonl"
        self._setup_root_logger()

    def _setup_root_logger(self) -> None:
        root = logging.getLogger()
        root.setLevel(self._log_level)
        if root.handlers:
            root.handlers.clear()

        console_handler = RichHandler(rich_tracebacks=True, markup=True)
        console_handler.setLevel(self._log_level)

        file_handler = logging.handlers.RotatingFileHandler(
            self._logs_dir / "app.log",
            maxBytes=10 * 1024 * 1024,
            backupCount=5,
            encoding="utf-8",
        )
        file_handler.setLevel(logging.DEBUG)
        file_handler.setFormatter(
            logging.Formatter("%(asctime)s %(name)s %(levelname)s %(message)s")
        )

        root.addHandler(console_handler)
        root.addHandler(file_handler)

    def get_logger(self, name: str) -> logging.Logger:
        return logging.getLogger(name)

    def _write_audit(self, event: dict) -> None:
        event["ts"] = datetime.utcnow().isoformat()
        with self._audit_file.open("a", encoding="utf-8") as f:
            f.write(json.dumps(event, ensure_ascii=False) + "\n")

    def log_query_event(
        self, platform: str, query_id: str, status: str, elapsed_ms: int
    ) -> None:
        self._write_audit(
            {"event": "query", "platform": platform, "query_id": query_id,
             "status": status, "elapsed_ms": elapsed_ms}
        )

    def log_api_error(self, platform: str, error: Exception, retry_count: int) -> None:
        self._write_audit(
            {"event": "api_error", "platform": platform,
             "error": str(error), "retry_count": retry_count}
        )

    def log_analysis_event(
        self, query_id: str, hotel_found: bool, score: float
    ) -> None:
        self._write_audit(
            {"event": "analysis", "query_id": query_id,
             "hotel_found": hotel_found, "score": score}
        )

    def export_audit_trail(self, output_path: str) -> None:
        import shutil
        shutil.copy(self._audit_file, output_path)
