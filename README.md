# Grandview Projector Screen for Home Assistant

A Home Assistant integration for network-connected Grandview projector screens.
It adds one cover entity with up, stop and down buttons and live status, using the
web API built into the screen. No cloud account or extra software is needed.

## Install

Requires Home Assistant 2026.3 or later.

### With HACS

1. In HACS, open the three-dot menu and choose **Custom repositories**.
2. Add `https://github.com/plambrechtsen/grandview_screen` with the type
   **Integration**.
3. Find **Grandview Projector Screen** in HACS, download it and restart Home Assistant.

### By hand

Copy `custom_components/grandview_screen` into the `custom_components` folder next to
your Home Assistant `configuration.yaml`, creating the folder if needed, then restart
Home Assistant.

### Add the screen

Go to **Settings > Devices & services > Add integration**, search for
**Grandview Projector Screen** and enter the screen's IP address.

Reserve the IP address in your router so it doesn't change. If it does, choose
**Reconfigure** on the integration and enter the new one.

## Update

Update in HACS, or replace the `grandview_screen` folder by hand. Then restart Home Assistant and
refresh your browser. Your configuration is kept.

## Buttons and states

| Button | Screen moves | Cover action | Command sent to the screen |
| --- | --- | --- | --- |
| Up | Up to the ceiling | `cover.open_cover` | Close |
| Stop | Stops where it is | `cover.stop_cover` | Stop |
| Down | Down from the ceiling | `cover.close_cover` | Open |

| Screen position | Shown in Home Assistant | Underlying state | `status` attribute |
| --- | --- | --- | --- |
| Down | Open | `closed` | `Opened` |
| Going down | Opening | `closing` | `Opening` |
| Up | Closed | `open` | `Closed` |
| Going up | Closing | `opening` | `Closing` |

Home Assistant always ties the down arrow to its close action, so underneath the
cover works like a window blind. The displayed state is relabelled to match the
screen. Automations, templates and voice assistants use the underlying actions and
states, so "open the screen" will probably raise it.

Status is read every 5 seconds, so changes made by remote or from the screen's web
page show up too.

## Automation examples

Replace `cover.projector_screen` with your entity's ID.

Lower the screen when the projector turns on:

```yaml
triggers:
  - trigger: state
    entity_id: switch.projector
    to: "on"
actions:
  - action: cover.close_cover
    target:
      entity_id: cover.projector_screen
```

Check whether the screen is fully down:

```yaml
conditions:
  - condition: state
    entity_id: cover.projector_screen
    attribute: status
    state: Opened
```

## Troubleshooting

- **"No Grandview screen answered at that address"**: open
  `http://<ip address>/GetDevInfoList.js` from the same network as Home Assistant.
  It should return text containing `devInfo`.
- **The cover is unavailable**: the screen isn't answering, or a different screen
  now has its IP address. It recovers by itself once the right screen answers.
- **Labels look wrong after an update**: refresh the browser to clear old labels.

## Known limits

- There is no percentage position, because the screen doesn't report one.

## Security

There isn't any. The endpoint is public and the password for admin and config are returned via an unauthenticated API request.

## Screen API

| Request | Answer |
| --- | --- |
| `GET /GetDevInfoList.js` | Identity and current status |
| `GET /Open.js?a=100` | `{"status":"Opening"}` |
| `GET /Close.js?a=100` | `{"status":"Closing"}` |
| `GET /Stop.js?a=100` | `{"status":...}` (value not in the capture) |

## Tests

```sh
pip install --group dev
python -m pytest
```

The tests use simulated responses and never contact a real screen. If they fail with
an error about `habluetooth`, install the version listed in Home Assistant's
`package_constraints.txt`.
