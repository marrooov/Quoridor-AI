# Quoridor AI

A standalone Python/Pygame desktop Quoridor game with a Minimax/Alpha-Beta AI.

## Run

```bash
cd quoridor-ai
python -m pip install pygame-ce
python main.py
```

`quoridor-ai/main.py` is the application entry point. It opens the branded
Start Menu and integrates Human vs Human, Human vs AI, and AI vs AI modes,
the gameplay HUD/board, pause/game-over overlays, and background AI turns.

Preferences (sound effects, shortest-path hints, and the tabletop theme) are
saved to `settings.json` next to `main.py`. The file is optional and
git-ignored; missing or corrupt files fall back to safe defaults. Sound cues
work without bundled audio assets (synthesized fallback) and can be disabled
in Settings.

## Tests

```bash
cd quoridor-ai
python -m unittest discover -s tests
```

See [`quoridor-ai/MANUAL_TESTING.md`](quoridor-ai/MANUAL_TESTING.md) for the
full manual integration test checklist covering every screen transition, each
game mode, AI responsiveness, pause/resume, rematch, and clean exit.
