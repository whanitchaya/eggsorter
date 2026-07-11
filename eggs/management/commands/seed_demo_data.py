import csv
from datetime import datetime, time, timedelta
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from eggs.data_flow import (
    DEFAULT_DATA_FLOW_LOG,
    HEADER,
    DataFlowRecord,
    append_data_flow_records,
)
from eggs.models import ChickenCoop, Egg, ImportBatch


DEMO_SOURCE_URL = "demo://dashboard"
DEMO_COOPS = ["เล้าเดโม 1", "เล้าเดโม 2", "เล้าเดโม 3"]
DEMO_WEIGHTS = ["75.0", "70.0", "65.0", "60.0", "55.0", "50.0", "45.0", "40.0"]


class Command(BaseCommand):
    help = "Create repeatable demo data for the dashboard."

    def add_arguments(self, parser):
        parser.add_argument(
            "--data-flow-log",
            default=DEFAULT_DATA_FLOW_LOG,
            help="Path for demo SD-card log rows. Relative paths are resolved from the project root.",
        )
        parser.add_argument(
            "--reset-demo",
            action="store_true",
            help="Remove existing DEMO database rows before recreating them.",
        )
        parser.add_argument(
            "--skip-database",
            action="store_true",
            help="Only write demo SD-card log rows.",
        )
        parser.add_argument(
            "--skip-data-flow",
            action="store_true",
            help="Only create demo database rows.",
        )

    def handle(self, *args, **options):
        output_path = Path(options["data_flow_log"])
        if not output_path.is_absolute():
            output_path = settings.BASE_DIR / output_path

        if options["reset_demo"]:
            self._reset_demo_database()

        if not options["skip_database"]:
            created_coops, created_eggs, created_imports = self._seed_database()
            self.stdout.write(self.style.SUCCESS(
                f"Demo database ready: {created_coops} coops, {created_eggs} eggs, {created_imports} imports."
            ))

        if not options["skip_data_flow"]:
            self._remove_demo_data_flow_rows(output_path)
            records = self._build_data_flow_records()
            written_count = append_data_flow_records(output_path, records)
            self.stdout.write(self.style.SUCCESS(
                f"Demo SD-card log ready: wrote {written_count} rows to {output_path}."
            ))

    def _reset_demo_database(self):
        Egg.objects.filter(code__startswith="DEMO-").delete()
        ImportBatch.objects.filter(source_name__startswith="Demo ").delete()
        for coop_name in DEMO_COOPS:
            coop = ChickenCoop.objects.filter(name=coop_name).first()
            if coop and not coop.eggs.exists():
                coop.delete()

    @transaction.atomic
    def _seed_database(self):
        coops = []
        created_coops = 0
        for index, name in enumerate(DEMO_COOPS, start=1):
            coop, created = ChickenCoop.objects.update_or_create(
                name=name,
                defaults={
                    "description": f"ข้อมูลตัวอย่างสำหรับ Dashboard เล้า {index}",
                    "max_capacity": 100000,
                },
            )
            created_coops += int(created)
            coops.append(coop)

        created_eggs = 0
        base_time = timezone.now().replace(second=0, microsecond=0)
        demo_sizes = [0, 1, 2, 3, 4, 5, 6, 3, 2, 1, 4, 5, 6, 0, 2, 3, 4, 5, 1, 0, 6, 4, 3, 2, 1, 5, 6, 0, 3, 4]
        for index, size in enumerate(demo_sizes, start=1):
            egg, created = Egg.objects.update_or_create(
                code=f"DEMO-EGG-{index:03d}",
                defaults={
                    "size": size,
                    "coop": coops[(index - 1) % len(coops)],
                },
            )
            created_eggs += int(created)
            Egg.objects.filter(pk=egg.pk).update(created_at=base_time - timedelta(hours=index * 2))

        import_rows = [
            ("Demo SD Card import", "success", 30, 30, 0, 0, base_time - timedelta(minutes=30)),
            ("Demo Modbus import", "partial", 24, 21, 2, 1, base_time - timedelta(hours=6)),
            ("Demo CSV import", "success", 18, 18, 0, 0, base_time - timedelta(days=1)),
        ]
        created_imports = 0
        for source_name, status, total_rows, created_count, skipped_count, error_count, imported_at in import_rows:
            batch, created = ImportBatch.objects.update_or_create(
                source_name=source_name,
                defaults={
                    "status": status,
                    "total_rows": total_rows,
                    "created_count": created_count,
                    "skipped_count": skipped_count,
                    "error_count": error_count,
                    "notes": "สร้างจาก seed_demo_data สำหรับตรวจหน้า Dashboard",
                },
            )
            created_imports += int(created)
            ImportBatch.objects.filter(pk=batch.pk).update(imported_at=imported_at)

        return created_coops, created_eggs, created_imports

    def _build_data_flow_records(self):
        now = timezone.localtime()
        base_date = now.date()
        demo_points = []

        for month in range(1, base_date.month + 1):
            recorded_date = base_date.replace(month=month, day=1)
            total_eggs = 1800 + month * 360
            demo_points.append((recorded_date, total_eggs, False))

        for day_offset in range(20, -1, -1):
            recorded_date = base_date - timedelta(days=day_offset)
            total_eggs = 620 + (20 - day_offset) * 58 + (day_offset % 4) * 17
            demo_points.append((recorded_date, total_eggs, True))

        records = []
        for index, (recorded_date, total_eggs, is_daily) in enumerate(demo_points, start=1):
            hour = 23 if is_daily else 8 + index % 8
            recorded_at = datetime.combine(recorded_date, time(hour=hour, minute=(index * 7) % 60))
            counts = self._counts_from_total(total_eggs)
            values = [
                recorded_at.strftime("%Y-%m-%d %H:%M"),
                str((index % 6) + 1),
                *[str(count) for count in counts],
                str(sum(counts)),
                *DEMO_WEIGHTS,
                f"{self._total_kg(counts):.1f}",
            ]
            records.append(DataFlowRecord(
                observed_at=timezone.now().isoformat(),
                source_url=DEMO_SOURCE_URL,
                status_code=200,
                content_type="text/csv",
                values=values,
            ))
        return records

    def _counts_from_total(self, total_eggs):
        weights = [0.16, 0.14, 0.15, 0.15, 0.13, 0.11, 0.09, 0.07]
        counts = [int(total_eggs * weight) for weight in weights]
        counts[-1] += total_eggs - sum(counts)
        return counts

    def _total_kg(self, counts):
        grams = [75, 70, 65, 60, 55, 50, 45, 40]
        return sum(count * gram for count, gram in zip(counts, grams)) / 1000

    def _remove_demo_data_flow_rows(self, output_path):
        if not output_path.exists():
            return

        with output_path.open(newline="", encoding="utf-8") as log_file:
            try:
                header = next(csv.reader(log_file))
            except StopIteration:
                return
        if header != HEADER:
            return

        with output_path.open(newline="", encoding="utf-8") as log_file:
            reader = csv.DictReader(log_file)
            rows = [
                row
                for row in reader
                if row.get("source_url") != DEMO_SOURCE_URL
            ]

        output_path.parent.mkdir(parents=True, exist_ok=True)
        with output_path.open("w", newline="", encoding="utf-8") as log_file:
            writer = csv.DictWriter(log_file, fieldnames=HEADER, extrasaction="ignore")
            writer.writeheader()
            for row in rows:
                writer.writerow(row)
