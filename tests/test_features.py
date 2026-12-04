"""The capability registry for what upstream OpenRazer does not declare."""
from __future__ import annotations

import pytest

from openrazer_win.devices.features import (
    ACCESS_LEVELS, FEATURES, Feature, pids, supports,
)

from .conftest import make_device


def test_every_feature_says_what_it_is_and_how_we_know():
    for name, feature in FEATURES.items():
        assert isinstance(feature, Feature), name
        assert feature.pids, name
        assert feature.access in ACCESS_LEVELS, name
        assert feature.evidence, name
        assert all(type(pid) is int and 0 < pid <= 0xFFFF for pid in feature.pids), name


def test_the_registry_holds_the_tables_moved_out_of_the_device_layer():
    assert pids('sensor') == frozenset({0x00E2, 0x00E3, 0x00DE, 0x00DF})
    assert pids('onboard_buttons') == frozenset({0x0099, 0x007A, 0x007B})


def test_a_pid_is_offered_only_what_it_was_checked_for():
    assert supports('sensor', 0x00DE) is True
    assert supports('sensor', 0x00DF) is True
    assert supports('sensor', 0x0078) is False
    assert supports('onboard_buttons', 0x007A) is True
    assert supports('onboard_buttons', 0x00DE) is False


@pytest.mark.parametrize('call', [lambda: supports('sensorr', 0x00DE),
                                  lambda: pids('sensorr')])
def test_an_unknown_feature_is_an_error_not_a_no(call):
    with pytest.raises(KeyError, match='sensorr'):
        call()


def test_a_bad_access_level_is_refused():
    with pytest.raises(ValueError):
        Feature(pids=frozenset({0x1234}), access='sometimes', evidence='none')


@pytest.mark.parametrize('pid', sorted(pids('sensor')))
def test_the_device_layer_asks_the_registry_about_the_sensor(persistence, pid):
    device, _fake = make_device(pid, persistence)
    try:
        assert device.capabilities()['sensor'] is not None
    finally:
        device.close()


@pytest.mark.parametrize('pid', sorted(pids('onboard_buttons')))
def test_the_device_layer_asks_the_registry_about_the_buttons(persistence, pid):
    device, _fake = make_device(pid, persistence)
    try:
        assert device.capabilities()['onboard_buttons'] is True
    finally:
        device.close()
