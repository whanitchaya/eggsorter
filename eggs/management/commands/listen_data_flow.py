from pathlib import Path
from time import sleep

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from eggs.data_flow import (
    DEFAULT_DATA_FLOW_LOG,
    DEFAULT_DATA_FLOW_URL,
    append_data_flow_records,
    fetch_data_flow_records,
    normalize_source_url,
)


class Command(BaseCommand):
    help = "Poll a network/HTTP data source and append CSV-style rows to data_flow.log."

    def add_arguments(self, parser):
        parser.add_argument(
            "--url",
            default=DEFAULT_DATA_FLOW_URL,
            help="Source URL or IP address. Example: http://192.168.1.162/ or 192.168.1.162",
        )
        parser.add_argument(
            "--output",
            default=DEFAULT_DATA_FLOW_LOG,
            help="Output log path. Relative paths are resolved from the project root.",
        )
        parser.add_argument("--interval", type=float, default=2.0, help="Polling interval in seconds.")
        parser.add_argument("--timeout", type=float, default=5.0, help="HTTP timeout in seconds.")
        parser.add_argument("--once", action="store_true", help="Read once and exit.")
        parser.add_argument(
            "--max-reads",
            type=int,
            help="Stop after this many polling attempts. Useful for debugging.",
        )

    def handle(self, *args, **options):
        try:
            source_url = normalize_source_url(options["url"])
        except ValueError as exc:
            raise CommandError(str(exc)) from exc

        output_path = Path(options["output"])
        if not output_path.is_absolute():
            output_path = settings.BASE_DIR / output_path

        interval = options["interval"]
        if interval <= 0:
            raise CommandError("--interval must be greater than 0")

        max_reads = options["max_reads"]
        if max_reads is not None and max_reads <= 0:
            raise CommandError("--max-reads must be greater than 0")

        read_count = 0
        self.stdout.write(self.style.SUCCESS(
            f"Listening to {source_url}; writing CSV-style rows to {output_path}"
        ))

        while True:
            records = fetch_data_flow_records(source_url, timeout=options["timeout"])
            written_count = append_data_flow_records(output_path, records)
            read_count += 1
            self.stdout.write(f"Read {read_count}: wrote {written_count} row(s)")

            if options["once"] or (max_reads is not None and read_count >= max_reads):
                break

            sleep(interval)
