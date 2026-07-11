from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.test import TestCase, override_settings
from django.urls import reverse
from pathlib import Path
from tempfile import TemporaryDirectory

from .constants import DASHBOARD_PAGE_SIZE
from .data_flow import (
    DataFlowRecord,
    append_data_flow_records,
    build_sd_card_dashboard,
    normalize_source_url,
    parse_data_flow_payload,
    read_sd_card_log_records,
)
from .models import ChickenCoop, Egg, ImportBatch
from .management.commands.import_eggs_from_modbus import Command as ImportEggsFromModbusCommand


class EggModelTest(TestCase):
    def test_egg_creation(self):
        coop = ChickenCoop.objects.create(name='เล้าทดสอบ')
        egg = Egg.objects.create(code='TEST-001', size=2, coop=coop)

        self.assertEqual(egg.code, 'TEST-001')
        self.assertEqual(egg.coop, coop)
        self.assertIn('เบอร์ 2', egg.get_size_display())


@override_settings(DATA_FLOW_LOG_PATH=Path('/tmp/egg-sorter-missing-data-flow-for-tests.log'))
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

    def test_report_removes_big_egg_sections_and_adds_charts(self):
        self.client.force_login(self.user)

        response = self.client.get(reverse('egg_report'))

        self.assertEqual(response.status_code, 200)
        self.assertNotContains(response, 'ไข่ฟองใหญ่')
        self.assertNotContains(response, 'บันทึกไข่ไก่ใหม่')
        self.assertNotContains(response, 'อ่านจาก data_flow.log')
        self.assertContains(response, 'egg-size-chart')
        self.assertContains(response, 'egg-timeline-chart')
        self.assertContains(response, 'data-timeframe="week"')
        self.assertContains(response, 'สัปดาห์')
        self.assertContains(response, 'เดือน')
        self.assertContains(response, 'ปี')
        self.assertContains(response, 'หน้าแรก')
        self.assertContains(response, 'ข้อมูลการคัดแยก')
        self.assertContains(response, 'theme-toggle-button')
        self.assertContains(response, reverse('egg_dashboard_chart_data'))

    def test_chart_data_requires_login(self):
        response = self.client.get(reverse('egg_dashboard_chart_data'))

        self.assertEqual(response.status_code, 302)
        self.assertIn(reverse('login'), response['Location'])

    def test_chart_data_returns_size_distribution_and_timeline(self):
        self.client.force_login(self.user)
        Egg.objects.create(code='CHART-001', size=1, coop=self.coop)
        Egg.objects.create(code='CHART-002', size=1, coop=self.coop)
        Egg.objects.create(code='CHART-003', size=3, coop=self.coop)

        response = self.client.get(reverse('egg_dashboard_chart_data'))

        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertIn({'label': 'เบอร์ 1', 'value': 2}, data['sizeDistribution'])
        self.assertIn({'label': 'เบอร์ 3', 'value': 1}, data['sizeDistribution'])
        self.assertEqual(sum(point['value'] for point in data['timeline']), 3)


class HomeDashboardViewTest(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(
            username='home-user',
            password='pass12345',
        )

    def test_home_requires_login(self):
        response = self.client.get(reverse('home_dashboard'))

        self.assertEqual(response.status_code, 302)
        self.assertIn(reverse('login'), response['Location'])

    def test_home_uses_latest_sd_card_data(self):
        with TemporaryDirectory() as temp_dir:
            output_path = Path(temp_dir) / 'data_flow.log'
            append_data_flow_records(output_path, [
                DataFlowRecord(
                    observed_at='2026-07-11T09:00:00+00:00',
                    source_url='demo://dashboard',
                    status_code=200,
                    content_type='text/csv',
                    values=['2026-07-11 14:22', '2', '30', '60', '90', '120', '150', '180', '210', '240', '1080', '75.0', '70.0', '65.0', '60.0', '55.0', '50.0', '45.0', '40.0', '60.0'],
                )
            ])

            with override_settings(DATA_FLOW_LOG_PATH=output_path):
                self.client.force_login(self.user)
                response = self.client.get(reverse('home_dashboard'))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Egg Sorter')
        self.assertContains(response, 'หน้าแรก')
        self.assertContains(response, 'ภาพรวม')
        self.assertContains(response, 'ข้อมูลการคัดแยก')
        self.assertContains(response, 'โปรไฟล์')
        self.assertContains(response, 'ข้อมูลตามเบอร์ไข่')
        self.assertContains(response, 'bg-slate-100')
        self.assertContains(response, 'theme-toggle-button')
        self.assertContains(response, 'ไข่เบอร์ 00')
        self.assertContains(response, 'จำนวนแผง')
        self.assertContains(response, 'น้ำหนักเฉลี่ย')
        self.assertContains(response, 'น้ำหนักรวม')
        self.assertContains(response, 'เปอร์เซ็น')
        self.assertContains(response, '1080')
        self.assertContains(response, 'รวม Kg')
        self.assertContains(response, '60')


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


class SeedDemoDataCommandTest(TestCase):
    def test_command_creates_repeatable_dashboard_demo_data(self):
        with TemporaryDirectory() as temp_dir:
            output_path = Path(temp_dir) / 'data_flow.log'

            call_command('seed_demo_data', '--data-flow-log', str(output_path), '--reset-demo')
            first_egg_count = Egg.objects.filter(code__startswith='DEMO-').count()

            call_command('seed_demo_data', '--data-flow-log', str(output_path))
            records = read_sd_card_log_records(output_path, limit=50)

        self.assertEqual(ChickenCoop.objects.filter(name__startswith='เล้าเดโม').count(), 3)
        self.assertEqual(first_egg_count, 30)
        self.assertEqual(Egg.objects.filter(code__startswith='DEMO-').count(), 30)
        self.assertEqual(ImportBatch.objects.filter(source_name__startswith='Demo ').count(), 3)
        self.assertGreaterEqual(len(records), 20)
        self.assertGreater(records[0].total_eggs, 0)
        self.assertEqual(records[0].source_url, 'demo://dashboard')


class DataFlowListenerTest(TestCase):
    def test_normalize_source_url_accepts_ip_or_url(self):
        self.assertEqual(normalize_source_url('192.168.1.162'), 'http://192.168.1.162/')
        self.assertEqual(normalize_source_url('http://192.168.1.162/'), 'http://192.168.1.162/')

    def test_parse_data_flow_payload_reads_csv_like_lines(self):
        rows = parse_data_flow_payload('EG001,1,coop-a\nEG002,2,coop-b\n')

        self.assertEqual(rows, [
            ['EG001', '1', 'coop-a'],
            ['EG002', '2', 'coop-b'],
        ])

    def test_append_data_flow_records_writes_csv_style_log(self):
        with TemporaryDirectory() as temp_dir:
            output_path = Path(temp_dir) / 'data_flow.log'
            written_count = append_data_flow_records(output_path, [
                DataFlowRecord(
                    observed_at='2026-07-11T09:00:00+00:00',
                    source_url='http://192.168.1.162/get-sd-data',
                    status_code=200,
                    content_type='text/csv',
                    values=['Time', 'Round', 'X00', 'X0', 'X1', 'X2', 'X3', 'X4', 'X5', 'X6', 'X7', 'g00', 'g0', 'g1', 'g2', 'g3', 'g4', 'g5', 'g6', 'k7'],
                ),
                DataFlowRecord(
                    observed_at='2026-07-11T09:00:00+00:00',
                    source_url='http://192.168.1.162/get-sd-data',
                    status_code=200,
                    content_type='text/csv',
                    values=['2026-07-11 14:22', '2', '73', '83', '93', '103', '113', '123', '133', '143', '864', '75.0', '70.0', '65.0', '60.0', '55.0', '50.0', '45.0', '40.0', '47.6'],
                )
            ])

            contents = output_path.read_text(encoding='utf-8')
            records = read_sd_card_log_records(output_path, limit=1)

        self.assertEqual(written_count, 1)
        self.assertIn('observed_at,source_url,status_code,content_type,recorded_at,round,egg_00_count', contents)
        self.assertIn('2026-07-11 14:22,2,73,83,93,103,113,123,133,143,864,75.0,70.0,65.0,60.0,55.0,50.0,45.0,40.0,47.6', contents)
        self.assertEqual(records[0].total_eggs, 864)
        self.assertEqual(records[0].counts[0], {'label': '00', 'value': 73})
        self.assertEqual(records[0].total_kg, '47.6')

    def test_sd_card_dashboard_groups_timeline_by_selected_timeframe(self):
        with TemporaryDirectory() as temp_dir:
            output_path = Path(temp_dir) / 'data_flow.log'
            append_data_flow_records(output_path, [
                DataFlowRecord(
                    observed_at='2026-07-07T10:00:00+00:00',
                    source_url='http://192.168.1.162/get-sd-data',
                    status_code=200,
                    content_type='text/csv',
                    values=['2026-07-07 13:51', '1', '1', '2', '3', '4', '5', '6', '7', '8', '36', '75.0', '70.0', '65.0', '60.0', '55.0', '50.0', '45.0', '40.0', '2.0'],
                ),
                DataFlowRecord(
                    observed_at='2026-07-08T10:00:00+00:00',
                    source_url='http://192.168.1.162/get-sd-data',
                    status_code=200,
                    content_type='text/csv',
                    values=['2026-07-08 09:42', '1', '10', '20', '30', '40', '50', '60', '70', '80', '360', '75.0', '70.0', '65.0', '60.0', '55.0', '50.0', '45.0', '40.0', '20.0'],
                ),
                DataFlowRecord(
                    observed_at='2026-08-01T10:00:00+00:00',
                    source_url='http://192.168.1.162/get-sd-data',
                    status_code=200,
                    content_type='text/csv',
                    values=['2026-08-01 09:42', '1', '100', '200', '300', '400', '500', '600', '700', '800', '3600', '75.0', '70.0', '65.0', '60.0', '55.0', '50.0', '45.0', '40.0', '200.0'],
                ),
            ])

            week_timeline = build_sd_card_dashboard(output_path, timeframe='week')['chartData']['timeline']
            month_timeline = build_sd_card_dashboard(output_path, timeframe='month')['chartData']['timeline']
            year_timeline = build_sd_card_dashboard(output_path, timeframe='year')['chartData']['timeline']

        self.assertEqual(len(week_timeline), 7)
        self.assertEqual(week_timeline[-1], {'label': '01/08', 'value': 3600})
        self.assertEqual(len(month_timeline), 31)
        self.assertEqual(month_timeline[0], {'label': '1', 'value': 3600})
        self.assertEqual(len(year_timeline), 12)
        self.assertEqual(year_timeline[6], {'label': 'Jul', 'value': 360})
        self.assertEqual(year_timeline[7], {'label': 'Aug', 'value': 3600})
