# SPDX-FileCopyrightText: 2015-present William Schoenell <wschoenell@gmail.com>
# SPDX-License-Identifier: GPL-2.0-or-later
import math

import pytest

from chimera_aagcloudwatcher.instruments.aagcloudwatcherserial import (
    AAGCloudWatcherSerial,
)


class FakeSerial:
    """Answers the AAG serial protocol with canned responses."""

    answers = {
        b"T!": [b"!2 2150"],  # ambient temperature: 21.50 degC
        b"E!": [b"!R 2560"],  # rain frequency: dry
        b"S!": [b"!1 -1234"],  # sky temperature: -12.34 degC
        b"C!": [b"!6 4!Q1022"],  # LDR voltage + rain sensor temperature
    }

    def write(self, cmd):
        self.last = cmd

    def readlines(self):
        return self.answers[self.last]


@pytest.fixture
def weatherstation():
    ws = AAGCloudWatcherSerial()
    ws._serial = FakeSerial()
    assert ws.control() is True
    return ws


def test_features(weatherstation):
    assert weatherstation.features("WeatherTemperature")
    assert weatherstation.features("WeatherTransparency")
    assert not weatherstation.features("WeatherHumidity")


def test_temperature(weatherstation):
    assert weatherstation.temperature() == 21.5


def test_dew_point_is_not_available(weatherstation):
    assert math.isnan(weatherstation.dew_point())


def test_sky_temperature(weatherstation):
    assert weatherstation.sky_temperature() == -12.34
    assert weatherstation.sky_temperature_corrected() == pytest.approx(
        -19.778, abs=1e-3
    )


def test_sky_transparency(weatherstation):
    # corrected sky temperature of ~-19.8 degC is between the clear (-25)
    # and overcast (30) limits: cloudy
    assert weatherstation.sky_transparency() == 33.0


def test_get_metadata(weatherstation):
    md = weatherstation.get_metadata(None)
    keywords = [entry[0] for entry in md]
    assert keywords == ["ENVMOD", "ENVDATE", "ENVTEM", "ENVDEW", "ENVSKT", "SKYTEMP"]


def test_get_last_measurement_time(weatherstation):
    assert weatherstation.get_last_measurement_time() is not None
