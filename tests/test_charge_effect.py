"""The charging effect and colour of wireless mice and the BlackWidow V3 Pro.

The bytes are the ones in the daemon's ``mamba.py`` and the kernel drivers: one
``set_dock_charge_type`` report for the effect, and for the colour that same
report forcing the colour effect followed by ``standard_set_led_rgb``.
"""
from __future__ import annotations

import pytest

from openrazer_win.core.device import NotSupported
from openrazer_win.daemon.protocol import INVALID_PARAMS, NOT_SUPPORTED, RpcError
from openrazer_win.daemon.server import DEVICE_METHODS, DaemonService
from openrazer_win.hid.fake import FakeHidBackend, FakeRazerDevice
from openrazer_win.protocol import chroma

from .conftest import make_device

#: A wireless mouse, a keyboard, and one that has neither.
VIPER = 0x007B
BLACKWIDOW = 0x025A
SE = 0x00DE


def requests(fake):
    """The requests the emulator saw, as (class, id, size, txid, arguments)."""
    return [(report.command_class, report.command_id, report.data_size,
             report.transaction_id, bytes(report.arguments[:report.data_size]))
            for report in fake.sent_reports]


# -- report builders --------------------------------------------------------

def test_charge_type_is_class_three_command_sixteen():
    report = chroma.misc_set_dock_charge_type(1)
    assert (report.command_class, report.command_id, report.data_size) == (0x03, 0x10, 0x01)
    assert bytes(report.arguments[:1]) == bytes((0x01,))
    assert bytes(report.arguments[1:]) == bytes(79)
    assert report.pack()[:8] == bytes((0x00, 0x00, 0x00, 0x00, 0x00, 0x01, 0x03, 0x10))


@pytest.mark.parametrize('effect, expected', [
    (0x00, 0x00), (0x01, 0x01), (0x02, 0x01), (0xFF, 0x01), (-1, 0x00),
])
def test_charge_type_clamps_to_zero_or_one(effect, expected):
    report = chroma.misc_set_dock_charge_type(effect)
    assert bytes(report.arguments[:1]) == bytes((expected,))


# -- device round trips -----------------------------------------------------

@pytest.mark.parametrize('pid', [VIPER, BLACKWIDOW],
                         ids=['viper-ultimate', 'blackwidow-v3-pro'])
def test_effect_and_colour_round_trip(persistence, pid):
    device, fake = make_device(pid, persistence)
    try:
        device.set_charge_effect(0)
        device.set_charge_effect(1)
        device.set_charge_colour(10, 20, 30)
        assert fake.state.charge_type == 1
        assert fake.state.led_rgb[3] == (10, 20, 30)
        assert requests(fake) == [
            (0x03, 0x10, 0x01, 0xFF, bytes((0x00,))),
            (0x03, 0x10, 0x01, 0xFF, bytes((0x01,))),
            (0x03, 0x10, 0x01, 0xFF, bytes((0x01,))),
            (0x03, 0x01, 0x05, 0xFF, bytes((0x00, 0x03, 10, 20, 30))),
        ]
    finally:
        device.close()


@pytest.mark.parametrize('method, args', [
    ('set_charge_effect', (1,)),
    ('set_charge_colour', (10, 20, 30)),
])
def test_a_mouse_without_the_feature_refuses(persistence, method, args):
    device, fake = make_device(SE, persistence)
    try:
        with pytest.raises(NotSupported):
            getattr(device, method)(*args)
        assert device.capabilities()['charge_effect'] is False
        assert device.capabilities()['charge_colour'] is False
        assert requests(fake) == []
    finally:
        device.close()


# -- capabilities -----------------------------------------------------------

@pytest.mark.parametrize('pid', [VIPER, BLACKWIDOW])
def test_capabilities_report_effect_and_colour(persistence, pid):
    device, _fake = make_device(pid, persistence)
    try:
        capabilities = device.capabilities()
        assert capabilities['charge_effect'] is True
        assert capabilities['charge_colour'] is True
    finally:
        device.close()


# -- strict validation ------------------------------------------------------

@pytest.mark.parametrize('bad', [True, 2, '1', 1.0, None])
def test_the_effect_is_strictly_zero_or_one(persistence, bad):
    device, fake = make_device(VIPER, persistence)
    try:
        with pytest.raises(ValueError):
            device.set_charge_effect(bad)
        assert requests(fake) == []
    finally:
        device.close()


def test_colour_values_clamp_like_the_other_setters(persistence):
    device, fake = make_device(VIPER, persistence)
    try:
        device.set_charge_colour(-1, 300, 128)
        assert fake.state.led_rgb[3] == (0, 255, 128)
    finally:
        device.close()


# -- the daemon's allowlist -------------------------------------------------

def test_the_daemon_offers_and_guards_the_charge_calls(persistence):
    fakes = [FakeRazerDevice(VIPER, 'Razer Viper Ultimate (Wireless)'),
             FakeRazerDevice(SE, 'Razer Viper V3 Pro SE (Wired)')]
    service = DaemonService(backend=FakeHidBackend(fakes), persistence=persistence,
                            enable_effects=False)
    service.start()
    try:
        serials = {device['name']: device['serial'] for device in service.rpc_list_devices()}
        for method in ('set_charge_effect', 'set_charge_colour'):
            assert method in DEVICE_METHODS

        viper = serials['Razer Viper Ultimate (Wireless)']
        service.rpc_call(viper, 'set_charge_effect', [1])
        service.rpc_call(viper, 'set_charge_colour', [10, 20, 30])
        assert fakes[0].state.charge_type == 1
        assert fakes[0].state.led_rgb[3] == (10, 20, 30)
        with pytest.raises(RpcError) as raised:
            service.rpc_call(viper, 'set_charge_effect', [2])
        assert raised.value.code == INVALID_PARAMS

        se = serials['Razer Viper V3 Pro SE (Wired)']
        for method, args in (('set_charge_effect', [1]),
                             ('set_charge_colour', [10, 20, 30])):
            with pytest.raises(RpcError) as raised:
                service.rpc_call(se, method, args)
            assert raised.value.code == NOT_SUPPORTED
    finally:
        service.stop()
