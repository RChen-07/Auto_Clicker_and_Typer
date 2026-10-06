# Auto Clicker & Typer

A lightweight Windows desktop utility for automating mouse clicks and keystrokes with hotkey controls.

Use it to repeat clicks, trigger scripted mouse paths, type keys, or replay text sequences without manual input.

## Features

- Mouse click automation at the current cursor position
- Multi-step mouse sequence playback with configurable gaps
- Keyboard key repeat mode
- Keyboard text sequence mode with text and Enter steps
- Randomized click-rate mode for variable timing
- Global toggle hotkey control (default: F6)
- Repeat limit support for finite or infinite loops

## Run

```powershell
python -m pip install -r requirements.txt
python app.py
```

## How it works

### Global toggle

- Default toggle key: `F6`
- You can assign a different key from the hotkey control in the app
- Press the toggle key again or click the stop button to stop the action

### Repeat settings

- Set `Repeat times` to the number of actions or full sequence cycles to run
- Use `0` for unlimited repeats
- Intervals are measured in milliseconds and can range from `10 ms` to `1 hour`

### Mouse click mode

- Repeats a single click at the current cursor position
- Useful for repetitive clicking tasks in games, web apps, or test automation

### Mouse sequence mode

- Choose `Add Position / F8`
- Move the cursor to a target position and press `F8` to save it
- Repeat for each position in the sequence
- Each step can have its own delay
- The sequence loops until stopped or the repeat limit is reached

### Keyboard key mode

- Select a key from the keyboard control
- Press the target key to assign it
- The app will repeat the key press at the chosen interval
- Supports letters, symbols, and Enter

### Keyboard text mode

- Enter text and click `Add Text` to append it to the playback order
- Use `Add Enter` to insert an Enter keypress
- Rearrange, remove, or adjust individual step gaps as needed
- The full text sequence repeats until stopped or the repeat limit is reached

### Random rate mode

- Enable `Random rate`
- Set minimum and maximum clicks per second (`0.01` to `100`)
- A random rate is chosen between actions and overrides the fixed interval/step gaps while enabled

## Test

```powershell
python -m unittest
```

## Notes

This project is intended for Windows and uses `pynput` for global input handling and automation.
