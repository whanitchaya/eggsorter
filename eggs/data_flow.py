import csv
import calendar
from collections import deque
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from decimal import Decimal, InvalidOperation
from io import StringIO
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlparse
from urllib.request import Request, urlopen


DEFAULT_DATA_FLOW_URL = "http://192.168.1.162/get-sd-data"
DEFAULT_DATA_FLOW_LOG = "data_flow.log"
DEFAULT_CHART_TIMEFRAME = "week"
CHART_TIMEFRAMES = {"week", "month", "year"}
EGG_COUNT_COLUMNS = [
    ("egg_00_count", "00"),
    ("egg_0_count", "0"),
    ("egg_1_count", "1"),
    ("egg_2_count", "2"),
    ("egg_3_count", "3"),
    ("egg_4_count", "4"),
    ("egg_5_count", "5"),
    ("egg_6_count", "6"),
]
EGG_WEIGHT_COLUMNS = [
    ("weight_00_g", "00"),
    ("weight_0_g", "0"),
    ("weight_1_g", "1"),
    ("weight_2_g", "2"),
    ("weight_3_g", "3"),
    ("weight_4_g", "4"),
    ("weight_5_g", "5"),
    ("weight_6_g", "6"),
]
SD_CARD_HEADER_ALIASES = {"time", "date", "datetime", "round"}
SD_CARD_DATA_FIELDS = [
    "recorded_at",
    "round",
    *[column for column, _ in EGG_COUNT_COLUMNS],
    "total_eggs",
    *[column for column, _ in EGG_WEIGHT_COLUMNS],
    "total_kg",
]
HEADER = [
    "observed_at",
    "source_url",
    "status_code",
    "content_type",
    *SD_CARD_DATA_FIELDS,
    "raw_values",
]


@dataclass(frozen=True)
class DataFlowRecord:
    observed_at: str
    source_url: str
    status_code: int | str
    content_type: str
    values: list[str]


@dataclass(frozen=True)
class SdCardRecord:
    observed_at: str
    source_url: str
    status_code: int | str
    content_type: str
    recorded_at: str
    round: str
    counts: list[dict[str, int]]
    total_eggs: int
    weights: list[dict[str, str]]
    total_kg: str
    raw_values: list[str]

    @property
    def key(self):
        return (
            self.recorded_at,
            self.round,
            str(self.total_eggs),
            str(self.total_kg),
        )


def normalize_source_url(source: str) -> str:
    source = source.strip()
    if not source:
        raise ValueError("source URL cannot be empty")

    if "://" not in source:
        source = f"http://{source}"

    parsed = urlparse(source)
    if not parsed.netloc:
        raise ValueError(f"invalid source URL: {source}")

    if not parsed.path:
        source = f"{source}/"

    return source


def parse_data_flow_payload(payload: str) -> list[list[str]]:
    lines = [line.strip() for line in payload.splitlines() if line.strip()]
    if not lines and payload.strip():
        lines = [payload.strip()]
    if not lines:
        return [[""]]

    return [[value.strip() for value in row] for row in csv.reader(lines)]


def fetch_data_flow_records(source_url: str, timeout: float = 5.0) -> list[DataFlowRecord]:
    source_url = normalize_source_url(source_url)
    observed_at = datetime.now(timezone.utc).isoformat()
    request = Request(source_url, headers={"User-Agent": "EggSorterDataFlow/1.0"})

    try:
        with urlopen(request, timeout=timeout) as response:
            charset = response.headers.get_content_charset() or "utf-8"
            payload = response.read().decode(charset, errors="replace")
            status_code = response.status
            content_type = response.headers.get("Content-Type", "")
    except HTTPError as exc:
        payload = exc.read().decode("utf-8", errors="replace")
        status_code = exc.code
        content_type = exc.headers.get("Content-Type", "http-error") if exc.headers else "http-error"
    except (OSError, URLError) as exc:
        return [
            DataFlowRecord(
                observed_at=observed_at,
                source_url=source_url,
                status_code="ERROR",
                content_type="connection-error",
                values=[str(exc)],
            )
        ]

    return [
        DataFlowRecord(
            observed_at=observed_at,
            source_url=source_url,
            status_code=status_code,
            content_type=content_type,
            values=row,
        )
        for row in parse_data_flow_payload(payload)
    ]


def append_data_flow_records(output_path: Path, records: list[DataFlowRecord]) -> int:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    write_header = not output_path.exists() or output_path.stat().st_size == 0
    if not write_header:
        _upgrade_legacy_log_header(output_path)
    written_count = 0

    with output_path.open("a", newline="", encoding="utf-8") as log_file:
        writer = csv.writer(log_file)
        if write_header:
            writer.writerow(HEADER)

        for record in records:
            parsed_row = parse_sd_card_row(record.values)
            if parsed_row is None:
                if _is_payload_header(record.values):
                    continue
                parsed_row = {
                    field: ""
                    for field in SD_CARD_DATA_FIELDS
                }

            writer.writerow([
                record.observed_at,
                record.source_url,
                record.status_code,
                record.content_type,
                *[parsed_row[field] for field in SD_CARD_DATA_FIELDS],
                "|".join(record.values),
            ])
            written_count += 1

    return written_count


def parse_sd_card_row(values: list[str]) -> dict[str, str] | None:
    values = [str(value).strip() for value in values]
    if _is_payload_header(values) or len(values) < len(SD_CARD_DATA_FIELDS):
        return None

    row = dict(zip(SD_CARD_DATA_FIELDS, values[:len(SD_CARD_DATA_FIELDS)]))
    if not row["recorded_at"] or not _is_number(row["round"]):
        return None

    integer_fields = [column for column, _ in EGG_COUNT_COLUMNS] + ["total_eggs"]
    decimal_fields = [column for column, _ in EGG_WEIGHT_COLUMNS] + ["total_kg"]
    if not all(_is_number(row[field]) for field in integer_fields):
        return None
    if not all(_is_decimal(row[field]) for field in decimal_fields):
        return None

    return row


def read_sd_card_log_records(log_path: Path, limit: int | None = 12) -> list[SdCardRecord]:
    if not log_path.exists():
        return []

    records = deque(maxlen=max(limit * 6, limit)) if limit is not None else []
    with log_path.open(newline="", encoding="utf-8") as log_file:
        reader = csv.DictReader(log_file)
        for row in reader:
            record = _sd_card_record_from_log_row(row)
            if record is not None:
                records.append(record)

    latest_unique = []
    seen = set()
    for record in reversed(records):
        if record.key in seen:
            continue
        latest_unique.append(record)
        seen.add(record.key)
        if limit is not None and len(latest_unique) >= limit:
            break

    return latest_unique


def build_sd_card_dashboard(log_path: Path, limit: int = 12, timeframe: str = DEFAULT_CHART_TIMEFRAME) -> dict:
    records = read_sd_card_log_records(log_path, limit=limit)
    timeline_records = read_sd_card_log_records(log_path, limit=None)
    latest = records[0] if records else None
    return {
        "latest": latest,
        "records": records,
        "timeframe": normalize_chart_timeframe(timeframe),
        "sizeSummary": [
            {"size": item["label"], "total": item["value"]}
            for item in latest.counts
        ] if latest else [],
        "chartData": {
            "sizeDistribution": [
                {"label": f"เบอร์ {item['label']}", "value": item["value"]}
                for item in latest.counts
            ] if latest else [],
            "timeline": build_sd_card_timeline(timeline_records, timeframe),
        },
    }


def normalize_chart_timeframe(timeframe: str | None) -> str:
    return timeframe if timeframe in CHART_TIMEFRAMES else DEFAULT_CHART_TIMEFRAME


def build_sd_card_timeline(records: list[SdCardRecord], timeframe: str = DEFAULT_CHART_TIMEFRAME) -> list[dict]:
    timeframe = normalize_chart_timeframe(timeframe)
    dated_records = [
        (record, _parse_recorded_at(record.recorded_at))
        for record in records
    ]
    dated_records = [
        (record, recorded_at)
        for record, recorded_at in dated_records
        if recorded_at is not None
    ]
    if not dated_records:
        return []

    anchor_date = max(recorded_at for _, recorded_at in dated_records).date()
    latest_by_bucket = {}
    for record, recorded_at in dated_records:
        bucket = _timeline_bucket(recorded_at, timeframe)
        current = latest_by_bucket.get(bucket)
        if current is None or recorded_at >= current[0]:
            latest_by_bucket[bucket] = (recorded_at, record)

    return [
        {
            "label": label,
            "value": latest_by_bucket.get(bucket, (None, None))[1].total_eggs
            if bucket in latest_by_bucket else 0,
        }
        for bucket, label in _timeline_buckets(anchor_date, timeframe)
    ]


def _sd_card_record_from_log_row(row: dict[str, str]) -> SdCardRecord | None:
    if "recorded_at" in row:
        values = [row.get(field, "") for field in SD_CARD_DATA_FIELDS]
    else:
        values = [row.get(f"value_{index}", "") for index in range(1, len(SD_CARD_DATA_FIELDS) + 1)]

    parsed_row = parse_sd_card_row(values)
    if parsed_row is None:
        return None

    return SdCardRecord(
        observed_at=row.get("observed_at", ""),
        source_url=row.get("source_url", ""),
        status_code=row.get("status_code", ""),
        content_type=row.get("content_type", ""),
        recorded_at=parsed_row["recorded_at"],
        round=parsed_row["round"],
        counts=[
            {"label": label, "value": int(parsed_row[column])}
            for column, label in EGG_COUNT_COLUMNS
        ],
        total_eggs=int(parsed_row["total_eggs"]),
        weights=[
            {"label": label, "value": _decimal_string(parsed_row[column])}
            for column, label in EGG_WEIGHT_COLUMNS
        ],
        total_kg=_decimal_string(parsed_row["total_kg"]),
        raw_values=row.get("raw_values", "").split("|") if row.get("raw_values") else values,
    )


def _is_payload_header(values: list[str]) -> bool:
    return bool(values) and values[0].strip().lower() in SD_CARD_HEADER_ALIASES


def _is_number(value: str) -> bool:
    try:
        int(str(value).strip())
    except (TypeError, ValueError):
        return False
    return True


def _is_decimal(value: str) -> bool:
    try:
        Decimal(str(value).strip())
    except (InvalidOperation, TypeError):
        return False
    return True


def _decimal_string(value: str) -> str:
    return str(Decimal(str(value).strip()))


def _format_timeline_label(recorded_at: str) -> str:
    try:
        return datetime.fromisoformat(recorded_at).strftime("%H:%M")
    except ValueError:
        return recorded_at[-5:] if len(recorded_at) >= 5 else recorded_at


def _parse_recorded_at(recorded_at: str) -> datetime | None:
    try:
        return datetime.fromisoformat(recorded_at)
    except ValueError:
        return None


def _timeline_bucket(recorded_at: datetime, timeframe: str):
    if timeframe == "year":
        return recorded_at.date().replace(day=1)
    return recorded_at.date()


def _timeline_buckets(anchor_date, timeframe: str) -> list[tuple]:
    if timeframe == "year":
        return [
            (
                anchor_date.replace(month=month, day=1),
                anchor_date.replace(month=month, day=1).strftime("%b"),
            )
            for month in range(1, 13)
        ]

    if timeframe == "month":
        _, days_in_month = calendar.monthrange(anchor_date.year, anchor_date.month)
        return [
            (
                anchor_date.replace(day=day),
                str(day),
            )
            for day in range(1, days_in_month + 1)
        ]

    start_date = anchor_date - timedelta(days=6)
    return [
        (
            start_date + timedelta(days=offset),
            (start_date + timedelta(days=offset)).strftime("%d/%m"),
        )
        for offset in range(7)
    ]


def _upgrade_legacy_log_header(output_path: Path) -> None:
    with output_path.open(newline="", encoding="utf-8") as log_file:
        try:
            first_row = next(csv.reader(log_file))
        except StopIteration:
            return

    if first_row == HEADER:
        return
    if first_row[:4] != HEADER[:4] or not any(value.startswith("value_") for value in first_row[4:]):
        return

    lines = output_path.read_text(encoding="utf-8").splitlines()
    header_buffer = StringIO()
    csv.writer(header_buffer).writerow(HEADER)
    lines[0] = header_buffer.getvalue().strip("\r\n")
    output_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
