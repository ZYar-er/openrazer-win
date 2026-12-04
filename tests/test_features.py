"""The capability registry for what upstream OpenRazer does not declare."""
from __future__ import annotations

import pytest

from openrazer_win.devices.features import (
    ACCESS_LEVELS, FEATURES, Feature, allows, pids, supports,
)
from openrazer_win.devices.recipes import NotSupported

from .conftest import make_device


def test_every_feature_says_what_it_is_and_how_we_know():
    for name, feature in FEATURES.items():
        assert isinstance(feature, Feature), name
        assert feature.pids, name
        assert feature.access in ACCESS_LEVELS, name
        assert feature.evidence, name
        assert all(type(pid) is int and 0 < pid <= 0xFFFF for pid in feature.pids), name


def test_the_registry_holds_the_tables_moved_out_of_the_device_layer():
    assert pids('sensor') == frozenset({
        0x00C0, 0x00C1, 0x00DE, 0x00DF, 0x00E2, 0x00E3, 0x00E5, 0x00E6})
    assert pids('sensor_tracking') == frozenset({
        0x00B6, 0x00B7, 0x00C2, 0x00C3, 0x00C4, 0x00C5})
    assert pids('dynamic_sensitivity') == frozenset({
        0x00C0, 0x00C1, 0x00DE, 0x00DF, 0x00E5, 0x00E6})
    assert pids('onboard_buttons') == frozenset({0x0099, 0x007A, 0x007B, 0x00DE, 0x00DF})


def test_a_pid_is_offered_only_what_it_was_checked_for():
    assert supports('sensor', 0x00DE) is True
    assert supports('sensor', 0x00DF) is True
    assert supports('sensor', 0x0078) is False
    assert supports('onboard_buttons', 0x007A) is True
    assert supports('onboard_buttons', 0x00DE) is True
    assert supports('onboard_buttons', 0x0078) is False


def test_allows_says_what_may_be_done():
    assert allows('sensor', 0x00DE, 'read') is True
    assert allows('sensor', 0x00DE, 'write') is True
    assert allows('sensor', 0x0078, 'read') is False
    with pytest.raises(ValueError):
        allows('sensor', 0x00DE, 'delete')


def test_a_set_of_pids_is_copied_and_checked():
    given = {0x1234}
    feature = Feature(pids=given, access='read', evidence='test')
    given.add(0x5678)
    assert feature.pids == frozenset({0x1234})
    with pytest.raises(ValueError):
        Feature(pids=frozenset({0x10000}), access='read', evidence='test')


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


@pytest.mark.parametrize('pid', sorted(pids('sensor_tracking')))
def test_the_device_layer_reports_tracking_without_rotation(persistence, pid):
    device, _fake = make_device(pid, persistence)
    try:
        found = device.capabilities()['sensor']
        assert found is not None
        assert found['rotation'] is None
    finally:
        device.close()


@pytest.mark.parametrize('pid', sorted(pids('onboard_buttons')))
def test_the_device_layer_asks_the_registry_about_the_buttons(persistence, pid):
    device, _fake = make_device(pid, persistence)
    try:
        assert device.capabilities()['onboard_buttons'] is True
    finally:
        device.close()


@pytest.mark.parametrize('pid', sorted(pids('dynamic_sensitivity')))
def test_the_device_layer_asks_the_registry_about_dynamic_sensitivity(persistence, pid):
    device, _fake = make_device(pid, persistence)
    try:
        assert device.capabilities()['dynamic_sensitivity'] == {
            'modes': ['classic', 'natural', 'jump']}
    finally:
        device.close()


def test_the_device_layer_asks_the_registry_not_a_copy(persistence, monkeypatch):
    entry = FEATURES['sensor']
    monkeypatch.setitem(FEATURES, 'sensor', Feature(
        pids=frozenset({0x00E2}), access=entry.access, evidence=entry.evidence))
    device, _fake = make_device(0x00DE, persistence)
    try:
        assert device.capabilities()['sensor'] is None
        with pytest.raises(NotSupported):
            device.get_sensor()
    finally:
        device.close()
