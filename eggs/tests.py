from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.test import TestCase, override_settings
from django.urls import reverse
from pathlib import Path
from tempfile import TemporaryDirectory

from .constants import DASHBOARD_PAGE_SIZE
from .models import ChickenCoop, Egg, ImportBatch
from .management.commands.import_eggs_from_modbus import Command as ImportEggsFromModbusCommand


class EggModelTest(TestCase):
    def test_egg_creation(self):
        coop = ChickenCoop.objects.create(name='เล้าทดสอบ')
        egg = Egg.objects.create(code='TEST-001', size=2, coop=coop)

        self.assertEqual(egg.code, 'TEST-001')
        self.assertEqual(egg.coop, coop)
        self.assertIn('เบอร์ 2', egg.get_size_display())


class EggReportViewTest(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(
            username='tester',
            password='pass12345',
        )
        self.coop = ChickenCoop.objects.create(name='เล้าที่ 1')

    def test_report_requires_login(self):
        response = self.client.get(reverse('egg_report'))

        self.assertEqual(response.status_code, 302)
        self.assertIn(reverse('login'), response['Location'])

    def test_logged_in_user_can_add_egg(self):
        self.client.force_login(self.user)

        response = self.client.post(reverse('egg_report'), {
            'coop': self.coop.id,
            'size': 1,
        })

        self.assertRedirects(response, reverse('egg_report'))
        egg = Egg.objects.get(size=1, coop=self.coop)
        self.assertTrue(egg.code.startswith('EG'))
        self.assertLessEqual(len(egg.code), 20)

    def test_report_paginates_egg_rows(self):
        self.client.force_login(self.user)
        eggs = [
            Egg(code=f'EGG-PAGE-{index:03d}', size=index % 7, coop=self.coop)
            for index in range(DASHBOARD_PAGE_SIZE + 5)
        ]
        Egg.objects.bulk_create(eggs)

        response = self.client.get(reverse('egg_report'))

        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.context['all_eggs']), DASHBOARD_PAGE_SIZE)
        self.assertTrue(response.context['page_obj'].has_next())

    def test_report_filters_by_search_text_and_size(self):
        self.client.force_login(self.user)
        Egg.objects.create(code='FILTER-BIG-001', size=1, coop=self.coop)
        Egg.objects.create(code='FILTER-SMALL-001', size=5, coop=self.coop)

        response = self.client.get(reverse('egg_report'), {
            'q': 'FILTER',
            'size': '1',
        })

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context['filtered_egg_count'], 1)
        self.assertEqual(list(response.context['all_eggs'])[0].code, 'FILTER-BIG-001')


class ModbusViewTest(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(
            username='modbus-user',
            password='pass12345',
        )
        self.coop = ChickenCoop.objects.create(name='เล้าที่ Modbus')

    def test_modbus_page_requires_login(self):
        response = self.client.get(reverse('modbus'))

        self.assertEqual(response.status_code, 302)
        self.assertIn(reverse('login'), response['Location'])

    def test_modbus_page_generates_command_from_settings(self):
        self.client.force_login(self.user)

        response = self.client.get(reverse('modbus'), {
            'port': '/dev/tty.usbserial-TEST',
            'slave_id': 2,
            'start_register': 10,
            'count': 7,
            'baudrate': 19200,
            'parity': 'E',
            'stopbits': '1',
            'interval': 1.5,
            'coop': self.coop.id,
        })

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'import_eggs_from_modbus')
        self.assertContains(response, '--port /dev/tty.usbserial-TEST')
        self.assertContains(response, '--slave-id 2')
        self.assertContains(response, '--start-register 10')
        self.assertContains(response, '--coop')


class ImportEggsFromCsvCommandTest(TestCase):
    def test_imports_eggs_and_records_import_batch(self):
        coop = ChickenCoop.objects.create(name='เล้าที่ 1')

        with TemporaryDirectory() as temp_dir:
            csv_path = Path(temp_dir) / 'eggs.csv'
            csv_path.write_text(
                'code,size,coop\n'
                f'CSV-001,1,{coop.id}\n'
                f'CSV-002,3,{coop.name}\n',
                encoding='utf-8',
            )

            call_command('import_eggs_from_csv', str(csv_path))

        self.assertEqual(Egg.objects.filter(code__startswith='CSV-').count(), 2)
        batch = ImportBatch.objects.get()
        self.assertEqual(batch.status, 'success')
        self.assertEqual(batch.total_rows, 2)
        self.assertEqual(batch.created_count, 2)
        self.assertEqual(batch.error_count, 0)

    def test_import_uses_weight_when_size_is_missing(self):
        with TemporaryDirectory() as temp_dir:
            csv_path = Path(temp_dir) / 'eggs.csv'
            csv_path.write_text('code,weight\nCSV-WEIGHT-001,70\n', encoding='utf-8')

            call_command('import_eggs_from_csv', str(csv_path))

        egg = Egg.objects.get(code='CSV-WEIGHT-001')
        self.assertEqual(egg.size, 0)

    def test_duplicate_codes_are_skipped(self):
        Egg.objects.create(code='CSV-DUP-001', size=2)

        with TemporaryDirectory() as temp_dir:
            csv_path = Path(temp_dir) / 'eggs.csv'
            csv_path.write_text('code,size\nCSV-DUP-001,1\n', encoding='utf-8')

            call_command('import_eggs_from_csv', str(csv_path))

        batch = ImportBatch.objects.get()
        self.assertEqual(batch.created_count, 0)
        self.assertEqual(batch.skipped_count, 1)
        self.assertEqual(Egg.objects.filter(code='CSV-DUP-001').count(), 1)


class ImportEggsFromModbusCommandTest(TestCase):
    def test_import_delta_creates_eggs_for_increased_counts(self):
        coop = ChickenCoop.objects.create(name='เล้า Modbus')
        command = ImportEggsFromModbusCommand()

        created_count, skipped_count, error_count, notes = command._import_delta(
            previous_counts=[10, 5, 0],
            current_counts=[12, 5, 1],
            coop=coop,
            code_prefix='TESTMODBUS',
        )

        self.assertEqual(created_count, 3)
        self.assertEqual(skipped_count, 0)
        self.assertEqual(error_count, 0)
        self.assertEqual(notes, [])
        self.assertEqual(Egg.objects.filter(coop=coop, size=0).count(), 2)
        self.assertEqual(Egg.objects.filter(coop=coop, size=2).count(), 1)

    def test_import_delta_ignores_counter_reset(self):
        command = ImportEggsFromModbusCommand()

        created_count, skipped_count, error_count, notes = command._import_delta(
            previous_counts=[10],
            current_counts=[2],
            coop=None,
            code_prefix='TESTMODBUS',
        )

        self.assertEqual(created_count, 0)
        self.assertEqual(skipped_count, 0)
        self.assertEqual(error_count, 0)
        self.assertEqual(Egg.objects.count(), 0)
        self.assertIn('counter ลด', notes[0])


class EnsureDevAdminCommandTest(TestCase):
    @override_settings(DEBUG=True)
    def test_command_creates_admin_login(self):
        call_command(
            'ensure_dev_admin',
            username='admin',
            password='admin',
            update_existing=True,
        )

        user = get_user_model().objects.get(username='admin')
        self.assertTrue(user.is_staff)
        self.assertTrue(user.is_superuser)
        self.assertTrue(user.check_password('admin'))
