import logging

from django.core.management.base import BaseCommand
from eggs.models import Egg

# 🛠️ โซนเรียกใช้งาน Pymodbus เวอร์ชันใหม่ล่าสุด
from pymodbus.server import StartSerialServer
from pymodbus.datastore import ModbusSequentialDataBlock

# ย้ายพวก Context มาเรียกจาก pymodbus.context แทนตามที่เวอร์ชันใหม่กำหนด
from pymodbus.context import ModbusSlaveContext, ModbusServerContext

# สำหรับข้อมูลอุปกรณ์
from pymodbus.device import ModbusDeviceIdentification


logger = logging.getLogger(__name__)


class LiveEggDataBlock(ModbusSequentialDataBlock):
    def __init__(self, address, values):
        super().__init__(address, values)

    def getValues(self, address, count=1):
        try:
            total_eggs = Egg.objects.count()
            size_1_count = Egg.objects.filter(size=1).count()

            logger.info(
                "Modbus request: total eggs=%s, size 1 eggs=%s",
                total_eggs,
                size_1_count,
            )

            self.values[0] = total_eggs
            self.values[1] = size_1_count

        except Exception as e:
            logger.exception("Unable to update Modbus register values: %s", e)

        return super().getValues(address, count)


class Command(BaseCommand):
    help = 'รัน Modbus RTU (RS485) Server สำหรับ Python 3.14+'

    def add_arguments(self, parser):
        parser.add_argument('--port', default='/dev/ttyUSB0', help='Serial port เช่น /dev/ttyUSB0')
        parser.add_argument('--slave-id', type=int, default=1, help='Modbus slave id')
        parser.add_argument('--baudrate', type=int, default=9600)
        parser.add_argument('--parity', default='N')
        parser.add_argument('--stopbits', type=int, default=1)
        parser.add_argument('--bytesize', type=int, default=8)
        parser.add_argument('--timeout', type=float, default=1.0)

    def handle(self, *args, **options):
        self.stdout.write(self.style.SUCCESS(
            f"Starting Modbus RTU server on {options['port']} "
            f"(slave id: {options['slave_id']})"
        ))

        # ประกาศคลังเก็บข้อมูลใน Holding Register (hr)
        store = ModbusSlaveContext(
            hr=LiveEggDataBlock(0, [0] * 100)
        )
        # ตั้งค่า single=True เพื่อระบุว่ามีสเลฟตัวเดียว คุยตรงๆ ได้เลย
        context = ModbusServerContext(slaves=store, single=True)

        identity = ModbusDeviceIdentification()
        identity.VendorName = 'EggSorterFarm'
        identity.ProductCode = 'ES-485'
        identity.ProductName = 'Egg Counter Station'

        # รันเซิร์ฟเวอร์ Modbus RTU
        StartSerialServer(
            context=context,
            identity=identity,
            port=options['port'],
            baudrate=options['baudrate'],
            parity=options['parity'],
            stopbits=options['stopbits'],
            bytesize=options['bytesize'],
            timeout=options['timeout'],
        )
