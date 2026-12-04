"""HyperPolling wireless dongle indicator LEDs and pairing.

The report shapes are the ones in ``razerchromacommon.c``; the single LED's
modes come from the daemon's ``mamba.py``, and the three LED modes from the
same file.
"""
from __future__ import annotations

import pytest

from openrazer_win.core.device import NotSupported
from openrazer_win.daemon.protocol import INVALID_PARAMS, NOT_SUPPORTED, RpcError
from openrazer_win.daemon.server import DEVICE_METHODS, DaemonService
from openrazer_win.hid.fake import FakeHidBackend, FakeRazerDevice
from openrazer_win.protocol import chroma
from openrazer_win.protocol.report import RazerReport

from .conftest import make_device

#: The devices that carry the feature: single LED, three LEDs, and the dongle
#: with pairing; plus the wired DeathAdder whose recipes lack the methods and
#: the Viper V3 Pro SE, a mouse that has none of it.
SINGLE = 0x00C1
MULTI = 0x00BF
DONGLE = 0x00B3
WIRED_V4 = 0x00BE
SE = 0x00DE


def requests(fake):
    """The requests the emulator saw, as (class, command, size, arguments)."""
    return [(report.command_class, report.command_id, report.data_size,
             bytes(report.arguments[:report.data_size]))
            for report in fake.sent_reports]


# -- report builders --------------------------------------------------------

def test_single_indicator_get_is_class_seven_command_ninety():
    report = chroma.misc_get_hyperpolling_wireless_dongle_indicator_led_mode()
    assert (report.command_class, report.command_id, report.data_size) == (0x07, 0x90, 0x01)
    assert bytes(report.arguments) == bytes(80)
    assert report.pack()[:8] == bytes((0x00, 0x00, 0x00, 0x00, 0x00, 0x01, 0x07, 0x90))


def test_single_indicator_set_is_class_seven_command_sixteen():
    report = chroma.misc_set_hyperpolling_wireless_dongle_indicator_led_mode(2)
    assert (report.command_class, report.command_id, report.data_size) == (0x07, 0x10, 0x01)
    assert bytes(report.arguments[:1]) == bytes((0x02,))
    assert bytes(report.arguments[1:]) == bytes(79)


@pytest.mark.parametrize('mode', [0x00, 0x04, 0xFF])
def test_single_indicator_set_clamps_what_upstream_clamps(mode):
    report = chroma.misc_set_hyperpolling_wireless_dongle_indicator_led_mode(mode)
    assert bytes(report.arguments[:1]) == bytes((0x01,))


def test_multi_indicator_get_is_class_seven_command_ninety_five():
    report = chroma.misc_get_hyperpolling_wireless_dongle_multi_indicator_led_modes()
    assert (report.command_class, report.command_id, report.data_size) == (0x07, 0x95, 0x03)
    assert bytes(report.arguments) == bytes(80)
    assert report.pack()[:8] == bytes((0x00, 0x00, 0x00, 0x00, 0x00, 0x03, 0x07, 0x95))


def test_multi_indicator_set_is_class_seven_command_twenty_one():
    report = chroma.misc_set_hyperpolling_wireless_dongle_multi_indicator_led_modes(4, 2, 3)
    assert (report.command_class, report.command_id, report.data_size) == (0x07, 0x15, 0x03)
    assert bytes(report.arguments[:3]) == bytes((0x04, 0x02, 0x03))
    assert bytes(report.arguments[3:]) == bytes(77)


def test_pair_step_one_is_class_zero_command_forty_six():
    report = chroma.misc_set_hyperpolling_wireless_dongle_pair_step1(0x00C1)
    assert (report.command_class, report.command_id, report.data_size) == (0x00, 0x46, 0x01)
    assert bytes(report.arguments[:1]) == bytes((0x01,))


@pytest.mark.parametrize('pid, high, low', [(0x00C1, 0x00, 0xC1), (0x12AB, 0x12, 0xAB)])
def test_pair_step_two_carries_the_pid_big_endian(pid, high, low):
    report = chroma.misc_set_hyperpolling_wireless_dongle_pair_step2(pid)
    assert (report.command_class, report.command_id, report.data_size) == (0x00, 0x41, 0x03)
    assert bytes(report.arguments[:3]) == bytes((0x01, high, low))


@pytest.mark.parametrize('pid, high, low', [(0x00C1, 0x00, 0xC1), (0x12AB, 0x12, 0xAB)])
def test_unpair_carries_the_pid_big_endian(pid, high, low):
    report = chroma.misc_set_hyperpolling_wireless_dongle_unpair(pid)
    assert (report.command_class, report.command_id, report.data_size) == (0x00, 0x42, 0x02)
    assert bytes(report.arguments[:2]) == bytes((high, low))


@pytest.mark.parametrize('name', [
    'misc_get_hyperpolling_wireless_dongle_indicator_led_mode',
    'misc_set_hyperpolling_wireless_dongle_indicator_led_mode',
    'misc_get_hyperpolling_wireless_dongle_multi_indicator_led_modes',
    'misc_set_hyperpolling_wireless_dongle_multi_indicator_led_modes',
    'misc_set_hyperpolling_wireless_dongle_pair_step1',
    'misc_set_hyperpolling_wireless_dongle_pair_step2',
    'misc_set_hyperpolling_wireless_dongle_unpair',
])
def test_every_hyperpolling_builder_is_registered_by_its_kernel_name(name):
    assert chroma.get_builder('razer_chroma_' + name) is getattr(chroma, name)


# -- device round trips -----------------------------------------------------

def test_the_emulator_clamps_the_single_mode_like_the_driver(persistence):
    """A hand-built report gets the driver's clamp, not a sixth LED mode."""
    device, fake = make_device(SINGLE, persistence)
    try:
        request = RazerReport(0x07, 0x10, 0x01)
        request.set_argument(0, 0x09)
        device.transport.send_payload(request)
        assert fake.state.hyperpolling_indicator == 1
    finally:
        device.close()


def test_single_indicator_round_trips(persistence):
    device, fake = make_device(SINGLE, persistence)
    try:
        assert device.get_hyperpolling_wireless_dongle_indicator_led_mode() == 1
        device.set_hyperpolling_wireless_dongle_indicator_led_mode(3)
        assert device.get_hyperpolling_wireless_dongle_indicator_led_mode() == 3
        assert fake.state.hyperpolling_indicator == 3
        assert requests(fake) == [
            (0x07, 0x90, 0x01, bytes(1)),
            (0x07, 0x10, 0x01, bytes((0x03,))),
            (0x07, 0x90, 0x01, bytes(1)),
        ]
    finally:
        device.close()


def test_multi_indicator_round_trips(persistence):
    device, fake = make_device(MULTI, persistence)
    try:
        assert device.get_hyperpolling_wireless_dongle_multi_indicator_led_modes() == [0, 0, 0]
        device.set_hyperpolling_wireless_dongle_multi_indicator_led_modes(4, 2, 3)
        assert device.get_hyperpolling_wireless_dongle_multi_indicator_led_modes() == [4, 2, 3]
        assert fake.state.hyperpolling_multi == [4, 2, 3]
        assert requests(fake) == [
            (0x07, 0x95, 0x03, bytes(3)),
            (0x07, 0x15, 0x03, bytes((0x04, 0x02, 0x03))),
            (0x07, 0x95, 0x03, bytes(3)),
        ]
    finally:
        device.close()


def test_pair_sends_both_steps_and_unpair_sends_one(persistence):
    device, fake = make_device(DONGLE, persistence)
    try:
        device.set_hyperpolling_wireless_dongle_pair(0x00C1)
        assert requests(fake) == [
            (0x00, 0x46, 0x01, bytes((0x01,))),
            (0x00, 0x41, 0x03, bytes((0x01, 0x00, 0xC1))),
        ]
        assert fake.state.hyperpolling_requests == [(0x46, None), (0x41, 0x00C1)]
        device.set_hyperpolling_wireless_dongle_unpair(0x00C1)
        assert requests(fake)[2:] == [(0x00, 0x42, 0x02, bytes((0x00, 0xC1)))]
        assert fake.state.hyperpolling_requests == [
            (0x46, None), (0x41, 0x00C1), (0x42, 0x00C1)]
    finally:
        device.close()


@pytest.mark.parametrize('call', [
    lambda d: d.get_hyperpolling_wireless_dongle_indicator_led_mode(),
    lambda d: d.set_hyperpolling_wireless_dongle_indicator_led_mode(2),
    lambda d: d.get_hyperpolling_wireless_dongle_multi_indicator_led_modes(),
    lambda d: d.set_hyperpolling_wireless_dongle_multi_indicator_led_modes(0, 1, 2),
    lambda d: d.set_hyperpolling_wireless_dongle_pair(0x00C1),
    lambda d: d.set_hyperpolling_wireless_dongle_unpair(0x00C1),
])
def test_a_mouse_without_the_dongle_refuses(persistence, call):
    device, fake = make_device(SE, persistence)
    try:
        with pytest.raises(NotSupported):
            call(device)
        assert requests(fake) == []
    finally:
        device.close()


def test_the_recipes_alone_do_not_offer_pairing(persistence):
    """The pair recipe is a driver default; only the dongle's class declares it."""
    device, fake = make_device(SINGLE, persistence)
    try:
        for method in ('set_hyperpolling_wireless_dongle_pair',
                       'set_hyperpolling_wireless_dongle_unpair'):
            with pytest.raises(NotSupported):
                getattr(device, method)(0x00C1)
        assert requests(fake) == []
    finally:
        device.close()


def test_a_dongle_without_the_three_led_command_refuses_it(persistence):
    device, fake = make_device(DONGLE, persistence)
    try:
        with pytest.raises(NotSupported):
            device.get_hyperpolling_wireless_dongle_multi_indicator_led_modes()
        with pytest.raises(NotSupported):
            device.set_hyperpolling_wireless_dongle_multi_indicator_led_modes(0, 1, 2)
        assert requests(fake) == []
    finally:
        device.close()


# -- capabilities -----------------------------------------------------------

@pytest.mark.parametrize('pid, expected', [
    (SINGLE, {'indicator': True, 'multi_indicator': False, 'pairing': False}),
    (MULTI, {'indicator': False, 'multi_indicator': True, 'pairing': False}),
    (DONGLE, {'indicator': True, 'multi_indicator': False, 'pairing': True}),
    (WIRED_V4, None),
    (SE, None),
])
def test_capabilities_report_which_part_of_the_dongle_is_present(persistence, pid, expected):
    device, _fake = make_device(pid, persistence)
    try:
        assert device.capabilities()['hyperpolling'] == expected
    finally:
        device.close()


# -- strict validation ------------------------------------------------------

@pytest.mark.parametrize('bad', [True, False, 0, 4, '2', 2.0, None])
def test_the_single_mode_is_strictly_an_int_from_one_to_three(persistence, bad):
    device, fake = make_device(SINGLE, persistence)
    try:
        with pytest.raises(ValueError):
            device.set_hyperpolling_wireless_dongle_indicator_led_mode(bad)
        assert requests(fake) == []
    finally:
        device.close()


@pytest.mark.parametrize('position', [0, 1, 2])
@pytest.mark.parametrize('bad', [True, -1, 5, '2', 2.0, None])
def test_each_multi_mode_is_strictly_an_int_from_zero_to_four(persistence, position, bad):
    device, fake = make_device(MULTI, persistence)
    modes = [0, 0, 0]
    modes[position] = bad
    try:
        with pytest.raises(ValueError):
            device.set_hyperpolling_wireless_dongle_multi_indicator_led_modes(*modes)
        assert requests(fake) == []
    finally:
        device.close()


@pytest.mark.parametrize('method', ['set_hyperpolling_wireless_dongle_pair',
                                    'set_hyperpolling_wireless_dongle_unpair'])
@pytest.mark.parametrize('bad', [True, -1, 0x10000, '0x00c1', 0x00C1 + 0.5, None])
def test_a_pid_is_strictly_an_int_from_zero_to_ffff(persistence, method, bad):
    device, fake = make_device(DONGLE, persistence)
    try:
        with pytest.raises(ValueError):
            getattr(device, method)(bad)
        assert requests(fake) == []
    finally:
        device.close()


def test_the_bounds_themselves_are_accepted(persistence):
    device, fake = make_device(DONGLE, persistence)
    try:
        device.set_hyperpolling_wireless_dongle_indicator_led_mode(1)
        device.set_hyperpolling_wireless_dongle_indicator_led_mode(3)
        device.set_hyperpolling_wireless_dongle_pair(0)
        device.set_hyperpolling_wireless_dongle_pair(0xFFFF)
        device.set_hyperpolling_wireless_dongle_unpair(0)
        device.set_hyperpolling_wireless_dongle_unpair(0xFFFF)
        assert fake.state.hyperpolling_indicator == 3
        assert fake.state.hyperpolling_requests == [
            (0x46, None), (0x41, 0x0000),
            (0x46, None), (0x41, 0xFFFF),
            (0x42, 0x0000), (0x42, 0xFFFF),
        ]
    finally:
        device.close()


# -- the daemon's allowlist -------------------------------------------------

def test_the_daemon_offers_and_guards_the_hyperpolling_calls(persistence):
    fakes = [FakeRazerDevice(SINGLE, 'Razer Viper V3 Pro (Wireless)'),
             FakeRazerDevice(MULTI, 'Razer DeathAdder V4 Pro (Wireless)'),
             FakeRazerDevice(DONGLE, 'Razer HyperPolling Wireless Dongle')]
    service = DaemonService(backend=FakeHidBackend(fakes), persistence=persistence,
                            enable_effects=False)
    service.start()
    try:
        serials = {device['name']: device['serial'] for device in service.rpc_list_devices()}
        for method in ('get_hyperpolling_wireless_dongle_indicator_led_mode',
                       'set_hyperpolling_wireless_dongle_indicator_led_mode',
                       'get_hyperpolling_wireless_dongle_multi_indicator_led_modes',
                       'set_hyperpolling_wireless_dongle_multi_indicator_led_modes',
                       'set_hyperpolling_wireless_dongle_pair',
                       'set_hyperpolling_wireless_dongle_unpair'):
            assert method in DEVICE_METHODS

        viper = serials['Razer Viper V3 Pro (Wireless)']
        assert service.rpc_call(
            viper, 'get_hyperpolling_wireless_dongle_indicator_led_mode') == 1
        service.rpc_call(viper, 'set_hyperpolling_wireless_dongle_indicator_led_mode', [2])
        assert service.rpc_call(
            viper, 'get_hyperpolling_wireless_dongle_indicator_led_mode') == 2
        with pytest.raises(RpcError) as raised:
            service.rpc_call(viper, 'set_hyperpolling_wireless_dongle_indicator_led_mode', [4])
        assert raised.value.code == INVALID_PARAMS

        deathadder = serials['Razer DeathAdder V4 Pro (Wireless)']
        service.rpc_call(deathadder,
                         'set_hyperpolling_wireless_dongle_multi_indicator_led_modes',
                         [4, 2, 3])
        assert service.rpc_call(
            deathadder, 'get_hyperpolling_wireless_dongle_multi_indicator_led_modes') == [4, 2, 3]
        with pytest.raises(RpcError) as raised:
            service.rpc_call(viper, 'set_hyperpolling_wireless_dongle_multi_indicator_led_modes',
                             [0, 1, 2])
        assert raised.value.code == NOT_SUPPORTED

        dongle = serials['Razer HyperPolling Wireless Dongle']
        service.rpc_call(dongle, 'set_hyperpolling_wireless_dongle_pair', [0x00C1])
        service.rpc_call(dongle, 'set_hyperpolling_wireless_dongle_unpair', [0x00C1])
        assert fakes[2].state.hyperpolling_requests == [
            (0x46, None), (0x41, 0x00C1), (0x42, 0x00C1)]
    finally:
        service.stop()
