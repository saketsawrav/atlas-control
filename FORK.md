# About this fork

[Atlas Control](https://github.com/SafetZahirovic/atlas-control) is made by Safet. This fork adds:

- **[Lowest graphics clock](docs/power.md#lowest-graphics-clock)**, also for a single game. For games whose frame rate dips every few seconds although there is power to spare. Tried with Hogwarts Legacy on one Atlas.
- **[Four sleep fixes](docs/system.md#sleep)**, off by default: the power light goes off, the volume buttons don't wake the Atlas, a USB-C driver stops disturbing deep sleep, and the sound is protected from getting stuck.
- **[A short press of Guide, and M1 and M2](docs/controls.md#change-buttons)** that work with every choice, also as several buttons together. The on-screen keyboard can be opened with a button.
- **[The Atlas 8 in Steam](docs/controls.md#show-the-atlas-8-in-steam)**, off by default: its name, its button symbols and drawings of it in the controller test, in button layouts and while a game starts, instead of an Xbox controller.
- **Correct deep sleep time** for sleeps longer than 71 minutes, which the original shows much too short.

## Versions

The last number is 100 or more: 0.42.1 is 0.42.200 here, and 0.43.0 is 0.43.100.

Twice a day `.github/workflows/follow-upstream.yml` looks for a new release of the original. It merges the release, checks the code, and publishes it here, so the plugin offers it as an update. If the merge or a check fails, nothing is published and an issue is opened. These checks run without an Atlas, so a new version has not been tried on the device.
