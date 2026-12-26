# Abu Karsh

My cat, as a pixel pet on the Windows desktop. He walks along the taskbar, jumps onto window edges, naps,
watches your mouse, and looks after the laptop: he eats cache junk when you let him, shows which apps use
the most memory, and reminds you to drink water and rest your eyes.

## Run him

You need Windows, Python 3, Pillow and psutil:

```powershell
pip install pillow psutil
```

Then double-click **`abu_karsh.pyw`** (no console window). Only one of him runs at a time.

From his first start he also **starts with Windows**. Untick that in his menu to stop it.
Keep the `output` and `sounds` folders next to the scripts.

## Controls

| You do this | He does this |
|---|---|
| **Tap him once** | sits and stays |
| **Tap him twice** | roams freely |
| **Tap him three times** | follows your mouse; if it is out of reach he watches it or jumps at it, and if it rests near him he pounces |
| **Press any mouse button** while he follows | stops following and sits |
| **Rub his head** | purrs for as long as you keep rubbing him |
| **Drag him and let go** | hangs from your hand, then lands on his feet; over his basket he drops in with a soft thump and naps |
| **Ctrl + Alt** (together, nothing else) | a fish or a biscuit drops and he runs to eat it |
| **Ctrl + Shift + CapsLock** | hides him; press again to call him back beside your cursor |
| **Right-click him** | the menu |

He has a wicker basket in the bottom right corner: every 20 to 40 minutes, when he is roaming, he climbs in and
sleeps for 3 to 8 minutes (tap him to wake him; **Cat bed** in the menu takes it away). When you are away he
sleeps there too, and stretches when you come back. He moves faster while the
processor is busy. He hides while a full-screen app is in front.

## Looking after the laptop

- **Refresh** (top of the menu): the junk he can eat now with sizes and an **Eat it** button, the apps using
  the most memory with **Close ticked**, and a note when a restart would help (7 days or more).
- **Memory full** (90% or more): he asks above his head, for up to 2 minutes. With Chrome open:
  **Close Chrome and clean**, **Just clean** or **Not now**. Without it: **Show apps** (opens Refresh),
  **Just clean** or **Not now**. Then he says no more about memory for an hour. Eating junk frees disk
  space, not memory: closing apps is what helps memory.
- **Junk alarm**: when the junk is over the limit (3 GB; pick 1, 3, 5 or 10) he gets angry and asks, at most
  once a day. He eats only if you say yes.
- **Chrome open with junk**: the alarm and Refresh offer **Close Chrome and clean** or **Just clean**.
  He closes Chrome the normal way, never by force, only when you click, and he never closes Claude.
  Save what you are typing first; incognito tabs won't come back.
- **Reminders** every 30 minutes (15, 30, 45, 60 or off), in turn: water, then a short break.
- **Focus for 25 minutes**: he rests quietly. No sounds, reminders or alarms until it ends.

## What he is allowed to delete

Only these cache folders, listed in [`junk.py`](junk.py). He empties them and leaves the folder itself.

| Junk | How |
|---|---|
| Chrome, Edge, Brave: `Cache`, `Code Cache`, `GPUCache` of each profile | only while that browser is fully closed |
| npm cache | `npm cache clean --force` |
| pip cache | `python -m pip cache purge` |
| Graphics caches (NVIDIA, AMD, Direct3D) | files in use are skipped |
| Old VS Code extension installers | |
| Gradle cache | only from **Eat Gradle's junk...**, with its own yes, while Android Studio and Gradle are closed |

Never anything else: no projects, downloads, photos, logins, cookies, website storage or temp files. Links are
never followed. Nothing is deleted without your click, and what he eats does not go to the Recycle Bin.

If a browser is open when you say yes, he eats the rest and finishes that part when you close it (until he
quits or the day ends). The same happens if you pick **Just clean**, or if Chrome is still open 15 seconds
after he asked it to close (a save question, or it runs in the background).

## How it is built

| File | What it does |
|---|---|
| `brain.py` | behaviour and reminders. No Windows code, so it runs and tests without a screen |
| `desktop_pet.py` | the Windows side: transparent windows, mouse and keys, bubbles, Refresh window, menu, sound |
| `junk.py` | the cleaner and the list of apps that may be closed |
| `cat_art.py`, `cat_moves.py` | draw him and his moves from code |
| `make_cat_sprites.py` | writes `output/abu_karsh.png` and `.json` (needs numpy) |
| `output/preview.html` | his moves and sounds in a browser |
| `settings.json` | your menu choices, made on first use and not kept in git |

After changing how he looks or moves:

```powershell
python make_cat_sprites.py
```

## Tests

```powershell
python test_brain.py
```

```powershell
python test_junk.py
```

They use a fake clock, no screen, and fake folders in a temp directory: your real caches are never touched.
One test writes and removes a temporary startup entry under a test name.

## Privacy

He reads your cursor position, which mouse buttons and which of Ctrl, Alt and the other keys are held down
at that moment (for Ctrl+Alt and the hide shortcut), how long you have been idle, and the position of open
windows. For Refresh and junk he reads running program names, their memory use, the command lines of Java
(to see whether Gradle is running) and Node (so he never closes Claude), and the sizes of the cache folders above. He records nothing you type
and sends nothing over the network.
