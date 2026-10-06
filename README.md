# Screen Clicker

A small Windows desktop auto-clicker and keyboard repeater. Choose single mouse-click, ordered mouse-sequence, keyboard-key, or keyboard-text mode. Single clicks happen at the current cursor position; mouse sequences click saved positions in order with an individual wait after each step; keyboard-key mode taps the selected key, and keyboard-text mode repeats an ordered sequence of text and Enter steps.

## Run

```powershell
python -m pip install -r requirements.txt
python app.py
```

The default toggle key is F6. Select its key control to assign a different toggle key. Set **Repeat times** to the number of actions or complete sequence cycles to run; `0` repeats indefinitely. In keyboard-key mode, select the keyboard-key control and press a key (including symbols or Enter) to repeat. In keyboard-text mode, enter text and choose **Add Text** to add it to the order, or choose **Add Enter** to add an Enter keypress. Select a step to remove it, move it up or down, or set its individual gap. The order repeats until stopped or its repeat limit is reached, and each step's gap also applies after the final step before the order repeats. Intervals are in milliseconds and can be set from 10 ms to one hour. Alternatively, enable **Random rate** and set the minimum and maximum clicks per second (0.01–100). A random rate is chosen between each action and replaces both the fixed interval and any sequence step gaps while enabled. Press the toggle key or the stop button to stop.

In mouse-sequence mode, choose **Add Position / F8**, move the cursor to a target, and press F8 to save its coordinates. Repeat for each target. Select a step to remove it, move it up or down, or set its gap in milliseconds. The sequence loops until stopped or its repeat limit is reached; each step's gap also applies after the final step before the sequence repeats.

## Test

```powershell
python -m unittest
```