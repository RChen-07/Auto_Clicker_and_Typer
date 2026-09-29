# Screen Clicker

A small Windows desktop auto-clicker and key repeater. Choose single mouse-click, ordered mouse-sequence, or keyboard-key mode. Single clicks happen at the current cursor position; sequences click saved positions in order with an individual wait after each step; keyboard mode sends a tap of the selected key.

## Run

```powershell
python -m pip install -r requirements.txt
python app.py
```

The default toggle key is F6. Select its key control to assign a different toggle key. In keyboard mode, select the keyboard-key control and press the key to repeat. Intervals are in milliseconds and can be set from 10 ms to one hour. Press the toggle key or the stop button to stop.

In mouse-sequence mode, choose **Add Position / F8**, move the cursor to a target, and press F8 to save its coordinates. Repeat for each target. Select a step to remove it, move it up or down, or set its gap in milliseconds. The sequence loops until stopped; each step's gap also applies after the final step before the sequence repeats.

## Test

```powershell
python -m unittest
```