# Chess AI

A fully-featured desktop chess engine and game built from scratch in Python — complete with a custom AI, interactive UI, MP3 player, opponent chat, and match history. This started as my CS50 final project and has since grown into something I'm genuinely proud of as an independent piece of software.

---

## Overview

I've been fascinated by chess engines for a while — not just how they *play*, but how they *think*. This project gave me a real excuse to go deep on that. What you get is a polished desktop chess application powered by Pygame, with a hand-rolled minimax AI, alpha-beta pruning, a full board evaluation function, and enough UI features to feel like a complete product.

Legal move generation, check/checkmate/stalemate detection, castling, en passant, and pawn promotion are handled by the `python-chess` library. Everything else — the AI, the interface, the theming system, the music player, the chat integration — I built myself.

---

## Features

### Gameplay
- **Five AI difficulty levels** — from Amateur (random legal moves) up to Senior Master (depth-3 minimax, no noise, no mistakes). Each level has tuned search depth, mistake probability, candidate move count, and positional noise.
- **Two-player mode** — pass-and-play on the same machine.
- **Undo** — rewinds your last full turn, including the AI's response.
- **Move suggestion** — a dedicated help AI that runs a deeper search (depth 4) than even the strongest opponent level, so hints are actually meaningful.
- **Auto queen promotion** — pawns that reach the back rank promote instantly.
- **Clock support** — optional per-player countdown timer with configurable minutes (1–30). Flagging ends the game.

### Interface & Theming
- **12 board themes** — including Classic, Ocean, Forest, Graphite, Rose, Aurora, Volcano, Royal, Glacier, Neon, Marble, and Sunset. Five of these are animated with sine-wave shading and light sweep effects.
- **5 piece sets** — Neo, Classic, Blue Steel, Royal Gold, and Emerald, each with custom tinting and lift effects.
- **Light, Dark, and Auto UI modes** — Auto reads your system preference on macOS.
- **2D, 3D, and Auto board views** — the 3D mode renders shadow ellipses, beveled square edges, and elevated pieces.
- **Collapsible sidebars** — left panel for captured pieces and move history, right panel for controls and active panels.
- **Legal move highlights** and last-AI-move highlights.
- **Sound effects** — move, capture, check, and checkmate.

### Panels
- **Settings** — all display and gameplay options accessible mid-match.
- **Capture tracker** — shows pieces captured by each side, paginated for large captures.
- **Move history** — scrollable algebraic notation log.
- **Match history** — saves completed games locally for 7 days, with per-game detail view and deletion.
- **Opponent chat** — integrates with OpenAI's API (`gpt-4.1-mini` by default) to let you talk trash to your AI opponent mid-game. Set `OPENAI_API_KEY` in your environment to enable it.
- **MP3 player** — add songs, play/pause/seek/skip, and queue display. Supports mp3, ogg, wav, flac, m4a, and midi.

---

## Getting Started

### Requirements

```bash
pip install -r requirements.txt
```

### Run

```bash
python main.py
```

Or if you're using the bundled virtual environment:

```bash
venv/bin/python main.py
```

### Optional: AI Chat

Opponent chat is optional. Each person who runs the project can use their own OpenAI API key by setting it in their own terminal before starting the game. The key is read from the `OPENAI_API_KEY` environment variable, so it is not stored in the project files.

Do not write your real API key directly into `main.py`, `openai_chat.py`, or the README. Keep it private, because OpenAI API usage belongs to the account that owns the key.

```bash
export OPENAI_API_KEY=your_key_here
python main.py
```

If you use the bundled virtual environment:

```bash
OPENAI_API_KEY=your_key_here venv/bin/python main.py
```

For a permanent macOS or Linux setup, add it to your shell profile:

```bash
echo 'export OPENAI_API_KEY="your_key_here"' >> ~/.zshrc
source ~/.zshrc
venv/bin/python main.py
```

---

## Controls

| Key / Action | What it does |
|---|---|
| Click piece → click square | Move |
| `R` | Restart |
| `U` | Undo last turn |
| `S` | Get a move suggestion |
| `F` | Flip board |
| `T` | Cycle board theme |
| `V` | Cycle view mode (2D / 3D / Auto) |
| `H` | Toggle legal move highlights |
| `M` | Return to main menu |
| `Esc` | Quit |

---

## Project Structure

```
chess-ai/
├── main.py          # Game loop, state management, UI orchestration
├── ai.py            # Minimax engine, evaluation function, difficulty levels
├── board.py         # Board rendering, coordinate mapping, 2D/3D views
├── pieces.py        # Piece image loading, tinting, drawing
├── config.py        # Constants, color definitions, themes
├── utils.py         # Button class, text rendering, sound loading
├── openai_chat.py   # OpenAI Responses API integration
├── requirements.txt # pygame-ce, python-chess
└── assets/
    ├── images/      # Piece sprites and menu background
    └── sounds/      # WAV sound effects

```

---

## How the AI Works

The core engine lives in `ai.py` and is built around **minimax with alpha-beta pruning**. It searches a game tree of legal moves up to a configurable depth, assumes optimal play from both sides, and picks the move with the best evaluated outcome.

### Board Evaluation

The evaluation function scores any position by summing contributions from:

- **Material** — standard piece values (pawn 100, knight 320, bishop 330, rook 500, queen 900)
- **Piece-square tables** — positional bonuses per piece type, with a separate king endgame table
- **Mobility** — number of squares each non-pawn, non-king piece can attack, weighted by center control
- **Pawn structure** — penalties for doubled and isolated pawns, bonuses for passed pawns scaled by advancement
- **King safety** — pawn shield, file position, castling rights (disabled in endgame)
- **Development** — penalties for minor pieces still on their starting squares in the opening
- **Bishop pair** — bonus for holding both bishops
- **Rook activity** — bonuses for open/semi-open files and 7th rank occupancy
- **Threats** — penalties for hanging pieces (attacked but undefended)
- **Check bonus** — small bonus/penalty for giving or being in check

### Opening Book

The first four moves use a hand-coded opening book keyed on board FEN and side to move, covering common responses to 1.e4, 1.d4, 1.Nf3, and 1.c4.

### Quiescence Search

At leaf nodes (depth 0), the engine runs a shallow quiescence search over captures and promotions to avoid horizon-effect blunders from evaluating mid-capture positions.

### Difficulty Tuning

Each difficulty level controls search depth, the probability of picking a non-best candidate move, the size of the candidate pool, and the amount of random noise added to move scores — which creates a natural spectrum from chaotic beginner play to consistent master-level decisions.

---

## Background

This project grew out of my CS50 final submission. The original version had a basic minimax AI, a simple board renderer, and not much else. Over several subsequent iterations I rewrote the evaluation function from scratch, added the full theming and piece-set system, built out the sidebar panel architecture, integrated the music player and chat, and polished the UI to a point where it feels like a real application rather than a course exercise. The chess logic core is the same, but nearly everything around it is new.

---

## License

MIT
