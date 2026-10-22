"""Public projection and LAN opt-in invariants, using artificial rows only."""
from copy import deepcopy
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'data-pipeline/src'))
from risk_http.mobile_projection import project_mobile, DISCLAIMER
from risk_http.lan import bind_host, local_lan_addresses
from location_query.service import assess_location
from location_http_contract_assertions import validate
from test_location_query import stored_row


class MobileProjectionTests(unittest.TestCase):
    def test_projection_preserves_indices_without_mutating_internal_contract(self):
        internal = assess_location(-23.55, -46.63, Mock(lookup=Mock(return_value=stored_row())))
        before = deepcopy(internal)
        result = project_mobile(internal)
        self.assertEqual(internal, before)
        self.assertEqual(set(result), {'contract_version', 'status', 'reference', 'overall', 'theft', 'robbery', 'disclaimer'})
        for name in ('overall', 'theft', 'robbery'):
            self.assertEqual(result[name], {k: internal[name][k] for k in ('index', 'confidence')})
        self.assertEqual(result['disclaimer'], DISCLAIMER)

    def test_all_null_is_partial_and_never_zero(self):
        row = stored_row()
        for name in ('overall', 'theft', 'robbery'):
            row[name + '_index'] = None
            row[name + '_confidence'] = 'LOW'
        result = project_mobile(assess_location(-23.55, -46.63, Mock(lookup=Mock(return_value=row))))
        self.assertEqual(result['status'], 'ASSESSMENT_PARTIAL')
        for name in ('overall', 'theft', 'robbery'):
            self.assertIsNone(result[name]['index'])
        schema = json.loads((ROOT / 'contracts/mobile-risk-assessment.v1.schema.json').read_text(encoding='utf-8'))
        validate(result, schema)

    def test_loopback_default_does_not_inventory_interfaces(self):
        with patch('risk_http.lan.local_lan_addresses') as inventory:
            self.assertEqual(bind_host(), '127.0.0.1')
            inventory.assert_not_called()

    def test_lan_requires_private_assigned_address(self):
        with patch('risk_http.lan.local_lan_addresses', return_value={'192.168.1.10'}):
            self.assertEqual(bind_host('192.168.1.10'), '192.168.1.10')
            for host in ('0.0.0.0', '127.0.0.1', '8.8.8.8', '169.254.1.1', '::', 'localhost',
                         '192.168.1.11', '192.168.1.10;anything', '224.0.0.1', '100.64.0.1'):
                with self.subTest(host=host), self.assertRaises(ValueError):
                    bind_host(host)

    def test_interface_inventory_failure_never_falls_back_to_wildcard(self):
        with patch('risk_http.lan.sys.platform', 'win32'), patch('risk_http.lan.subprocess.run', side_effect=OSError):
            with self.assertRaises(ValueError):
                local_lan_addresses()


if __name__ == '__main__':
    unittest.main()
