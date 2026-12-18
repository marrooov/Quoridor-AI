# Quoridor AI — Run Instructions & Manual Integration Test Checklist

## Requirements

- Python 3.10+
- `pygame-ce` (the project uses the `pygame` import provided by `pygame-ce`)

```bash
cd quoridor-ai
python -m pip install pygame-ce
```

## Run the Application

From the `quoridor-ai` directory:

```bash
python main.py
```

`main.py` is the only application entry point. It opens the branded Start
Menu in a 1180×860 desktop window at a 60 FPS target. All AI turns run in a
background worker thread while the main thread keeps handling events and
rendering.

## Automated Tests

```bash
cd quoridor-ai

# New integration and background-worker tests
python -m unittest tests.test_ai_worker tests.test_app_integration -v

# Full project suite
python -m unittest discover -s tests
```

> Note: the tests force `SDL_VIDEODRIVER=dummy` and do not open visible
> windows. The full suite includes slower engine/AI tests and can take over a
> minute to finish.

## Manual Integration Test Checklist

Use this checklist to verify the complete desktop flow through the GUI.

### 1. Launch, Branding & Clean Exit

- [ ] Run `python main.py` from `quoridor-ai`.
- [ ] The window opens on the branded **Quoridor AI** Start Menu (not a raw
      board-only window), with the title `Quoridor AI` and app icon.
- [ ] The Start Menu shows **PLAY MATCH**, **GAME CONTROLS & RULES**,
      **SETTINGS**, and **EXIT TO DESKTOP**, with hover/focus highlights.
- [ ] Mouse hover and keyboard `Up`/`Down`/`Enter` navigation work.
- [ ] Clicking **EXIT TO DESKTOP**, pressing `Esc` on the Start Menu, or
      closing the window with the title-bar close button exits cleanly with no
      traceback.

### 2. Every Screen Transition

- [ ] **Start Menu → Game Controls & Rules → Start Menu** using the button,
      `Esc`, `Enter`, `Space`, or the “Got it” button.
- [ ] **Start Menu → Settings → Start Menu** using the button, `Esc`, or
      “Done & Back”. Toggle both Sound and Hints; they flip immediately.
- [ ] **Start Menu → Play Match → Mode Select → Start Menu** using
      **Back to Start Menu** or `Esc`.
- [ ] **Mode Select → Human vs Human → Gameplay** (no AI level screen is
      shown).
- [ ] **Mode Select → Human vs AI → AI Level Select**: Easy, Medium, and Hard
      profiles are listed; **Back to Mode Select** / `Esc` returns to mode
      selection; selecting a level opens Gameplay.
- [ ] **Mode Select → AI vs AI (Spectate) → AI Level Select** lists the same
      profiles; selecting a level opens Gameplay.
- [ ] **Gameplay → Pause Overlay** via `Esc` or the sidebar **Pause** button.
- [ ] **Pause Overlay → Gameplay** via **Resume Match**, `Esc`, or sidebar
      pause does not double-pause.
- [ ] **Pause Overlay → Restart Match → Gameplay** resets the board, wall
      counts, turn, and move history.
- [ ] **Pause Overlay → How to Play → Pause Overlay** via `Esc`, `Enter`,
      `Space`, or the back button. The paused match is still behind the modal.
- [ ] **Pause Overlay → Quit to Menu → Start Menu** releases the active match.
- [ ] **Gameplay → Game Over**: finish a match; the Game Over overlay appears
      with the winner banner and remaining/placed wall stats.
- [ ] **Game Over → Play Rematch → Gameplay** starts a fresh match with the
      same mode and difficulty.
- [ ] **Game Over → Return to Main Menu → Start Menu** (or `Esc`) returns to
      the Start Menu and clears match state.

### 3. Human vs Human

- [ ] Start **Human vs Human**; Red moves first.
- [ ] Hovering the board shows previews only on legal destination tiles; no
      preview appears on illegal cells or grooves, and leaving the board
      clears the preview.
- [ ] Clicking a highlighted legal tile moves the pawn, switches turns, and
      shows an accepted message; the move appears in **Move History**.
- [ ] Clicking an illegal cell is rejected, shows feedback, and does not
      change the board, walls, or current player.
- [ ] Press `W` or `Tab` to enter wall mode. Hover a groove intersection:
      valid ghost walls render green; invalid placements render red with a
      white X (try an overlapping wall, a crossing wall at the same anchor, or
      a wall that blocks the last path).
- [ ] Rotate the ghost wall with **right-click**, `R`, and `Space`; all three
      alternate horizontal/vertical consistently.
- [ ] Left-click a valid anchor to place the wall, decrement that player's
      wall counter, switch turns, and add the wall to history. Left-clicking an
      invalid anchor shows rejection feedback without changing state.
- [ ] Press `H` (or use the sidebar Hint control) to toggle shortest-path
      hints; the dashed overlay shows/hides and never changes game state.
- [ ] Pause/resume, restart, and quit to menu work as listed in section 2.
- [ ] Play to a win: Game Over appears with the correct winner, then test
      Rematch and Return to Main Menu.

### 4. Human vs AI

- [ ] Start **Human vs AI** and select **Easy**, then repeat key checks with
      **Medium** and **Hard**.
- [ ] You play Red; the AI opponent is configured with the selected level
      (Easy responses are fastest; Hard searches deepest in the background).
- [ ] Make a human move: the HUD shows **“AI is thinking…”** while the AI
      move is pending.
- [ ] While thinking, try hovering/clicking the board, pressing `W`/`R`/`H`/
      `Space`, or clicking sidebar controls: board input is rejected and the
      game state does not change.
- [ ] After the AI responds, the AI move is shown on the board and in Move
      History, the thinking indicator clears, and your turn resumes.
- [ ] Pause during AI thinking: the match state stays frozen while paused;
      resume and the pending AI turn completes and applies normally.
- [ ] Pause → **Restart Match** while an AI turn is pending: the old AI result
      is discarded (not applied to the new match), the board resets, and the
      fresh match is playable.
- [ ] Finish or quit the match to the Start Menu and confirm cleanup.

### 5. AI vs AI (Spectate)

- [ ] Start **AI vs AI** and choose a difficulty level.
- [ ] Both sides move automatically; human board/keyboard controls are ignored.
- [ ] The **“AI is thinking…”** indicator pulses between automated moves and
      HUD turn banner, wall counters, and move history update after each move.
- [ ] Pause suspends automated play; Resume continues the same match.
- [ ] Let the match finish, verify Game Over, then test Rematch and Return to
      Main Menu. (Alternatively pause → Quit to Menu to release the match.)

### 6. AI Responsiveness (Background Worker)

- [ ] On Hard difficulty, start an AI turn and verify the window remains
      responsive: dragging the window, hovering buttons, opening the Pause
      overlay with `Esc`, and animations all continue; Windows does not show
      “Not Responding”.
- [ ] Verify the frame rate stays near the 60 FPS target while the worker is
      searching (move/animations remain smooth).
- [ ] Close the window while an AI search is still running: the application
      exits cleanly and the background thread does not keep the process alive.
- [ ] No Pygame drawing/event calls happen on the worker thread, and live game
      state is only changed after results return to the main thread. (Covered
      automatically by `tests/test_ai_worker.py` and
      `tests/test_app_integration.py`.)

### 7. Worker Error / Cleanup Paths (Automated Coverage)

The following are verified by the automated integration tests:

- [ ] `tests/test_ai_worker.py`: worker thread isolation, deep-copied state
      snapshots, copy of returned action, agent exception handling, stale
      result cancellation, skipped cancelled queued jobs, and clean thread
      shutdown.
- [ ] `tests/test_app_integration.py`: Start Menu launch and menu/modal
      transitions; Human vs Human moves/walls/pause/restart/finish/rematch/
      menu; Human vs AI profile wiring and pending-input gating; AI vs AI
      automated play/pause/rematch/menu; slow-worker UI responsiveness,
      snapshot safety, pause suspension, stale-result discard after restart;
      worker error reporting without retry loops; `QUIT` event clean exit.
- [ ] `tests/test_polish.py`: JSON settings persistence/defaults/corrupt-file
      fallback, sound toggle/missing-asset safety, non-blocking toast expiry
      and cleanup, visual-only pawn interpolation, button/toggle state drawing,
      settings modal theme application, and unavailable-action notifications.

### 8. UI Polish: Sound, Settings Persistence, Animation & Toasts

- [ ] Open **Settings** from the Start Menu. Toggle **Sound Effects**,
      **Shortest-Path Hints**, and **Midnight Slate Theme**; each applies
      immediately and the theme switches the menu backdrop/gameplay board.
- [ ] Confirm **settings.json** is created next to `main.py` after changing a
      preference (it is git-ignored). Close and relaunch `python main.py`;
      sound, hints, and theme choices must be restored.
- [ ] Delete or corrupt **settings.json** (e.g. write invalid JSON) and
      relaunch: the app must still open with safe defaults and no traceback.
- [ ] Hover/focus buttons with mouse and keyboard; verify hover, pressed,
      selected (mode/difficulty/settings rows), keyboard-focus glow, and
      disabled (sidebar **Undo**) states are visually distinct.
- [ ] Make a legal move and wall placement: the pawn glides smoothly to the
      confirmed destination while turn state, history, and AI timing stay
      authoritative/immediate. Restarting or leaving gameplay clears pending
      animations.
- [ ] Trigger an illegal move/wall, click the board while AI is thinking, or
      click disabled **Undo**: a toast appears at the bottom, fades out on its
      own without blocking clicks/keys/AI turns, and clears on navigation,
      restart, and exit.
- [ ] With sound enabled, verify subtle cues for button hover/click, accepted
      move/wall, invalid actions, and match completion; with sound disabled,
      all cues are silent. Deleting the optional `assets/audio/` folder must
      not crash the app (synthesized fallback or silent fallback is used).
