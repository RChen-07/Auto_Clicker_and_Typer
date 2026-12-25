# Auto Clicker & Typer

Repeat clicks, follow a list of screen positions, press a key, or type a sequence of text and Enter steps. The desktop app runs locally and includes Python in each download.

## Download

| Your computer | Latest release |
| --- | --- |
| Windows 10 (1809+) or 11, 64-bit Intel or AMD | [Download Windows .exe](https://github.com/RChen-07/Auto_Clicker_and_Typer/releases/latest/download/AutoClicker-Windows-x64.exe) |
| macOS 13+, Apple silicon (M-series) | [Download Mac .zip · Apple silicon](https://github.com/RChen-07/Auto_Clicker_and_Typer/releases/latest/download/AutoClicker-macOS-arm64.zip) |
| macOS 13+, Intel | [Download Mac .zip · Intel](https://github.com/RChen-07/Auto_Clicker_and_Typer/releases/latest/download/AutoClicker-macOS-x64.zip) |

[All releases](https://github.com/RChen-07/Auto_Clicker_and_Typer/releases) · [SHA-256 checksums](https://github.com/RChen-07/Auto_Clicker_and_Typer/releases/latest/download/SHA256SUMS.txt)

**Windows** — Open the downloaded executable. No installer is needed.

**Mac** — Use Apple menu → About This Mac to check the chip. Unzip the download and move **Auto Clicker.app** to Applications. If prompted, grant **Accessibility** and **Input Monitoring** in System Settings → Privacy & Security, then reopen the app. Depending on your keyboard, use **Fn** with F6 or F8.

The Windows executable is unsigned. The Mac builds are ad hoc signed and have no Apple notarization. Your system may display a publisher warning. Only open downloads you trust. See [Apple's guidance for downloaded apps](https://support.apple.com/en-us/102445).

![Auto Clicker showing click settings, timing, shortcuts and session counters](docs/auto-clicker.png)

## First run

1. Choose **Mouse click**, set **Repeat** to **Set count**, and enter `3` cycles.
2. Try a **500 ms** interval and leave **Start delay** at three seconds.
3. Place the pointer over a harmless target, then press **F6**. You can also click **Start** and switch to your target during the countdown.
4. Press **Esc** to stop immediately or cancel a capture. **F6** also toggles playback.

Input goes to the active desktop. Check the focused window before sending keys or Enter. Use **Minimize on start** to move the controls out of the way, or the pin button to keep the window on top.

## Modes and timing

- **Mouse click** follows the cursor or returns to a fixed point. Choose left, right, or middle and single or double click. Enter X and Y manually or move the pointer and press **F8** in Fixed point mode.
- **Mouse path** adds a position each time you press **F8**. Reorder, duplicate, edit, or delete steps. Double-click a row to adjust its coordinates and wait time.
- **Repeat key** lets you click the key field and press a replacement. To change the global toggle, click its shortcut in the right panel. Esc and F8 are reserved for stop and capture.
- **Type text** adds text with **Add** and a Return keystroke with **Enter**. Only steps in the list play. Check the target carefully before adding Enter as it may submit a form.
- **Timing** accepts intervals from 10 ms to one hour and step delays from zero to one hour. Random mode selects 0.01–100 actions per second within your chosen range and overrides step gaps. Actual rates depend on the system and target app.
- **Cycles** count full passes through a list. Single actions, double clicks, and individual text steps each count as one action. **Until stopped** runs continuously. **Set count** ends after the last action without waiting through its final gap.

## Profiles and privacy

Use **Profiles → Save profile** to store the current mode, its steps, timing, repeat settings and toggle shortcut. Loading a profile never starts it. Window controls such as pinning and minimizing are session preferences.

The app keeps profiles in `profiles.json` under `%APPDATA%\Auto Clicker` on Windows or `~/Library/Application Support/Auto Clicker` on macOS. Saved text is plain text. Avoid saving passwords or sensitive information. Global shortcuts are processed locally.

## Run from source

Use Python 3.11 in an activated virtual environment on Windows or macOS.

```sh
python -m pip install -r requirements.txt
python app.py
```

When running from source on macOS, grant the required permissions to the host app that launches Python.

## Test and build

```sh
python -m pip install -r requirements-build.txt
python -m unittest discover -v
python build.py
```

The tests simulate devices. The build uses PyInstaller for the current platform, starts the packaged application offscreen with `--smoke-test` and writes the result to `dist/`. The smoke test checks that the app loads all four modes without installing a keyboard hook or sending input.

[Build desktop apps](https://github.com/RChen-07/Auto_Clicker_and_Typer/actions/workflows/release.yml) builds Windows x64, macOS arm64 and macOS x64 on their native runners. A manual run produces test artifacts. Pushing a version tag such as `v1.1.0` publishes the packages and checksums to GitHub Releases after all three jobs succeed.

Built with [PySide6 / Qt](https://doc.qt.io/qtforpython-6/), [pynput](https://github.com/moses-palmer/pynput), and [PyInstaller](https://pyinstaller.org/).
