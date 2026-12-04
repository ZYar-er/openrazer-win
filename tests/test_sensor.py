"""Sensor settings: rotation, lift-off distances and dynamic sensitivity.

The rotation and distance bytes are the ones in the reporter's capture of
Synapse setting up a Basilisk V4 Pro: rotation 0 -> -24 -> 0, then an
asymmetric cut-off.  The dynamic sensitivity bytes are the ones in the
ClickSync capture of Synapse on a Viper V3 Pro SE.
"""
from __future__ import annotations

import pytest

from openrazer_win.core.device import DeviceError, NotSupported
from openrazer_win.daemon.server import DEVICE_METHODS, DaemonService
from openrazer_win.devices import features, get_database
from openrazer_win.hid.fake import FakeHidBackend, FakeRazerDevice
from openrazer_win.protocol import sensor
from openrazer_win.protocol.report import Status

from .conftest import MOUSE_PID, make_device

WIRED, RECEIVER = 0x00E2, 0x00E3
VIPER3_WIRED, VIPER3_RECEIVER = 0x00C0, 0x00C1
SE_WIRED, SE_RECEIVER = 0x00DE, 0x00DF
VIPER4_WIRED, VIPER4_RECEIVER = 0x00E5, 0x00E6

#: The DeathAdder V3 Pro, its alternate ids, and the DeathAdder V3 HyperSpeed.
DA3_WIRED, DA3_RECEIVER = 0x00B6, 0x00B7
DA3_ALT_WIRED, DA3_ALT_RECEIVER = 0x00C2, 0x00C3
DA3_HS_WIRED, DA3_HS_RECEIVER = 0x00C4, 0x00C5

#: The mice ClickSync's matrix marks for tracking and angle.
SENSOR_PIDS = (WIRED, RECEIVER, VIPER3_WIRED, VIPER3_RECEIVER,
               SE_WIRED, SE_RECEIVER, VIPER4_WIRED, VIPER4_RECEIVER)
SENSOR_IDS = ['basilisk-wired', 'basilisk-receiver', 'viper3-wired', 'viper3-receiver',
              'se-wired', 'se-receiver', 'viper4-wired', 'viper4-receiver']

#: The mice it marks for tracking alone: the lift-off distances, no rotation.
TRACKING_PIDS = (DA3_WIRED, DA3_RECEIVER, DA3_ALT_WIRED, DA3_ALT_RECEIVER,
                 DA3_HS_WIRED, DA3_HS_RECEIVER)
TRACKING_IDS = ['da3-wired', 'da3-receiver', 'da3-alt-wired', 'da3-alt-receiver',
                'da3-hs-wired', 'da3-hs-receiver']

#: The mice it marks for dynamic sensitivity too.
DYNAMIC_PIDS = (VIPER3_WIRED, VIPER3_RECEIVER, SE_WIRED, SE_RECEIVER,
                VIPER4_WIRED, VIPER4_RECEIVER)
DYNAMIC_IDS = ['viper3-wired', 'viper3-receiver', 'se-wired', 'se-receiver',
               'viper4-wired', 'viper4-receiver']


@pytest.fixture(params=SENSOR_PIDS, ids=SENSOR_IDS)
def mouse(request, persistence):
    device, fake = make_device(request.param, persistence)
    yield device, fake
    device.close()


@pytest.fixture(params=TRACKING_PIDS, ids=TRACKING_IDS)
def tracking_mouse(request, persistence):
    device, fake = make_device(request.param, persistence)
    yield device, fake
    device.close()


@pytest.fixture(params=DYNAMIC_PIDS, ids=DYNAMIC_IDS)
def dynamic_mouse(request, persistence):
    device, fake = make_device(request.param, persistence)
    yield device, fake
    device.close()


def sent(fake, writes_only=True):
    """Class 0x0B requests as (command, size, arguments)."""
    return [(r.command_id, r.data_size, bytes(r.arguments[:r.data_size]))
            for r in fake.sent_reports
            if r.command_class == 0x0B and not (writes_only and r.command_id & 0x80)]


def test_rotation_is_what_synapse_sends(mouse):
    device, fake = mouse
    device.set_sensor_rotation(-24)
    device.set_sensor_rotation(0)
    assert sent(fake) == [(0x14, 3, bytes.fromhex('0101e8')), (0x14, 3, bytes.fromhex('010100'))]
    device.set_sensor_rotation(44)
    assert device.get_sensor()['rotation'] == 44
    device.set_sensor_rotation(-44)
    assert device.get_sensor()['rotation'] == -44


def test_an_asymmetric_cutoff_is_what_synapse_sends(mouse):
    device, fake = mouse
    device.set_asymmetric_cutoff(24, 3)
    assert sent(fake) == [(0x03, 3, bytes.fromhex('000401')),
                          (0x0B, 4, bytes.fromhex('00040400')),
                          (0x05, 10, bytes.fromhex('00041702000000000000'))]
    assert device.get_sensor() == {'rotation': 0, 'asymmetric': True, 'lift_off': 24,
                                   'landing': 3, 'distance': None}


def test_one_distance_for_both_turns_it_off_again(mouse):
    device, fake = mouse
    device.set_asymmetric_cutoff(13, 12)
    device.set_lift_off_distance(2)
    assert device.get_sensor() == {'rotation': 0, 'asymmetric': False, 'lift_off': None,
                                   'landing': None, 'distance': 2}
    assert fake.state.sensor_lift == (0x01, 0x01)


@pytest.mark.parametrize('call', [
    lambda d: d.set_sensor_rotation(45), lambda d: d.set_sensor_rotation(-45),
    lambda d: d.set_lift_off_distance(0), lambda d: d.set_lift_off_distance(4),
    lambda d: d.set_asymmetric_cutoff(27, 3), lambda d: d.set_asymmetric_cutoff(1, 1),
    lambda d: d.set_asymmetric_cutoff(5, 0), lambda d: d.set_asymmetric_cutoff(5, 5),
    lambda d: d.set_asymmetric_cutoff(5, 6)])
def test_what_synapse_does_not_offer_is_not_sent(mouse, call):
    device, fake = mouse
    with pytest.raises(ValueError):
        call(device)
    assert sent(fake, writes_only=False) == []


def test_a_mouse_that_drops_the_distance_says_so(mouse):
    device, fake = mouse
    device.set_asymmetric_cutoff(13, 12)
    fake.state.ignore_lift = True
    with pytest.raises(DeviceError):
        device.set_lift_off_distance(1)


def test_distances_that_do_not_read_back_are_taken_as_written(mouse, monkeypatch):
    device, fake = mouse
    monkeypatch.setattr(sensor, 'read_cutoff', lambda args: None)
    device.set_asymmetric_cutoff(20, 10)
    found = device.get_sensor()
    assert (found['lift_off'], found['landing']) == (20, 10)


def test_other_mice_have_no_sensor_settings(persistence):
    device, fake = make_device(MOUSE_PID, persistence)
    assert device.capabilities()['sensor'] is None
    with pytest.raises(NotSupported):
        device.get_sensor()
    with pytest.raises(NotSupported):
        device.set_sensor_rotation(3)
    assert sent(fake, writes_only=False) == []
    device.close()


def test_capabilities_give_the_ranges(mouse):
    device, _fake = mouse
    assert device.capabilities()['sensor'] == {
        'rotation': [-44, 44], 'distance': [1, 3], 'lift_off': [2, 26], 'landing': [1, 25]}


def test_a_tracking_mouse_reports_no_rotation(tracking_mouse):
    device, fake = tracking_mouse
    assert device.get_sensor()['rotation'] is None
    assert not [r for r in fake.sent_reports
                if r.command_class == 0x0B and (r.command_id & 0x7F) == sensor.ROTATION]


def test_a_tracking_mouse_has_no_rotation_to_set(tracking_mouse):
    device, fake = tracking_mouse
    with pytest.raises(NotSupported):
        device.set_sensor_rotation(10)
    assert sent(fake, writes_only=False) == []


def test_a_tracking_mouse_takes_the_distance_bytes(tracking_mouse):
    device, fake = tracking_mouse
    device.set_lift_off_distance(2)
    assert sent(fake) == [(0x03, 3, bytes.fromhex('000401')),
                          (0x0B, 4, bytes.fromhex('00040101'))]
    assert device.get_sensor() == {'rotation': None, 'asymmetric': False, 'lift_off': None,
                                   'landing': None, 'distance': 2}
    fake.state.sent.clear()
    device.set_asymmetric_cutoff(20, 10)
    assert sent(fake) == [(0x03, 3, bytes.fromhex('000401')),
                          (0x0B, 4, bytes.fromhex('00040400')),
                          (0x05, 10, bytes.fromhex('00041309000000000000'))]
    assert device.get_sensor() == {'rotation': None, 'asymmetric': True, 'lift_off': 20,
                                   'landing': 10, 'distance': None}


def test_tracking_capabilities_have_the_distances_but_no_rotation(tracking_mouse):
    device, _fake = tracking_mouse
    assert device.capabilities()['sensor'] == {
        'rotation': None, 'distance': [1, 3], 'lift_off': [2, 26], 'landing': [1, 25]}


def test_restore_gives_a_tracking_mouse_back_its_cutoff(tracking_mouse):
    device, fake = tracking_mouse
    device.set_asymmetric_cutoff(20, 10)
    # Saved before the mouse was known to lack a rotation: not sent back.
    device.persistence.set_device_value(device.serial, 'sensor_rotation', 10)
    # Set in Synapse on another PC since, say.
    fake.state.sensor_levels = (5, 4)
    fake.state.sent.clear()
    device.restore_sensor()
    found = device.get_sensor()
    assert (found['rotation'], found['lift_off'], found['landing']) == (None, 20, 10)
    assert not [r for r in fake.sent_reports
                if r.command_class == 0x0B and (r.command_id & 0x7F) == sensor.ROTATION]


def test_dynamic_sensitivity_is_what_synapse_sends(dynamic_mouse):
    device, fake = dynamic_mouse
    device.set_dynamic_sensitivity(True)
    device.set_dynamic_sensitivity(False)
    device.set_dynamic_sensitivity_mode('classic')
    device.set_dynamic_sensitivity_mode('natural')
    device.set_dynamic_sensitivity_mode('jump')
    assert sent(fake) == [
        (0x10, 2, bytes.fromhex('0101')),
        (0x10, 2, bytes.fromhex('0100')),
        (0x11, 2, bytes.fromhex('0100')),
        (0x11, 2, bytes.fromhex('0101')),
        (0x11, 2, bytes.fromhex('0102')),
    ]


def test_get_dynamic_sensitivity_reads_back_what_was_set(dynamic_mouse):
    device, fake = dynamic_mouse
    assert device.get_dynamic_sensitivity() == {'enabled': False, 'mode': 'classic'}
    device.set_dynamic_sensitivity(True)
    device.set_dynamic_sensitivity_mode('natural')
    assert device.get_dynamic_sensitivity() == {'enabled': True, 'mode': 'natural'}
    assert (fake.state.sensitivity_enabled, fake.state.sensitivity_mode) == (1, 0x01)


@pytest.mark.parametrize('mode', ['turbo', 3, True, 1.5, None])
def test_an_unknown_dynamic_sensitivity_mode_is_not_sent(dynamic_mouse, mode):
    device, fake = dynamic_mouse
    with pytest.raises(ValueError):
        device.set_dynamic_sensitivity_mode(mode)
    assert sent(fake, writes_only=False) == []


@pytest.mark.parametrize('bad', ['false', 2, 1.0, None])
def test_dynamic_sensitivity_state_is_on_or_off(dynamic_mouse, bad):
    device, fake = dynamic_mouse
    with pytest.raises(ValueError):
        device.set_dynamic_sensitivity(bad)
    assert sent(fake, writes_only=False) == []


def test_dynamic_sensitivity_state_takes_a_zero_or_one(dynamic_mouse):
    device, fake = dynamic_mouse
    device.set_dynamic_sensitivity(1)
    device.set_dynamic_sensitivity(0)
    assert sent(fake) == [(0x10, 2, bytes.fromhex('0101')),
                          (0x10, 2, bytes.fromhex('0100'))]


def test_a_mode_name_is_case_insensitive(dynamic_mouse):
    device, _fake = dynamic_mouse
    device.set_dynamic_sensitivity_mode('Natural')
    assert device.get_dynamic_sensitivity()['mode'] == 'natural'


def test_a_mode_the_mouse_does_not_name_reads_as_none(dynamic_mouse):
    device, fake = dynamic_mouse
    fake.state.sensitivity_mode = 0x03
    assert device.get_dynamic_sensitivity() == {'enabled': False, 'mode': None}


def test_a_failed_dynamic_sensitivity_read_is_an_error(dynamic_mouse):
    device, fake = dynamic_mouse
    fake.force_status = Status.FAILURE
    with pytest.raises(DeviceError):
        device.get_dynamic_sensitivity()


def test_a_read_only_sensor_feature_refuses_writes(persistence, monkeypatch):
    entry = features.FEATURES['sensor']
    monkeypatch.setitem(features.FEATURES, 'sensor', features.Feature(
        pids=entry.pids, access='read', evidence=entry.evidence))
    device, fake = make_device(WIRED, persistence)
    try:
        assert device.get_sensor()['rotation'] == 0
        with pytest.raises(NotSupported):
            device.set_sensor_rotation(0)
        assert sent(fake) == []
    finally:
        device.close()


@pytest.mark.parametrize('pid', [WIRED, RECEIVER, MOUSE_PID])
def test_other_mice_have_no_dynamic_sensitivity(persistence, pid):
    device, fake = make_device(pid, persistence)
    assert device.capabilities()['dynamic_sensitivity'] is None
    with pytest.raises(NotSupported):
        device.get_dynamic_sensitivity()
    with pytest.raises(NotSupported):
        device.set_dynamic_sensitivity(True)
    with pytest.raises(NotSupported):
        device.set_dynamic_sensitivity_mode('jump')
    assert sent(fake, writes_only=False) == []
    device.close()


def test_dynamic_sensitivity_capabilities_list_the_modes(dynamic_mouse):
    device, _fake = dynamic_mouse
    assert device.capabilities()['dynamic_sensitivity'] == {
        'modes': ['classic', 'natural', 'jump']}


@pytest.mark.parametrize('pid', DYNAMIC_PIDS, ids=DYNAMIC_IDS)
def test_the_daemon_offers_dynamic_sensitivity(persistence, pid):
    fake = FakeRazerDevice(pid, get_database().get(0x1532, pid).name)
    service = DaemonService(backend=FakeHidBackend([fake]), persistence=persistence,
                            enable_effects=False)
    service.start()
    try:
        serial = service.rpc_list_devices()[0]['serial']
        for method in ('get_dynamic_sensitivity', 'set_dynamic_sensitivity',
                       'set_dynamic_sensitivity_mode'):
            assert method in DEVICE_METHODS
        assert service.rpc_call(serial, 'get_dynamic_sensitivity') == {
            'enabled': False, 'mode': 'classic'}
        service.rpc_call(serial, 'set_dynamic_sensitivity', [True])
        service.rpc_call(serial, 'set_dynamic_sensitivity_mode', ['jump'])
        assert service.rpc_call(serial, 'get_dynamic_sensitivity') == {
            'enabled': True, 'mode': 'jump'}
    finally:
        service.stop()


def test_the_daemon_gives_the_sensor_back(persistence):
    fake = FakeRazerDevice(WIRED, 'Razer Basilisk V4 Pro')
    service = DaemonService(backend=FakeHidBackend([fake]), persistence=persistence,
                            enable_effects=False)
    service.start()
    try:
        serial = service.rpc_list_devices()[0]['serial']
        for method, args in (('set_sensor_rotation', [10]), ('set_asymmetric_cutoff', [20, 10])):
            assert method in DEVICE_METHODS
            service.rpc_call(serial, method, args)
        # Set in Synapse on another PC since, say.
        fake.state.sensor_rotation, fake.state.sensor_levels = (1, 0), (5, 4)
        fake.state.sent.clear()
        device = service.manager.devices[0]
        device.restore_sensor()
        assert device.get_sensor()['rotation'] == 10
        assert device.get_sensor()['lift_off'] == 20
        # What it already has is not written again.
        fake.state.sent.clear()
        device.restore_sensor()
        assert sent(fake) == []
    finally:
        service.stop()
