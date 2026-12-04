"""Capabilities this port adds that upstream OpenRazer has no method for.

The generated device database declares what upstream's device classes do
(``METHODS``) and the transpiled recipes carry the kernel driver's per-product
switches, so a capability found in either needs no entry here.  The features
below are in neither: they were reverse-engineered for this port, which makes
the product ids listed for each one the only evidence that a device has it.
Absence from a feature means "not checked yet", not "does not have it" -- the
commands tend to answer on more devices than anyone has tried them on.
"""
from __future__ import annotations

from dataclasses import dataclass

#: What a feature's ``access`` may say.
ACCESS_LEVELS = frozenset({'read', 'write', 'read-write'})


@dataclass(frozen=True)
class Feature:
    """One capability, the product ids it has been checked on, and how we know."""

    #: Product ids the feature has been checked on, on real hardware or in a
    #: capture of Razer's own software (Synapse, or ClickSync replaying it).
    pids: frozenset
    #: What may be done with it: 'read', 'write' or 'read-write'.
    access: str
    #: Where the bytes and the check on a device come from.
    evidence: str

    def __post_init__(self) -> None:
        # A set given here would stay mutable behind the frozen attribute, and
        # pids() hands it out: copy it so nothing can add a device later.
        object.__setattr__(self, 'pids', frozenset(self.pids))
        if not self.pids:
            raise ValueError('a feature needs at least one product id')
        for pid in self.pids:
            if type(pid) is not int or not 0 < pid <= 0xFFFF:
                raise ValueError('product id {0!r} is not a 16-bit id'.format(pid))
        if self.access not in ACCESS_LEVELS:
            raise ValueError('access is one of {0}, not {1!r}'.format(
                ', '.join(sorted(ACCESS_LEVELS)), self.access))


#: Feature name -> what it is and which product ids have it.  Names match the
#: key the capability report uses for the feature.
FEATURES = {
    # Class 0x0B rotation and lift-off distances; see protocol/sensor.py.  The
    # Basilisk V4 Pro's bytes are in the reporter's Synapse capture (issue #31);
    # the SE's were read and written on the mouse itself.  ClickSync's matrix
    # marks the Viper V3 Pro and Viper V4 Pro for tracking and angle, and its
    # class 0x0B builders are the same ones used here.
    'sensor': Feature(
        pids=frozenset({
            0x00E2,  # Basilisk V4 Pro, on the cable
            0x00E3,  # Basilisk V4 Pro, on its receiver
            0x00C0,  # Viper V3 Pro, on the cable (ClickSync)
            0x00C1,  # Viper V3 Pro, on its receiver (ClickSync)
            0x00DE,  # Viper V3 Pro SE, on the cable
            0x00DF,  # Viper V3 Pro SE, on its receiver
            0x00E5,  # Viper V4 Pro, on the cable (ClickSync)
            0x00E6,  # Viper V4 Pro, on its receiver (ClickSync)
        }),
        access='read-write',
        evidence='Synapse capture of a Basilisk V4 Pro (issue #31); '
                 'read and written on a Viper V3 Pro SE; ClickSync captures '
                 'the same class 0x0B commands on the Viper V3 Pro and Viper V4 Pro'),
    # Class 0x0B lift-off distances without the rotation: the state, lift and
    # configuration commands of protocol/sensor.py.  ClickSync's matrix marks
    # the DeathAdder V3 Pro and DeathAdder V3 HyperSpeed for smart tracking
    # and not angle, and its builders are the same class 0x0B commands used
    # here; none of them has been checked on this port's hardware.
    'sensor_tracking': Feature(
        pids=frozenset({
            0x00B6,  # DeathAdder V3 Pro, on the cable (ClickSync)
            0x00B7,  # DeathAdder V3 Pro, on its receiver (ClickSync)
            0x00C2,  # DeathAdder V3 Pro, on the cable (alternate id, ClickSync)
            0x00C3,  # DeathAdder V3 Pro, on its receiver (alternate id, ClickSync)
            0x00C4,  # DeathAdder V3 HyperSpeed, on the cable (ClickSync)
            0x00C5,  # DeathAdder V3 HyperSpeed, on its receiver (ClickSync)
        }),
        access='read-write',
        evidence="ClickSync's matrix marks the DeathAdder V3 Pro and DeathAdder V3 "
                 'HyperSpeed ids for smart tracking, and its class 0x0B builders match '
                 "the ones used here; not checked on this port's hardware"),
    # Class 0x0B dynamic sensitivity: whether the sensor speeds up with
    # movement, and how; see protocol/sensor.py.  The bytes were read out of
    # Synapse on a Viper V3 Pro SE; ClickSync's matrix marks the Viper V3 Pro
    # and Viper V4 Pro for it and uses the same class 0x0B commands.
    'dynamic_sensitivity': Feature(
        pids=frozenset({
            0x00C0,  # Viper V3 Pro, on the cable (ClickSync)
            0x00C1,  # Viper V3 Pro, on its receiver (ClickSync)
            0x00DE,  # Viper V3 Pro SE, on the cable
            0x00DF,  # Viper V3 Pro SE, on its receiver
            0x00E5,  # Viper V4 Pro, on the cable (ClickSync)
            0x00E6,  # Viper V4 Pro, on its receiver (ClickSync)
        }),
        access='read-write',
        evidence='ClickSync capture of Synapse on a Viper V3 Pro SE (class 0x0B); '
                 'its matrix and builders cover the Viper V3 Pro and Viper V4 Pro'),
    # REP4 onboard button memory; see protocol/buttons.py.  The Viper
    # Ultimate's four side buttons all reach Windows as back and forward, so
    # only its onboard bindings can tell the right-hand pair from the left
    # (issue #24, checked by its reporter).  The V3 Pro SE was read and written
    # on the mouse: eight buttons, both layers, profile 1.
    'onboard_buttons': Feature(
        pids=frozenset({
            0x0099,  # Basilisk V3
            0x007A,  # Viper Ultimate, on the cable
            0x007B,  # Viper Ultimate, on its receiver
            0x00DE,  # Viper V3 Pro SE, on the cable
            0x00DF,  # Viper V3 Pro SE, on its receiver
        }),
        access='read-write',
        evidence='Read and written on a Basilisk V3, a Viper Ultimate and a '
                 'Viper V3 Pro SE (issue #24)'),
}


def pids(feature: str) -> frozenset:
    """The product ids `feature` has been checked on."""
    try:
        return FEATURES[feature].pids
    except KeyError:
        raise KeyError('unknown feature {0!r}'.format(feature)) from None


def supports(feature: str, pid: int) -> bool:
    """Whether product id `pid` has been checked for `feature`."""
    return pid in pids(feature)


def allows(feature: str, pid: int, access: str) -> bool:
    """Whether `pid` may be used with `access`, ``'read'`` or ``'write'``.

    ``supports`` says the device has the feature at all; this says the kind of
    use was among what has been checked on it.
    """
    if access not in ('read', 'write'):
        raise ValueError("access is 'read' or 'write', not {0!r}".format(access))
    entry = FEATURES[feature]
    if pid not in entry.pids:
        return False
    return entry.access == 'read-write' or entry.access == access
