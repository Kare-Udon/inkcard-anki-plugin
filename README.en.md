[中文](README.md) | [English](README.en.md)

# InkCards Anki Add-on

Sync text and image cards and review records between Anki Desktop and [Xteink X4](https://www.xteink.cn/) devices.

Current version: `0.3.0`, paired with **InkCards device `0.3.0` (API 2.42)**. Any 0.3.x device and add-on patch versions can sync together. Features that need a newer peer will prompt you to update it. Anki shows a brief notice if the device app is outdated or reports no version. The sync panel keeps the notice until a compatible handshake. Open the updated app on the reader and sync again.

Update the add-on and restart Anki before updating the reader. LAN mode publishes a stable profile alias via Bonjour or the bundled Zeroconf library. The reader checks the cached IP first and falls back to the alias after about one second. To change addresses manually, leave the pairing code blank. Use a trusted LAN because HTTP traffic is unencrypted.

This version exports common text styles, ruby annotations, simple columns and `{{hint:Field}}` from Anki's rendered HTML. Hints start collapsed and their contents are downloaded for offline use. The device does not run card scripts, and complex CSS may look different. Restart Anki after updating the add-on, then sync once to rebuild the layout of existing cards.

Choose the package matching the Python runtime bundled with Anki. The default package targets macOS Apple Silicon. The `-windows-x64.ankiaddon` package targets Windows x64. Both require CPython 3.13. The Windows build was tested with the Windows Anki core under Wine and two reader simulators. Native Windows and physical reader testing is pending. No native build is available for Linux, Intel Mac or Windows ARM64.

API 0.8 device data and pending reviews are not migrated automatically to the new file storage. Upload pending reviews and verify migration before upgrading.

Supported Anki versions: `26.08.1`, `26.09.3`, `26.09.4`, and `26.11` (build `3bd44804`).

## Installation

1. Download the `.ankiaddon` package from [Releases](https://github.com/Kare-Udon/inkcard-anki-plugin/releases).
2. In Anki, open **Tools → Add-ons → Install from file**, select the package, and restart Anki.
3. Open the profile you want to sync, then select **Tools → InkCards…**.
4. Configure the computer and X4 connection using the **LAN access** steps below.
5. Add a named device in **Device management**, then enter its one-time fixed pairing code on X4.
6. Tap **Sync** on X4. The add-on starts preparing data when the deck list is idle after opening a profile. Keep Anki and the target profile open; the InkCards window may be closed.

## Deck sync

All decks participate by default, including newly created decks. Check the **Exclude** column to stop syncing a deck. Excluding a parent also excludes its current and future descendants. Rules are saved by deck ID, survive renaming, and are shared by devices using the same Anki profile.

Changes are saved automatically and take effect on the next sync. An active sync keeps its original scope. Failed saves restore the previous setting; damaged policy files block sync. Search and **Excluded only** change the view, not the sync scope. Parent card counts include descendants and must not be added to child counts.

The add-on saves incoming ratings before applying them when Anki is idle. If the desktop library has no other changes, the device can finish after receiving the ratings receipt. The add-on prepares updates five seconds after the last edit and checks for external media changes every five minutes while idle. A device request skips the delay, reuses a valid snapshot or ongoing preparation, and transfers only changed files. Excluding a deck removes only the device copy after a successful sync; Anki cards remain intact. Failure or cancellation preserves the previous device library. Excluding every deck produces an empty device library. Capacity and unsupported-content errors require a clear corrective action rather than silently reporting a partial library as complete.

The desktop keeps the two latest full snapshots, including the current one. Active device baselines, resumable transfers and pending ratings are protected until released. Verified rating records remain available for retries. SQLite reuses free pages and compacts the database when at least 64 MiB and half the database are free and the disk has room for two copies.

Device management is available from the header. LAN access, logging, and recovery are in **Settings**. Manual preflight, snapshot preparation, and package generation are no longer part of normal use.

## Device management

The device list shows each name, whether it is pending, bound, or ready for rebinding, and its last connection time. Removed devices are hidden by default; enable **Show removed** to view them. When adding a device, enter a name. The add-on displays a 12-digit fixed pairing code grouped as `4-4-4`. It does not expire automatically, and is shown only when created or manually reset, so save it at that time. If it is lost, select the device and reset its code.

A bound slot cannot be claimed directly by another device. To replace a device, select its slot, choose **Allow rebinding**, then pair the new device with that slot's code. Resetting a code invalidates the old code and unfinished pairing attempts without disconnecting the currently bound device. Removing a device revokes its credentials and session while retaining existing sync and review history. Device management is available only in the local Anki interface.

## LAN access

1. Connect the computer and X4 to the same LAN. Find the computer's LAN IP in its system network settings, for example `192.168.1.10`.
2. In **Tools → InkCards… → Settings**, enable LAN access. This changes the listening address from `127.0.0.1` to `0.0.0.0`, allowing connections through the computer's LAN address. Restart Anki to apply the change.
3. Allow incoming TCP connections to Anki on port `8766` from the local network in your system firewall.
4. Enter the computer's actual LAN IP and port in the computer address field on X4, for example `192.168.1.10:8766`.

To configure the address manually, open **Tools → Add-ons**, select InkCards, choose **Config**, and set:

```json
{
  "device_server": {
    "host": "0.0.0.0",
    "port": 8766
  }
}
```

To listen on a specific network interface, set `host` to that interface's actual LAN IP, for example `192.168.1.10`. Save the configuration and restart Anki.

## Add-on logging

The default log level is **Warning and errors**, and console output is off. In the InkCards window, choose Off, Errors, Warning and errors, Normal, or Detailed, and toggle console output independently. Changes take effect immediately. If Anki cannot save the setting, the controls return to the previous values.

All add-on diagnostics share `diagnostics/plugin.jsonl` under the active profile, capped at 128 KiB with one rotating backup. Successful HTTP requests use info, rejected requests use warn, and server errors and exceptions use error. Debug adds fixed stages and redacted source locations.

Logs never include credentials, request bodies, card contents, profile/device/session IDs, raw URLs or queries, or exception messages. Turning logs off does not disable scoring, synchronization receipts, or recovery ledgers.

## Development

Environment: Python 3.10+ and one of the supported Anki Desktop versions above.

Build the package from the source root:

```sh
python3 tools/package_ankiaddon.py
```

To build the Windows x64 package, download the [pinned PyPI wheel](https://files.pythonhosted.org/packages/a6/9b/7a58e61d62be561da3a356fe2384d4059a6345fc130e23ef1c36a5b81d24/pillow-12.3.0-cp313-cp313-win_amd64.whl) outside the source tree. The packager checks the SHA-256 digest.

```sh
python3 tools/package_ankiaddon.py --windows-wheel ../pillow-12.3.0-cp313-cp313-win_amd64.whl
```

Output: `dist/InkCards-Anki-Bridge-0.3.0.ankiaddon`. Install it in Anki, restart, and open the target profile. Launch the interface through **Tools → InkCards…**. After editing the source, rebuild, reinstall, and restart Anki.

Run packaging, pairing authentication, storage, and add-on UI tests:

```sh
PYTHONPATH=. python3 -m unittest tests.test_package_ankiaddon tests.test_device_auth tests.test_storage tests.test_plugin_ui tests.test_ui_presenter tests.test_ui_device_management tests.test_runtime_device_management -v
```
