# chimera-aagcloudwatcher

Chimera plugin for the [AAG Cloud Watcher](http://www.lunatico.es/ourproducts/aag-cloud-watcher.html) safety cloud detector.

This is a plugin for the [Chimera observatory control system](https://github.com/astroufsc/chimera).

![AAG Cloud Watcher](docs/images/img1.png)

Three drivers are provided:

- `AAGCloudWatcherCOM`: uses the COM+ methods made available by the AAG Cloud Watcher software on Windows to communicate with the device. Using the Windows software has the advantage of easy calibration access.
- `AAGCloudWatcherSerial`: talks to the device directly over a serial port (work in progress).
- `AAGCloudWatcherSLD`: reads the "single line data" file (Boltwood Cloud Sensor II format, `AAG_SLD.dat`) that the AAG software continuously rewrites, over HTTP(S) or from a local path. Works from any machine that can reach the file - no serial port or Windows COM access needed - and reports temperature, humidity, dew point, wind, rain, sky transparency (from the cloud condition) and roof-close/alert safety.

A dump of all COM+ methods accessible for developers can be found in the `docs/` directory and a brief explanation can be found on the Cloud Watcher documentation:
http://lunatico.es/aagcw/enhelp/scr/Inter-program%20Communications/41-InterprogramCommunicationProtocol.htm

## Usage

For the COM driver, install this plugin on the same computer where the AAG software is running and configure it according to the example below.

- Download link for the AAG software: http://www.lunatico.es/ourproducts/aag-cloud-watcher/moreinfo/software-downloads.html
- Help for the AAG software: http://lunatico.es/aagcw/enhelp/

## Installation

```bash
pip install -U git+https://github.com/astroufsc/chimera-aagcloudwatcher.git
```

## Configuration Example

Add the following to your `chimera.config` file:

```yaml
weatherstations:
    - name: aag
      type: AAGCloudWatcherCOM
```

Or, for the serial driver:

```yaml
weatherstations:
    - name: aag
      type: AAGCloudWatcherSerial
      device: /dev/ttyS0
```

Or, for the single-line-data file driver (URL or local path):

```yaml
weatherstations:
    - name: aag
      type: AAGCloudWatcherSLD
      url: https://200.131.64.237:8090/img/AAG_SLD.dat
      verify_ssl: false      # self-signed certificate
      check_interval: 30     # seconds between reads
```

Freshness note: the file's embedded clock is not trusted (it may be the
local time of the Windows PC); instead the driver anchors the measurement
time to when it first sees a new record, so a frozen file goes stale
naturally and `is_safe_to_open()` turns false after `max_data_age`
(default 300 s).

Missing-sensor note: the Boltwood line always carries humidity, wind and
dew-point fields, even on units without those optional sensors (the AAG
software then writes constants such as `10` % humidity and `0.0` wind).
Disable the absent ones with `use_humidity: false`, `use_wind: false`
and/or `use_dew_point: false` so those readings report NaN ("not
measured") instead of bogus constants that a safety system might trust.

## Tested versions

This plugin was tested on AAG cloud watcher software version 7.20.100

## Development

### Setup Development Environment

```bash
# Clone the repository
git clone https://github.com/astroufsc/chimera-aagcloudwatcher.git
cd chimera-aagcloudwatcher

# Install dependencies
uv sync

# Install pre-commit hooks
uv run pre-commit install --install-hooks
```

### Running Tests

```bash
uv run pytest
```

### Code Quality

This project uses:
- [Ruff](https://docs.astral.sh/ruff/) for linting and formatting
- [pre-commit](https://pre-commit.com/) for automated checks

```bash
# Run linter
uv run ruff check

# Run formatter
uv run ruff format

# Run all pre-commit hooks
uv run pre-commit run --all-files
```

## License

GPL-2.0-or-later

## Contact

For more information, contact us on chimera's discussion list:
https://groups.google.com/forum/#!forum/chimera-discuss

Bug reports and patches are welcome and can be sent over our GitHub page:
https://github.com/astroufsc/chimera-aagcloudwatcher
