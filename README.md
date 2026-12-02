# Chick Pet

A little pixel-art chick that lives on your Windows desktop. It wanders along the taskbar, hops onto
window edges, naps, plays, asks you for food and follows your mouse, flying when the cursor is up high.
It sits on top of your other windows with a transparent background and never takes focus, so it
stays out of your way.

![All animations](output/chick_preview.png)

| Walk | Run | Fly | Eat | Beg | Sleep |
|:---:|:---:|:---:|:---:|:---:|:---:|
| ![walk](output/gifs/walk.gif) | ![run](output/gifs/run.gif) | ![fly](output/gifs/fly.gif) | ![eat](output/gifs/eat.gif) | ![peep](output/gifs/peep.gif) | ![sleep](output/gifs/sleep.gif) |

## Run it

You need Windows, Python 3 and Pillow:

```powershell
pip install pillow
```

Then double-click **`start_chick.pyw`** (no console window), or run:

```powershell
python desktop_pet.py
```

Only one chick runs at a time. To restart it, right-click the chick, choose **Quit**, and start it again.
Keep the `output` folder next to the scripts, because the pet loads its sprite sheet from there.

## Controls

| You do this | He does this |
|---|---|
| **Tap him once** | sits and stays |
| **Tap him twice** | roams freely |
| **Tap him three times** | follows your mouse, running along the bottom or flying when the cursor is higher |
| **Press any mouse button** while he follows | stops following and sits |
| **Hold the mouse button on his head and rub** (or just rub over it) | holds still and shows hearts |
| **Drag him and let go** | picks him up, flaps, and flies where you tossed him |
| **Ctrl + Alt** (together, nothing else) | a treat falls from a random spot and he runs over to eat it |
| **Ctrl + Shift + CapsLock** | sends him away; press again to call him back beside your cursor |
| **Right-click him** | menu: actions, follow mode, food, sounds, hide for 15 minutes, start with Windows, quit |

Now and then he gets hungry and asks for food: he peeps, chirps and says things like "Feed me!" in a speech
bubble. How often he asks is random, between about 2.5 and 12 minutes. Switch it off with
**He asks for food** in the menu, and silence the peeps with **Chirp sounds**.

## The crow

![crow](output/gifs/crow.gif)

Every 5 to 20 minutes or so (only while you are actually at the computer) a crow comes for him. It circles as a
warning, dives, grabs him and climbs away. **Click the crow 3 times** to drive it off; the three red squares
above it show how many hits are left. If it gets away, a broken heart appears and he stays gone until you press
**Ctrl + Shift + CapsLock**. (Quitting and restarting the program also starts him fresh.) The menu has
**Crow visits** to switch this off and **Call a crow now** to try it. Calm mode stops visits too.

## More

He can hop onto the top edge of open windows and stand there, and he hides while a fullscreen app (a video,
game or slideshow) is in front. The **Start with Windows** menu switch adds him to your own user's startup list;
untick it to remove him.

## How it is built

| File | What it does |
|---|---|
| `make_chick_sprites.py` | draws every animation frame from code and writes the sprite sheet to `output/` |
| `brain.py` | behaviour and physics: states, walking, jumping, flying, following, petting, hunger and food. It has no Windows code, so it runs and tests without a screen |
| `desktop_pet.py` | the Windows side: transparent always-on-top windows, mouse and keyboard checks, speech bubble, food windows, menu |
| `chick_sounds.py` | synthesises the peeps and plays them |
| `start_chick.pyw` | launcher without a console window |
| `test_brain.py` | behaviour tests |

The sprite sheet has 13 animations (idle, walk, run, sit, sleep, jump, play, stretch, fly, eat, peep, crow,
crow hit) made of
40×40 pixel frames; `output/chick_spritesheet.json` lists every frame and its playback speed, so the sheet
can also be used in a game. To change a colour or a pose, edit `make_chick_sprites.py` and rebuild:

```powershell
python make_chick_sprites.py
```

## Tests

```powershell
python test_brain.py
```

These run the behaviour through long simulated sessions (every state, food from every position, following,
tapping, asking, and so on). One test briefly writes and removes a temporary startup entry under a test name;
it does not touch the real **Start with Windows** setting.

## Privacy

The pet reads your cursor position, which mouse buttons and which of Ctrl, Alt and the other keys are held
down at that moment (to recognise Ctrl+Alt and the hide shortcut), how long you have been idle, and the
position and size of open windows (to find edges to stand on). It does not record what you type, read
what is on your screen, or send anything over the network.
