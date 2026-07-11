import csv
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError
from django.db import IntegrityError, transaction

from eggs.models import ChickenCoop, Egg, ImportBatch


def size_from_weight(weight):
    weight = float(weight)
    if weight >= 70:
        return 0
    if weight >= 65:
        return 1
    if weight >= 60:
        return 2
    if weight >= 55:
        return 3
    if weight >= 50:
        return 4
    if weight >= 45:
        return 5
    return 6


class Command(BaseCommand):
    help = 'นำเข้าข้อมูลไข่จากไฟล์ CSV และบันทึกประวัติการนำเข้า'

    def add_arguments(self, parser):
        parser.add_argument('csv_path', help='ตำแหน่งไฟล์ CSV เช่น /path/to/eggs.csv')
        parser.add_argument(
            '--create-coops',
            action='store_true',
            help='สร้างเล้าใหม่อัตโนมัติถ้าไม่พบชื่อเล้าในระบบ',
        )

    def handle(self, *args, **options):
        csv_path = Path(options['csv_path'])
        create_coops = options['create_coops']

        if not csv_path.exists():
            raise CommandError(f'ไม่พบไฟล์: {csv_path}')

        created_count = 0
        skipped_count = 0
        error_count = 0
        total_rows = 0
        notes = []

        with csv_path.open(newline='', encoding='utf-8-sig') as csv_file:
            reader = csv.DictReader(csv_file)
            if not reader.fieldnames:
                raise CommandError('ไฟล์ CSV ไม่มี header')

            fieldnames = {name.strip().lower() for name in reader.fieldnames if name}
            if 'code' not in fieldnames:
                raise CommandError('ไฟล์ CSV ต้องมี column ชื่อ code')
            if 'size' not in fieldnames and 'weight' not in fieldnames:
                raise CommandError('ไฟล์ CSV ต้องมี column ชื่อ size หรือ weight')

            for row_number, row in enumerate(reader, start=2):
                total_rows += 1
                normalized = {
                    (key or '').strip().lower(): (value or '').strip()
                    for key, value in row.items()
                }

                code = normalized.get('code', '')
                if not code:
                    error_count += 1
                    notes.append(f'แถว {row_number}: ไม่มี code')
                    continue

                if Egg.objects.filter(code=code).exists():
                    skipped_count += 1
                    notes.append(f'แถว {row_number}: code {code} มีอยู่แล้ว')
                    continue

                try:
                    size = self._resolve_size(normalized)
                    coop = self._resolve_coop(normalized, create_coops)
                except ValueError as exc:
                    error_count += 1
                    notes.append(f'แถว {row_number}: {exc}')
                    continue

                try:
                    with transaction.atomic():
                        Egg.objects.create(code=code, size=size, coop=coop)
                    created_count += 1
                except IntegrityError as exc:
                    error_count += 1
                    notes.append(f'แถว {row_number}: บันทึกไม่สำเร็จ ({exc})')

        if error_count:
            status = 'partial' if created_count or skipped_count else 'failed'
        else:
            status = 'success'

        batch = ImportBatch.objects.create(
            source_name=str(csv_path),
            status=status,
            total_rows=total_rows,
            created_count=created_count,
            skipped_count=skipped_count,
            error_count=error_count,
            notes='\n'.join(notes[:200]),
        )

        self.stdout.write(self.style.SUCCESS(
            f'นำเข้าเสร็จแล้ว: สำเร็จ {created_count}, ข้าม {skipped_count}, ผิดพลาด {error_count}'
        ))
        self.stdout.write(f'Import batch id: {batch.id}')

    def _resolve_size(self, row):
        if row.get('size') not in (None, ''):
            try:
                size = int(row['size'])
            except ValueError as exc:
                raise ValueError('size ต้องเป็นตัวเลข 0-6') from exc
        elif row.get('weight') not in (None, ''):
            try:
                size = size_from_weight(row['weight'])
            except ValueError as exc:
                raise ValueError('weight ต้องเป็นตัวเลข') from exc
        else:
            raise ValueError('ต้องระบุ size หรือ weight')

        if size < 0 or size > 6:
            raise ValueError('size ต้องอยู่ระหว่าง 0 ถึง 6')
        return size

    def _resolve_coop(self, row, create_coops):
        coop_value = row.get('coop') or row.get('coop_name') or row.get('coop_id')
        if not coop_value:
            return None

        if coop_value.isdigit():
            coop = ChickenCoop.objects.filter(id=int(coop_value)).first()
            if coop:
                return coop

        coop = ChickenCoop.objects.filter(name=coop_value).first()
        if coop:
            return coop

        if create_coops:
            return ChickenCoop.objects.create(name=coop_value)

        raise ValueError(f'ไม่พบเล้า {coop_value}')
