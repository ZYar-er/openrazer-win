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

    #: Product ids the feature has been read and/or written on real hardware.
    pids: frozenset
    #: What may be done with it: 'read', 'write' or 'read-write'.
    access: str
    #: Where the bytes and the check on a device come from.
    evidence: str

    def __post_init__(self) -> None:
        if self.access not in ACCESS_LEVELS:
            raise ValueError('access is one of {0}, not {1!r}'.format(
                ', '.join(sorted(ACCESS_LEVELS)), self.access))


#: Feature name -> what it is and which product ids have it.  Names match the
#: key the capability report uses for the feature.
FEATURES = {
    # Class 0x0B rotation and lift-off distances; see protocol/sensor.py.  The
    # Basilisk V4 Pro's bytes are in the reporter's Synapse capture (issue #31);
    # the SE's were read and written on the mouse itself.
    'sensor': Feature(
        pids=frozenset({
            0x00E2,  # Basilisk V4 Pro, on the cable
            0x00E3,  # Basilisk V4 Pro, on its receiver
            0x00DE,  # Viper V3 Pro SE, on the cable
            0x00DF,  # Viper V3 Pro SE, on its receiver
        }),
        access='read-write',
        evidence='Synapse capture and a read-back on the mouse (issue #31)'),
    # REP4 onboard button memory; see protocol/buttons.py.  The Viper
    # Ultimate's four side buttons all reach Windows as back and forward, so
    # only its onboard bindings can tell the right-hand pair from the left
    # (issue #24, checked by its reporter).
    'onboard_buttons': Feature(
        pids=frozenset({
            0x0099,  # Basilisk V3
            0x007A,  # Viper Ultimate, on the cable
            0x007B,  # Viper Ultimate, on its receiver
        }),
        access='read-write',
        evidence='Read and written on a Basilisk V3 and a Viper Ultimate (issue #24)'),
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
