# Dolphin project memory

## Project

- This repository contains a Home Assistant custom integration for Dolphin boilers.
- The integration is packaged at `custom_components/dolphin/`.
- It uses Home Assistant config entries and cloud polling.
- The integration is distributed through HACS; `hacs.json` marks it as an integration.

## Architecture

- `custom_components/dolphin/__init__.py` sets up config entries, stores the coordinator in `hass.data`, and forwards setup to platforms.
- `custom_components/dolphin/coordinator.py` owns the 30-second `DataUpdateCoordinator` refresh cycle.
- `custom_components/dolphin/API/dolphin.py` contains the async HTTP client and Dolphin API calls.
- `custom_components/dolphin/API/models.py` contains the `User` and `Device` data models.
- `custom_components/dolphin/config_flow.py` validates credentials and creates config entries.
- `custom_components/dolphin/climate.py`, `sensor.py`, and `switch.py` expose entities.
- `custom_components/dolphin/const.py` contains domain constants, credentials keys, platforms, and update interval.
- `custom_components/dolphin/manifest.json` is the Home Assistant integration manifest.

## Conventions

- Keep integration code under `custom_components/dolphin/`.
- Preserve the existing async Home Assistant patterns (`async_setup_entry`, `CoordinatorEntity`, `DataUpdateCoordinator`).
- Keep API requests in `API/dolphin.py`; keep entity behavior in platform modules.
- Use `DOMAIN` and constants from `const.py` rather than duplicating domain or credential strings.
- Preserve config-entry behavior and entity unique IDs when changing entity setup.
- Keep Home Assistant API and manifest compatibility in mind; changes to manifest metadata may affect HACS or hassfest validation.
- Avoid changing API endpoint paths or request field names without evidence from the existing API behavior.
- Do not commit credentials or real account data.

## Validation

- There is no local test suite or dependency manifest in this repository.
- Run syntax compilation for changed Python files:
  `python -m py_compile custom_components/dolphin/*.py custom_components/dolphin/API/*.py`
- GitHub Actions validate the integration with hassfest and HACS:
  - `.github/workflows/hassfest.yml`
  - `.github/workflows/validator_for_HACS.yml`
- If Home Assistant or HACS tooling is available locally, prefer the repository's existing workflow behavior over inventing a new test setup.

## Known project notes

- The integration currently uses `iot_class: cloud_polling`.
- Entity setup is driven by coordinator data; the coordinator's update interval is 30 seconds.
- The API client creates and closes an `aiohttp` session through its async context manager.
- Existing code has legacy patterns and incomplete error handling. Make focused fixes; do not broaden unrelated cleanup unless the task requires it.
