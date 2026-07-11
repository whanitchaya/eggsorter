from django.core.management.base import BaseCommand
from eggs.models import Egg

# 🛠️ โซนเรียกใช้งาน Pymodbus เวอร์ชันใหม่ล่าสุด
from pymodbus.server import StartSerialServer
from pymodbus.datastore import ModbusSequentialDataBlock

# ย้ายพวก Context มาเรียกจาก pymodbus.context แทนตามที่เวอร์ชันใหม่กำหนด
from pymodbus.context import ModbusSlaveContext, ModbusServerContext

# สำหรับข้อมูลอุปกรณ์
from pymodbus.device import ModbusDeviceIdentification
# คลาสจำลอง Data Block เพื่ออัปเดตข้อมูลจาก Django Real-time

class LiveEggDataBlock(ModbusSequentialDataBlock):
    def __init__(self, address, values):
        super().__init__(address, values)

    def getValues(self, address, count=1):
        try:
            total_eggs = Egg.objects.count()
            size_1_count = Egg.objects.filter(size=1).count()
            
            print(f"📡 Modbus Request: ยอดรวม {total_eggs} ฟอง, เบอร์ 1 ยอดรวม {size_1_count} ฟอง")
            
            self.values[0] = total_eggs
            self.values[1] = size_1_count
            
        except Exception as e:
            print(f"❌ Error: {e}")
            
        return super().getValues(address, count)

class Command(BaseCommand):
    help = 'รัน Modbus RTU (RS485) Server สำหรับ Python 3.14+'

    def handle(self, *args, **options):
        # 🔴 สำหรับ Mac/Linux พอร์ต RS485 มักจะเป็น '/dev/ttyUSB0' หรือ '/dev/tty.usbserial-xxx'
        # ลองเช็กใน Terminal ด้วยคำสั่ง ls /dev/tty.* ดูครับ
        PORT_NAME = '/dev/ttyUSB0' 
        SLAVE_ID = 1
        
        print(f"🚀 กำลังสตาร์ท Modbus RTU Server บนพอร์ต {PORT_NAME} (Slave ID: {SLAVE_ID})...")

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
            port=PORT_NAME,
            baudrate=9600,
            parity='N',
            stopbits=1,
            bytesize=8,
            timeout=1
        )