# SPDX-FileCopyrightText: 2015-present William Schoenell <wschoenell@gmail.com>
# SPDX-License-Identifier: GPL-2.0-or-later
"""AAG Cloud Watcher weather station read from the single-line data file
(Boltwood Cloud Sensor II format) written by the AAG software."""

import datetime
import math
import time

import requests
import urllib3
from chimera.core.lock import lock
from chimera.instruments.weatherstation import WeatherStationBase
from chimera.interfaces.weatherstation import (
    WeatherHumidity,
    WeatherRain,
    WeatherSafety,
    WeatherTemperature,
    WeatherTransparency,
    WeatherWind,
)

KMH_TO_MS = 1 / 3.6
MPH_TO_MS = 0.44704

#: sky transparency (%) for each Boltwood cloud-condition code
#: (0 = unknown, 1 = clear, 2 = cloudy, 3 = very cloudy); same steps the
#: serial driver derives from its sky-temperature limits.
TRANSPARENCY = {0: float("nan"), 1: 100.0, 2: 33.0, 3: 0.0}

#: Boltwood writes +/-999.9 style sentinels when a sensor is saturated
_INVALID = 998.0


def _temp_c(value: float, unit: str) -> float:
    if abs(value) >= _INVALID:
        return float("nan")
    if unit == "F":
        return (value - 32.0) * 5.0 / 9.0
    return value


def parse_sld_line(line: str) -> dict:
    """
    Parse one Boltwood Cloud Sensor II single-line-data record.

    Example (as written by the AAG software at LNA)::

        2026-07-13 21:25:26.26 C K  -27.9    5.3    5.3    0.0  10    0.0   0 0 0 00003 046216,89266 1 1 1 1 0 0

    Fields: date, time, temperature unit (C/F), wind unit (K=km/h, M=mph,
    m=m/s), sky temperature, ambient temperature, sensor temperature, wind
    speed, humidity (%), dew point, heater (%), rain flag, wet flag, seconds
    since the last valid data, now() in days (locale decimal!), cloud /
    wind / rain / daylight condition codes, roof-close flag, alert flag.
    """
    fields = line.split()
    if len(fields) != 21:
        raise ValueError(f"expected 21 fields in SLD line, got {len(fields)}: {line!r}")

    temp_unit = fields[2]
    wind_unit = fields[3]
    wind = float(fields[7])
    if wind < 0 or wind >= _INVALID:  # negative values are error sentinels
        wind = float("nan")
    elif wind_unit == "K":
        wind *= KMH_TO_MS
    elif wind_unit == "M":
        wind *= MPH_TO_MS

    return {
        "timestamp": f"{fields[0]} {fields[1]}",
        "sky_temperature": _temp_c(float(fields[4]), temp_unit),
        "temperature": _temp_c(float(fields[5]), temp_unit),
        "sensor_temperature": _temp_c(float(fields[6]), temp_unit),
        "wind_speed": wind,  # m/s
        "humidity": float(fields[8]),
        "dew_point": _temp_c(float(fields[9]), temp_unit),
        "heater": float(fields[10]),
        "rain_flag": int(fields[11]),
        "wet_flag": int(fields[12]),
        "since": int(fields[13]),  # seconds since last valid data at write time
        "cloud_condition": int(fields[15]),
        "wind_condition": int(fields[16]),
        "rain_condition": int(fields[17]),
        "daylight_condition": int(fields[18]),
        "roof_close": int(fields[19]),
        "alert": int(fields[20]),
    }


class AAGCloudWatcherSLD(
    WeatherStationBase,
    WeatherTemperature,
    WeatherHumidity,
    WeatherWind,
    WeatherRain,
    WeatherTransparency,
    WeatherSafety,
):
    """
    AAG Cloud Watcher read through the "single line data" file the AAG
    software continuously (re)writes in Boltwood Cloud Sensor II format
    (``AAG_SLD.dat``), fetched over HTTP(S) or from a local path. This works
    from any machine that can reach the file, with no serial port or
    Windows COM access needed.

    Freshness: the file's embedded clock may be in local time, so it is not
    compared against ours. Instead, the moment we first see a line with a
    new timestamp becomes the measurement-time anchor (minus the "seconds
    since good data" field); if the file stops being rewritten, the anchor
    ages and the station goes stale naturally.
    """

    __config__ = {
        "model": "AAGWare Cloud Watcher (single-line data file)",
        # http(s):// URL or local filesystem path of AAG_SLD.dat
        "url": "http://localhost/AAG_SLD.dat",
        "check_interval": 30,  # in seconds
        "request_timeout": 30,  # in seconds
        "verify_ssl": True,
        "max_data_age": 300,  # seconds before is_safe_to_open() says no
        # The Boltwood line always carries humidity/wind/dew-point fields,
        # even on units WITHOUT those optional sensors (the software then
        # writes constants). Disable the absent ones so consumers see NaN
        # ("not measured") instead of trusting bogus numbers.
        "use_humidity": True,
        "use_wind": True,
        "use_dew_point": True,
    }

    def __init__(self):
        WeatherStationBase.__init__(self)
        self._last_check = 0.0
        self._data = None
        self._anchor = None  # UTC datetime we first saw the current timestamp

    def __start__(self):
        self.set_hz(1.0 / self["check_interval"])

    def _fetch(self) -> str:
        """Return the raw single-line record from the URL or local path."""
        url = self["url"]
        self.log.debug(f"Reading AAG single-line data from {url}...")
        if url.startswith(("http://", "https://")):
            if not self["verify_ssl"]:
                urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)
            response = requests.get(
                url, timeout=self["request_timeout"], verify=self["verify_ssl"]
            )
            response.raise_for_status()
            return response.text.strip()
        with open(url) as f:
            return f.read().strip()

    @lock
    def _check(self) -> bool:
        if (
            self._data is not None
            and time.time() < self._last_check + self["check_interval"]
        ):
            return True

        try:
            data = parse_sld_line(self._fetch())
        except (requests.RequestException, OSError, ValueError) as e:
            self.log.error(f"Error reading AAG data from {self['url']}: {e}")
            return False

        # anchor the measurement time only when the record actually changes,
        # so a frozen file goes stale instead of looking forever fresh
        if self._data is None or data["timestamp"] != self._data["timestamp"]:
            self._anchor = datetime.datetime.now(datetime.UTC)
        self._data = data
        self._last_check = time.time()
        return True

    def control(self) -> bool:
        self._check()
        return True

    def _value(self, key: str) -> float:
        self._check()
        if self._data is None:
            return float("nan")
        return float(self._data[key])

    def _measurement_time(self) -> datetime.datetime | None:
        self._check()
        if self._data is None or self._anchor is None:
            return None
        return self._anchor - datetime.timedelta(seconds=self._data["since"])

    def get_last_measurement_time(self) -> str | None:
        """
        UTC time of the last measurement as a FITS format string
        ("YYYY-MM-DDThh:mm:ss.sss").
        """
        last = self._measurement_time()
        if last is None:
            return None
        return last.strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3]

    def temperature(self) -> float:
        return self._value("temperature")

    def dew_point(self) -> float:
        if not self["use_dew_point"]:
            return float("nan")
        return self._value("dew_point")

    def humidity(self) -> float:
        if not self["use_humidity"]:
            return float("nan")
        return self._value("humidity")

    def wind_speed(self) -> float:
        if not self["use_wind"]:
            return float("nan")
        return self._value("wind_speed")

    def wind_direction(self) -> float:
        """The AAG Cloud Watcher has no wind vane."""
        return float("nan")

    def rain_rate(self) -> float:
        """
        The AAG Cloud Watcher reports a unitless rain frequency, not a
        precipitation rate, so no rate in mm/h is available.
        """
        return float("nan")

    def is_raining(self) -> bool:
        self._check()
        if self._data is None:
            return False
        return self._data["rain_condition"] > 1 or self._data["rain_flag"] == 1

    def sky_temperature(self) -> float:
        """
        The sky temperature in Celsius as written by the AAG software
        (already corrected for the ambient temperature).
        """
        return self._value("sky_temperature")

    def sky_transparency(self) -> float:
        self._check()
        if self._data is None:
            return float("nan")
        return TRANSPARENCY[self._data["cloud_condition"]]

    def is_safe_to_open(self) -> bool:
        """
        Safe when the data is fresh (younger than ``max_data_age``) and the
        AAG software raises neither the roof-close nor the alert flag.
        """
        last = self._measurement_time()
        if last is None:
            return False
        age = (datetime.datetime.now(datetime.UTC) - last).total_seconds()
        if age > self["max_data_age"]:
            return False
        return self._data["roof_close"] == 0 and self._data["alert"] == 0

    def get_metadata(self, request):
        # Return the overridden metadata, if any, untouched.
        md = self.get_metadata_override(request)
        if md is not None:
            return md
        md = super().get_metadata(request)
        sky_temp = self.sky_temperature()
        if not math.isnan(sky_temp):
            md.append(
                (
                    "SKYTEMP",
                    round(sky_temp, 2),
                    "[deg_C] Corrected sky temperature",
                )
            )
        return md


if __name__ == "__main__":
    weather = AAGCloudWatcherSLD()
    for keyword, value, comment in weather.get_metadata(None):
        print(f"{keyword:8s} = {value} / {comment}")
