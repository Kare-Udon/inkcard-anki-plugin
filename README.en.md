[中文](README.md) | [English](README.en.md)

# InkCards Anki Add-on

**Enable FSRS before your first sync.** InkCards requires FSRS and does not support SM-2. If you have pending offline reviews, sync them with your existing settings first. In Anki, click the gear next to any deck, select **Options → FSRS**, turn it on and save.

Sync text and image cards and review records between Anki Desktop and [Xteink X4](https://www.xteink.cn/) devices.

The add-on and **InkCards reader app** both use version `0.4.0` (API 2.42). Any 0.4.x device and add-on patch versions can sync together. Features that need a newer peer will prompt you to update it. Anki shows a brief notice if the device app is outdated or reports no version. The sync panel keeps the notice until a compatible handshake. Open the updated app on the reader and sync again.

Sync offline reviews and confirm they appear in Anki. Then update the add-on and restart Anki before updating the reader. LAN mode publishes a stable profile alias via Bonjour or the bundled Zeroconf library. The reader checks the cached IP first and falls back to the alias after about one second. To change addresses manually, leave the pairing code blank. Use a trusted LAN because HTTP traffic is unencrypted.

This version exports common text styles, ruby annotations, simple columns and `{{hint:Field}}` from Anki's rendered HTML. Hints start collapsed and their contents are downloaded for offline use. The device does not run card scripts, and complex CSS may look different. Restart Anki after updating the add-on, then sync once to rebuild the layout of existing cards.

Choose the package matching the Python runtime bundled with Anki. The default package targets macOS Apple Silicon. The `-windows-x64.ankiaddon` package targets Windows x64. Both require CPython 3.13. Native Windows tests used Anki 26.09.3, isolated profiles and loopback connections to check FSRS detection, empty and single-card sync, and review write-back with the Pro and Classic simulators. Physical reader testing for 0.4.0 is pending. No native build is available for Linux, Intel Mac or Windows ARM64.

API 0.8 device data and pending reviews are not migrated automatically to the new file storage. Upload pending reviews and verify migration before upgrading.

Supported Anki versions: `26.08.1`, `26.09.3`, `26.09.4`, and `26.11` (build `3bd44804`).

Offline review write-back currently requires the `Asia/Shanghai` time zone. On Windows, the add-on reads the system time zone through Qt. Pause offline study if you see K15 or K16. K13 and K14 mean the original snapshot has missing or unsupported time zone information. Keep both copies of your data and report the code. An upload receipt confirms that the add-on saved the review. Check Anki's review history to confirm it was applied.

## Upgrading to 0.4.0

Decks with different daily limits can now sync together. Progress checks keep long-running syncs active while the add-on prepares large collections. The add-on accepts diagnostics from both 0.3.x and 0.4.x readers.

Back up the reader before upgrading. The 0.4.0 app saves large scheduling directories in pages as needed. Version 0.3.0 cannot open a save containing these pages. Before downgrading, sync with 0.4.0 and confirm that Anki has applied your reviews, then use a compatible backup from before the upgrade.

## Installation

1. Download the `.ankiaddon` package from [Releases](https://github.com/Kare-Udon/inkcard-anki-plugin/releases).
2. In Anki, open **Tools → Add-ons → Install from file**, select the package, and restart Anki.
3. **FSRS is required on Windows and macOS.** Open the profile you want to sync. Choose the gear beside a deck, open **Options → FSRS**, enable FSRS, save, and return to Decks. This setting affects every preset in that collection. InkCards does not support SM-2 or change the setting for you.
4. Configure the computer and X4 connection using the **LAN access** steps below.
5. Add a named device in **Device management**, then enter its one-time fixed pairing code on X4.
6. Tap **Sync** on X4. The add-on starts preparing data when the deck list is idle after opening a profile. Keep Anki and the target profile open; the InkCards window may be closed.

## First check and error reports

The add-on checks FSRS when Anki is idle, even before pairing or adding a card. If you have pending offline ratings, sync them with the original settings and verify that Anki has applied them before changing scheduling. Keep at least one learning and one relearning step in each preset. Leave short-term FSRS scheduling with steps off. You can keep the existing due dates and parameters.

An empty collection can sync. Test with a plain text card to verify scheduling export. For F01, enable FSRS. F02 means the setting could not be read. Check your Anki version. F03 indicates short-term scheduling with steps is on. F04 and F05 indicate missing learning and relearning steps respectively. Save, return to Decks and sync again.

The older `409 snapshot_content_unsupported` message can also indicate a card content problem. In **Tools → InkCards…**, check preparation and the last sync. The copy button includes the operating system family, add-on version and short code. When available, it also includes the Anki version, failed step, HTTP status and recognized error codes and reasons. Add the reader app version and steps to reproduce. Keep pending ratings. Omit pairing codes, tokens and card contents.

## Deck sync

All decks participate by default, including newly created decks. Check the **Exclude** column to stop syncing a deck. Excluding a parent also excludes its current and future descendants. Rules are saved by deck ID, survive renaming, and are shared by devices using the same Anki profile.

Changes are saved automatically and take effect on the next sync. An active sync keeps its original scope. Failed saves restore the previous setting; damaged policy files block sync. Search and **Excluded only** change the view, not the sync scope. Parent card counts include descendants and must not be added to child counts.

The add-on saves incoming ratings before applying them when Anki is idle. If the desktop library has no other changes, the device can finish after receiving the ratings receipt. The add-on prepares updates five seconds after the last edit and checks for external media changes every five minutes while idle. A device request skips the delay, reuses a valid snapshot or ongoing preparation, and transfers only changed files. Excluding a deck removes only the device copy after a successful sync; Anki cards remain intact. Failure or cancellation preserves the previous device library. Excluding every deck produces an empty device library. Capacity and unsupported-content errors require a clear corrective action rather than silently reporting a partial library as complete.

The desktop keeps the two latest full snapshots, including the current one. Active device baselines, resumable transfers and pending ratings are protected until released. Verified rating records remain available for retries. SQLite reuses free pages and compacts the database when at least 64 MiB and half the database are free and the disk has room for two copies.

Device management is available from the header. LAN access, logging, and recovery are in **Settings**. Manual preflight, snapshot preparation, and package generation are no longer part of normal use.

Decks can have different daily limits for new cards and reviews. Decks with synced cards must share FSRS parameters, desired retention, learning steps, relearning steps and maximum interval. Codes F10 through F14 identify these five differences in order. The add-on shows the affected decks so you can adjust the sync scope.

Older readers that enforce global limits use the lowest value for each limit across these decks. A limit can be zero. A deck's own limit takes precedence over its preset. Anki's “Today only” adjustments do not carry over to the reader's long-term limits. The add-on leaves Anki's settings unchanged.

Preparing a large collection can take more than ten minutes while the reader keeps checking progress. After ten minutes without a valid progress check, start a new sync.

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

Install the generated `dist/InkCards-Anki-Bridge-0.4.0.ankiaddon` in Anki, restart, and open the target profile. Launch the interface through **Tools → InkCards…**. After editing the source, rebuild, reinstall, and restart Anki.

Run packaging, pairing authentication, storage, and add-on UI tests:

```sh
PYTHONPATH=. python3 -m unittest tests.test_package_ankiaddon tests.test_device_auth tests.test_storage tests.test_plugin_ui tests.test_ui_presenter tests.test_ui_device_management tests.test_runtime_device_management -v
```
