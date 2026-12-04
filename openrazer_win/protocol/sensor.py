"""A mouse's sensor settings: its rotation, lift-off distances and dynamic
sensitivity.

Class 0x0B of the control protocol.  Upstream OpenRazer does not implement it;
what is here was read out of a capture of Synapse setting up a Basilisk V4 Pro
(issue #31), and agrees with razerqdhid's notes on the Basilisk V3 and with
two other projects' on mice with the same generation of sensor (freenapse,
rztray), which also give the ranges and the reads.  The dynamic sensitivity
commands were read out of a ClickSync capture of Synapse on a Viper V3 Pro SE.
"""
from __future__ import annotations

from typing import Optional, Tuple

from .report import RazerReport

COMMAND_CLASS = 0x0B

#: Commands that set; the read of each is the same with 0x80 added.
STATE, CONFIG, LIFT, ROTATION = 0x03, 0x05, 0x0B, 0x14

#: Dynamic sensitivity: whether the sensor speeds up with movement, and how.
#: Its writes are 0x10 and 0x11; their reads are the same with 0x80 added.
SENSITIVITY_STATE, SENSITIVITY_MODE = 0x10, 0x11

#: How long the arguments of each command are, as Synapse sends them.
SIZES = {STATE: 0x03, CONFIG: 0x0A, LIFT: 0x04, ROTATION: 0x03,
         SENSITIVITY_STATE: 0x02, SENSITIVITY_MODE: 0x02}

#: The first two arguments of the distance commands: no surface of its own,
#: and the sensor's id.
HEADER = bytes((0x00, 0x04))

#: Kept by the mouse, not just until it is switched off.
VARSTORE = 0x01

#: Lift modes: one distance for both, and one for each.
MODE_SYMMETRIC, MODE_ASYMMETRIC = 0x01, 0x04

#: The dynamic sensitivity modes, as Synapse names them.
SENSITIVITY_MODES = {'classic': 0x00, 'natural': 0x01, 'jump': 0x02}
_SENSITIVITY_MODE_NAMES = {value: name for name, value in SENSITIVITY_MODES.items()}

#: What Synapse offers, inclusive.  Distances are levels, not millimetres,
#: but for the symmetric one, which is 1 to 3 mm.
ROTATION_RANGE = (-44, 44)
DISTANCE_RANGE = (1, 3)
LIFT_OFF_RANGE = (2, 26)
LANDING_RANGE = (1, 25)


def _within(value, limits: Tuple[int, int], what: str) -> int:
    number = int(value)
    low, high = limits
    if not low <= number <= high:
        raise ValueError('{0} is {1} to {2}, not {3!r}'.format(what, low, high, value))
    return number


def rotation_args(degrees) -> bytes:
    """Rotated by `degrees`; 0 is how the mouse comes."""
    degrees = _within(degrees, ROTATION_RANGE, 'sensor rotation')
    return bytes((VARSTORE, 0x01, degrees & 0xFF))


def sensitivity_state_args(enabled) -> bytes:
    """The switch as Synapse sends it: the profile, then on or off.

    A bool, or 0 or 1: anything else would be sent as whatever Python calls
    true, and the string ``'false'`` is a true one.
    """
    if type(enabled) is bool:
        value = int(enabled)
    elif type(enabled) is int and enabled in (0, 1):
        value = enabled
    else:
        raise ValueError('dynamic sensitivity is on or off, not {0!r}'.format(enabled))
    return bytes((VARSTORE, value))


def sensitivity_mode_args(mode) -> bytes:
    """The mode as Synapse sends it: the profile, then the mode's byte."""
    return bytes((VARSTORE, sensitivity_mode(mode)))


def sensitivity_mode(mode) -> int:
    """The byte for a mode given by name or number.

    A name in any case, or the byte itself; int() would also take a float or
    a bool the caller did not mean as a mode.
    """
    if isinstance(mode, str):
        value = SENSITIVITY_MODES.get(mode.lower())
    elif type(mode) is int and mode in SENSITIVITY_MODES.values():
        value = mode
    else:
        value = None
    if value not in SENSITIVITY_MODES.values():
        raise ValueError('dynamic sensitivity mode is one of {0}, not {1!r}'.format(
            ', '.join(SENSITIVITY_MODES), mode))
    return value


def distance_steps(distance) -> list:
    """``(command, arguments)`` for one distance, lifting and landing alike."""
    distance = _within(distance, DISTANCE_RANGE, 'lift-off distance')
    return [(STATE, HEADER + b'\x01'),
            (LIFT, HEADER + bytes((MODE_SYMMETRIC, distance - 1)))]


def cutoff_steps(lift_off, landing) -> list:
    """``(command, arguments)`` for a distance each, in Synapse's order."""
    lift_off = _within(lift_off, LIFT_OFF_RANGE, 'lift-off distance')
    landing = _within(landing, LANDING_RANGE, 'landing distance')
    if landing >= lift_off:
        raise ValueError('the landing distance ({0}) has to be below the lift-off distance '
                         '({1})'.format(landing, lift_off))
    return [(STATE, HEADER + b'\x01'),
            (LIFT, HEADER + bytes((MODE_ASYMMETRIC, 0x00))),
            (CONFIG, HEADER + bytes((lift_off - 1, landing - 1)))]


def request(command: int, args: bytes) -> RazerReport:
    """One command as a report; `command` with 0x80 added reads."""
    report = RazerReport(COMMAND_CLASS, command, SIZES[command & 0x7F])
    report.set_arguments(0, args)
    return report


def read_sensitivity_state(args: bytes) -> bool:
    """Whether the switch is on, from the arguments of its read."""
    return bool(args[1])


def read_sensitivity_mode(args: bytes) -> Optional[str]:
    """The mode's name from the arguments of its read; None if it is not one."""
    return _SENSITIVITY_MODE_NAMES.get(args[1])


def read_rotation(args: bytes) -> int:
    """Degrees, from the arguments of the rotation's read; 0 when it is off."""
    if not args[1]:
        return 0
    return args[2] - 0x100 if args[2] & 0x80 else args[2]


def read_lift(args: bytes) -> Tuple[int, int]:
    """``(mode, value)`` from the arguments of the lift mode's read."""
    return args[2], args[3]


def read_cutoff(args: bytes) -> Optional[Tuple[int, int]]:
    """``(lift_off, landing)`` from the arguments of the distances' read.

    The reply has a byte of its own before the two, which the write does not.
    None when they are not distances Synapse would have set.
    """
    lift_off, landing = args[3] + 1, args[4] + 1
    if not (LIFT_OFF_RANGE[0] <= lift_off <= LIFT_OFF_RANGE[1]
            and LANDING_RANGE[0] <= landing < lift_off):
        return None
    return lift_off, landing
