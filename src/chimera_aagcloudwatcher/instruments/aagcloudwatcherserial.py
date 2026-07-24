# SPDX-FileCopyrightText: 2015-present William Schoenell <wschoenell@gmail.com>
# SPDX-License-Identifier: GPL-2.0-or-later
"""AAG Cloud Watcher weather station connected directly over a serial port."""

import datetime
import math

import serial
from chimera.instruments.weatherstation import WeatherStationBase
from chimera.interfaces.weatherstation import (
    WeatherTemperature,
    WeatherTransparency,
)


class AAGCloudWatcherSerial(
    WeatherStationBase, WeatherTemperature, WeatherTransparency
):
    __config__ = {
        "model": "AAGWare Cloud Watcher",
        "device": "/dev/ttyS0",
        # Temperature correction coefficients:
        "k1": 33,
        "k2": 0,
        "k3": 4,
        "k4": 100,
        "k5": 100,
        # sky condition limits
        "limit_clear": -25,
        "limit_cloudy": -20,
        "limit_overcast": 30,
        # rain limits
        "limit_dry": 2300,
        "limit_wet": 1700,
        "limit_rain": 400,
        # luminosity limits
        "limit_dark": 2100,
        "limit_light": 6,
        "limit_verylight": 0,
    }

    def __init__(self):
        WeatherStationBase.__init__(self)
        self._serial = None

        # Temperatures of IR sensor and IR measurement are converted to degC
        #   by dividing by 100.
        #
        # A! - Device name
        # B! - Firmware version
        # K! - serial number
        # T! - Ambient temperature (/100 to get value)
        # S! - IR sky temperature (/100 to get value)
        # E! - Rain frequency (2560=dry, <2560=wet, single drop = 2300)
        # C! - LDR voltage + Rain sensor temp (!4=1022 = dark, !4=11 = bright
        #      - around sunset starts to increase, seen from home)
        # D! - Device errors

        self._cmds = (b"T!", b"E!", b"S!", b"C!")
        self._rets = (b"!2", b"!R", b"!1", b"!6")
        self._data = {cmd: [] for cmd in self._cmds}
        self._data_update = {cmd: None for cmd in self._cmds}

    def __start__(self):
        """
        Start AAG Cloud Watcher serial connection
        """
        self.log.debug("Starting AAGCloudWatcherSerial")
        self.open()

    def __stop__(self):
        if self._serial is not None:
            self._serial.close()

    def open(self):
        self._serial = serial.Serial(
            self["device"],
            baudrate=9600,
            bytesize=8,
            parity="N",
            stopbits=1,
            timeout=1,
        )
        self._serial.flush()
        self.set_hz(1 / 60.0)

    def control(self):
        for cmd, ret in zip(self._cmds, self._rets):
            self._serial.write(cmd)
            lines = self._serial.readlines()
            if not lines:
                self.log.warning(f'No answer to command "{cmd}".')
                continue
            line = lines[-1]
            if line[:2] == ret:
                self.log.debug(f'Updating {cmd}: "{line}"')
                self._data[cmd] = [int(v[1:]) for v in line[2:].split(b"!")]
                self._data_update[cmd] = datetime.datetime.now(datetime.UTC)
            else:
                self.log.warning(
                    f'Unexpected return of "{cmd}": "{line}". '
                    f'Expected was: "{ret}", got "{line[:2]}"'
                )
        self.log.debug("Control done.")
        return True

    def get_last_measurement_time(self):
        updates = [t for t in self._data_update.values() if t is not None]
        if not updates:
            return None
        return max(updates).strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3]

    def temperature(self):
        """
        Returns the ambient temperature in Celsius.
        """
        return self._data[b"T!"][0] / 100.0

    def dew_point(self):
        """
        The AAG Cloud Watcher serial protocol has no humidity sensor, so the
        dew point cannot be computed.
        """
        return float("nan")

    def sky_temperature(self):
        """
        Returns the uncorrected IR sky temperature in Celsius.
        """
        return self._data[b"S!"][0] / 100.0

    def sky_temperature_corrected(self):
        """
        Returns the IR sky temperature in Celsius, corrected for the ambient
        temperature using the k1-k5 coefficients.
        """
        sky_temp = self.sky_temperature()
        amb_temp = self.temperature()
        correction = (self["k1"] / 100.0) * (amb_temp - self["k2"] / 10.0) + (
            self["k3"] / 100.0
        ) * math.exp(self["k4"] / 1000.0 * amb_temp) ** (self["k5"] / 100.0)
        return sky_temp - correction

    def sky_transparency(self):
        sky_temp = self.sky_temperature_corrected()
        if sky_temp < self["limit_clear"]:
            return 100.0
        elif sky_temp < self["limit_overcast"]:
            return 33.0
        else:
            return 0.0

    def get_metadata(self, request):
        # Return the overridden metadata, if any, untouched.
        md = self.get_metadata_override(request)
        if md is not None:
            return md
        md = super().get_metadata(request)
        md.append(
            (
                "SKYTEMP",
                round(self.sky_temperature_corrected(), 2),
                "[deg_C] Corrected sky temperature",
            )
        )
        return md
