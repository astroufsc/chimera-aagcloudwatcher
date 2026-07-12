# SPDX-FileCopyrightText: 2015-present William Schoenell <wschoenell@gmail.com>
# SPDX-License-Identifier: GPL-2.0-or-later
"""AAG Cloud Watcher weather station accessed through the COM+ interface of
the Windows AAG Cloud Watcher software."""

import datetime
import logging
import sys

from chimera.instruments.weatherstation import WeatherStationBase
from chimera.interfaces.weatherstation import (
    WeatherHumidity,
    WeatherRain,
    WeatherSafety,
    WeatherTemperature,
)

log = logging.getLogger(__name__)

if sys.platform == "win32":
    sys.coinit_flags = 0
    import pythoncom
    from win32com.client import Dispatch
else:
    log.warning("Not on Windows. COM+ AAG cloud watcher plugin won't work.")


class AAGCloudWatcherCOM(
    WeatherStationBase,
    WeatherTemperature,
    WeatherHumidity,
    WeatherRain,
    WeatherSafety,
):
    __config__ = {
        "model": "AAGWare Cloud Watcher",
    }

    def __init__(self):
        WeatherStationBase.__init__(self)
        self._ocw_stream = None

    def __start__(self):
        """
        Start AAG Cloud Watcher software
        """
        self.log.debug("Starting AAGCloudWatcherCOM")
        ocw = Dispatch("AAG_CloudWatcher.CloudWatcher")
        ocw.Device_Start()
        self._ocw_stream = pythoncom.CreateStreamOnHGlobal()
        # Multi-thread COM method calls trick based on:
        # http://stackoverflow.com/questions/22863646/marshaling-com-objects-between-python-processes-using-pythoncom
        pythoncom.CoMarshalInterface(
            self._ocw_stream,
            pythoncom.IID_IDispatch,
            ocw._oleobj_,
            pythoncom.MSHCTX_LOCAL,
            pythoncom.MSHLFLAGS_TABLESTRONG,
        )
        ocw = None

    def __stop__(self):
        self._ocw_stream.Seek(0, 0)
        pythoncom.CoReleaseMarshalData(self._ocw_stream)

    def _read(self, func):
        """
        Unmarshals the COM object on the caller thread, applies func to it
        and returns the result.
        """
        pythoncom.CoInitialize()
        try:
            self._ocw_stream.Seek(0, 0)
            ocw = Dispatch(
                pythoncom.CoUnmarshalInterface(
                    self._ocw_stream, pythoncom.IID_IDispatch
                )
            )
            return func(ocw)
        finally:
            self._ocw_stream.Seek(0, 0)
            pythoncom.CoUninitialize()

    def get_last_measurement_time(self):
        seconds = self._read(lambda ocw: ocw.SecondsSinceGoodData())
        last = datetime.datetime.now(datetime.UTC) - datetime.timedelta(seconds=seconds)
        return last.strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3]

    def temperature(self):
        """
        Returns the ambient temperature in Celsius.
        """
        return self._read(lambda ocw: ocw.AmbientTemperature())

    def dew_point(self):
        """
        Returns the dew point temperature in Celsius.
        """
        return self._read(lambda ocw: ocw.DewPointTemp())

    def humidity(self):
        """
        Returns the relative humidity in percent.
        """
        return self._read(lambda ocw: ocw.HumidityRelative())

    def rain_rate(self):
        """
        The AAG Cloud Watcher reports a unitless rain frequency, not a
        precipitation rate, so no rate in mm/h is available.
        """
        return float("nan")

    def is_raining(self):
        return self._read(lambda ocw: ocw.Condition_Rain() > 1)

    def is_safe_to_open(self):
        """
        If there is no data available since 300 seconds ago, it is not okay to
        open the dome.
        """
        return self._read(
            lambda ocw: ocw.Safe() if ocw.SecondsSinceGoodData() < 300 else False
        )
