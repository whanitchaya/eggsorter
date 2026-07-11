from time import sleep

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from eggs.models import ChickenCoop, Egg, ImportBatch


def build_egg_code(prefix, size, index):
    timestamp = timezone.localtime().strftime('%Y%m%d%H%M%S%f')
    return f'{prefix}-{timestamp}-S{size}-{index}'


class Command(BaseCommand):
    help = 'นำเข้าจำนวนไข่อัตโนมัติจาก Modbus RTU/RS485'

    def add_arguments(self, parser):
        parser.add_argument('--port', default='/dev/ttyUSB0', help='Serial port เช่น /dev/ttyUSB0 หรือ /dev/tty.usbserial-xxx')
        parser.add_argument('--slave-id', type=int, default=1, help='Modbus slave id')
        parser.add_argument('--start-register', type=int, default=0, help='holding register เริ่มต้น')
        parser.add_argument('--count', type=int, default=7, help='จำนวน register ที่อ่าน ค่าเริ่มต้น 7 ช่องสำหรับไข่เบอร์ 0-6')
        parser.add_argument('--interval', type=float, default=2.0, help='รอเวลากี่วินาทีระหว่างการอ่านแต่ละครั้ง')
        parser.add_argument('--baudrate', type=int, default=9600)
        parser.add_argument('--parity', default='N')
        parser.add_argument('--stopbits', type=int, default=1)
        parser.add_argument('--bytesize', type=int, default=8)
        parser.add_argument('--timeout', type=float, default=1.0)
        parser.add_argument('--coop', help='id หรือชื่อเล้าที่จะผูกกับไข่ที่นำเข้า')
        parser.add_argument('--create-coop', action='store_true', help='สร้างเล้าใหม่ถ้า --coop เป็นชื่อที่ยังไม่มี')
        parser.add_argument('--code-prefix', default='MODBUS', help='prefix รหัสไข่ที่สร้างอัตโนมัติ')
        parser.add_argument('--import-current', action='store_true', help='นำเข้าค่าปัจจุบันจาก register ทันที แทนการใช้เป็น baseline')
        parser.add_argument('--once', action='store_true', help='อ่านครั้งเดียวแล้วจบ เหมาะสำหรับทดสอบ')

    def handle(self, *args, **options):
        try:
            from pymodbus.client import ModbusSerialClient
        except ImportError as exc:
            raise CommandError(
                'ยังไม่ได้ติดตั้ง pymodbus ให้รัน: python -m pip install pymodbus pyserial'
            ) from exc

        if options['count'] < 1:
            raise CommandError('--count ต้องมากกว่า 0')
        if options['count'] > 7:
            raise CommandError('command นี้รองรับ register สูงสุด 7 ช่องสำหรับไข่เบอร์ 0-6')

        coop = self._resolve_coop(options.get('coop'), options['create_coop'])
        client = ModbusSerialClient(
            port=options['port'],
            baudrate=options['baudrate'],
            parity=options['parity'],
            stopbits=options['stopbits'],
            bytesize=options['bytesize'],
            timeout=options['timeout'],
        )

        if not client.connect():
            raise CommandError(f'เชื่อมต่อ Modbus port {options["port"]} ไม่สำเร็จ')

        self.stdout.write(self.style.SUCCESS(
            f'เริ่มอ่าน Modbus RTU: port={options["port"]}, slave={options["slave_id"]}, '
            f'register={options["start_register"]}, count={options["count"]}'
        ))

        previous_counts = None
        try:
            while True:
                counts = self._read_counts(
                    client=client,
                    start_register=options['start_register'],
                    count=options['count'],
                    slave_id=options['slave_id'],
                )

                if previous_counts is None:
                    previous_counts = [0] * len(counts) if options['import_current'] else counts
                    if not options['import_current']:
                        self.stdout.write(f'ตั้ง baseline เริ่มต้น: {counts}')
                        if options['once']:
                            break
                        sleep(options['interval'])
                        continue

                created_count, skipped_count, error_count, notes = self._import_delta(
                    previous_counts=previous_counts,
                    current_counts=counts,
                    coop=coop,
                    code_prefix=options['code_prefix'],
                )

                if created_count or skipped_count or error_count:
                    status = 'success' if error_count == 0 else 'partial'
                    ImportBatch.objects.create(
                        source_name=f'Modbus RTU {options["port"]} slave {options["slave_id"]}',
                        status=status,
                        total_rows=created_count + skipped_count + error_count,
                        created_count=created_count,
                        skipped_count=skipped_count,
                        error_count=error_count,
                        notes='\n'.join(notes),
                    )
                    self.stdout.write(
                        f'อ่านค่า {counts}: เพิ่ม {created_count}, ข้าม {skipped_count}, ผิดพลาด {error_count}'
                    )

                previous_counts = counts
                if options['once']:
                    break
                sleep(options['interval'])
        finally:
            client.close()

    def _read_counts(self, client, start_register, count, slave_id):
        try:
            response = client.read_holding_registers(
                address=start_register,
                count=count,
                device_id=slave_id,
            )
        except TypeError:
            try:
                response = client.read_holding_registers(
                    address=start_register,
                    count=count,
                    slave=slave_id,
                )
            except TypeError:
                response = client.read_holding_registers(
                    address=start_register,
                    count=count,
                    unit=slave_id,
                )

        if response.isError():
            raise CommandError(f'อ่าน holding register ไม่สำเร็จ: {response}')

        return [int(value) for value in response.registers]

    def _import_delta(self, previous_counts, current_counts, coop, code_prefix):
        created_count = 0
        skipped_count = 0
        error_count = 0
        notes = []

        for size, current_count in enumerate(current_counts):
            previous_count = previous_counts[size] if size < len(previous_counts) else 0
            delta = current_count - previous_count

            if delta < 0:
                notes.append(f'เบอร์ {size}: counter ลดจาก {previous_count} เป็น {current_count}, ใช้เป็น baseline ใหม่')
                continue

            for index in range(delta):
                try:
                    with transaction.atomic():
                        Egg.objects.create(
                            code=build_egg_code(code_prefix, size, index + 1),
                            size=size,
                            coop=coop,
                        )
                    created_count += 1
                except Exception as exc:
                    error_count += 1
                    notes.append(f'เบอร์ {size}: บันทึกรายการที่ {index + 1} ไม่สำเร็จ ({exc})')

        return created_count, skipped_count, error_count, notes[:200]

    def _resolve_coop(self, coop_value, create_coop):
        if not coop_value:
            return None

        if str(coop_value).isdigit():
            coop = ChickenCoop.objects.filter(id=int(coop_value)).first()
            if coop:
                return coop

        coop = ChickenCoop.objects.filter(name=coop_value).first()
        if coop:
            return coop

        if create_coop:
            return ChickenCoop.objects.create(name=coop_value)

        raise CommandError(f'ไม่พบเล้า {coop_value}')
