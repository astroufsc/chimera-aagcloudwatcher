# chimera-aagcloudwatcher

Chimera plugin for the [AAG Cloud Watcher](http://www.lunatico.es/ourproducts/aag-cloud-watcher.html) safety cloud detector.

This is a plugin for the [Chimera observatory control system](https://github.com/astroufsc/chimera).

![AAG Cloud Watcher](docs/images/img1.png)

Two drivers are provided:

- `AAGCloudWatcherCOM`: uses the COM+ methods made available by the AAG Cloud Watcher software on Windows to communicate with the device. Using the Windows software has the advantage of easy calibration access.
- `AAGCloudWatcherSerial`: talks to the device directly over a serial port (work in progress).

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
