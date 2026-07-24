# SPDX-FileCopyrightText: 2015-present William Schoenell <wschoenell@gmail.com>
# SPDX-License-Identifier: GPL-2.0-or-later
import datetime
import math

import pytest

from chimera_aagcloudwatcher.instruments.aagcloudwatchersld import (
    AAGCloudWatcherSLD,
    parse_sld_line,
)

# real line captured from the LNA AAG station
LINE = (
    "2026-07-13 21:25:26.26 C K  -27.9    5.3    5.3    0.0  10    0.0"
    "   0 0 0 00003 046216,89266 1 1 1 1 0 0"
)


def make_station(line=LINE, monkeypatch=None, mp=None):
    ws = AAGCloudWatcherSLD()
    ws._fetch = lambda: line
    assert ws._check() is True
    return ws


@pytest.fixture
def weatherstation():
    return make_station()


def test_parse_line():
    data = parse_sld_line(LINE)
    assert data["timestamp"] == "2026-07-13 21:25:26.26"
    assert data["sky_temperature"] == -27.9
    assert data["temperature"] == 5.3
    assert data["wind_speed"] == 0.0
    assert data["humidity"] == 10.0
    assert data["dew_point"] == 0.0
    assert data["since"] == 3
    assert data["cloud_condition"] == 1
    assert data["roof_close"] == 0
    assert data["alert"] == 0


def test_parse_rejects_short_line():
    with pytest.raises(ValueError):
        parse_sld_line("2026-07-13 21:25:26.26 C K -27.9")


def test_features(weatherstation):
    assert weatherstation.features("WeatherTemperature")
    assert weatherstation.features("WeatherHumidity")
    assert weatherstation.features("WeatherWind")
    assert weatherstation.features("WeatherRain")
    assert weatherstation.features("WeatherTransparency")
    assert weatherstation.features("WeatherSafety")
    assert not weatherstation.features("WeatherPressure")


def test_readings(weatherstation):
    assert weatherstation.temperature() == 5.3
    assert weatherstation.humidity() == 10.0
    assert weatherstation.wind_speed() == 0.0
    assert weatherstation.dew_point() == 0.0
    assert weatherstation.sky_temperature() == -27.9
    assert math.isnan(weatherstation.wind_direction())
    assert math.isnan(weatherstation.rain_rate())
    assert not weatherstation.is_raining()


def test_sky_transparency_mapping(weatherstation):
    assert weatherstation.sky_transparency() == 100.0  # clear
    cloudy = make_station(LINE.replace(" 1 1 1 1 0 0", " 2 1 1 1 0 0"))
    assert cloudy.sky_transparency() == 33.0
    overcast = make_station(LINE.replace(" 1 1 1 1 0 0", " 3 1 1 1 1 1"))
    assert overcast.sky_transparency() == 0.0


def test_fahrenheit_and_mph_conversion():
    line = LINE.replace(" C K ", " F M ").replace("   0.0  10", "  10.0  10")
    ws = make_station(line)
    assert ws.temperature() == pytest.approx((5.3 - 32) * 5 / 9)
    assert ws.wind_speed() == pytest.approx(10.0 * 0.44704)


def test_invalid_sentinels_are_nan():
    line = LINE.replace(" -27.9 ", " 999.9 ").replace("   0.0  10", "  -1.0  10")
    ws = make_station(line)
    assert math.isnan(ws.sky_temperature())
    assert math.isnan(ws.wind_speed())


def test_is_raining_flags():
    rain = make_station(LINE.replace(" 1 1 1 1 0 0", " 3 1 3 1 1 1"))
    assert rain.is_raining()


def test_measurement_time_anchor(weatherstation):
    # anchored at (first-seen time) - since: ~3 s ago, so fresh and safe
    last = weatherstation.get_last_measurement_time()
    age = datetime.datetime.now(datetime.UTC) - datetime.datetime.fromisoformat(
        last
    ).replace(tzinfo=datetime.UTC)
    assert 0 <= age.total_seconds() < 60
    assert weatherstation.is_safe_to_open()


def test_frozen_file_goes_stale(weatherstation):
    # the same timestamp seen again must NOT move the anchor
    anchor = weatherstation._anchor
    weatherstation._last_check = 0.0  # force a re-fetch
    assert weatherstation._check() is True
    assert weatherstation._anchor is anchor

    # a new timestamp does move it
    weatherstation._fetch = lambda: LINE.replace("21:25:26.26", "21:25:56.26")
    weatherstation._last_check = 0.0
    assert weatherstation._check() is True
    assert weatherstation._anchor is not anchor


def test_unsafe_when_stale_or_flagged(weatherstation):
    weatherstation._anchor -= datetime.timedelta(seconds=3600)
    assert not weatherstation.is_safe_to_open()

    flagged = make_station(LINE.replace(" 1 1 1 1 0 0", " 1 1 1 1 1 0"))
    assert not flagged.is_safe_to_open()


def test_local_file(tmp_path):
    path = tmp_path / "AAG_SLD.dat"
    path.write_text(LINE + "\n")
    ws = AAGCloudWatcherSLD()
    ws["url"] = str(path)
    assert ws._check() is True
    assert ws.temperature() == 5.3


def test_disabled_sensors_report_nan(weatherstation):
    weatherstation["use_humidity"] = False
    weatherstation["use_wind"] = False
    weatherstation["use_dew_point"] = False
    assert math.isnan(weatherstation.humidity())
    assert math.isnan(weatherstation.wind_speed())
    assert math.isnan(weatherstation.dew_point())
    # unrelated quantities are untouched
    assert weatherstation.temperature() == 5.3
    assert weatherstation.sky_transparency() == 100.0
