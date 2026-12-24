# Python-Chess-Coach
Python script that detects chess blunders from PGN files using Stockfish and generates coaching feedback via the Gemini API

## Requirements

- Python 3.10+
- [Stockfish](https://stockfishchess.org/download/)
- Gemini API key ([Google AI Studio](https://aistudio.google.com/))

## Usage

0. Install all requirements and add your API-Key to .env
1. Paste your game pgn in chess_game
2. Run cmd in the folder and execute python main.py
3. Open game_summary.md 

## Setup

1. Install dependencies:
   ```cmd
   pip install chess google-genai python-dotenv

## Todo / Ideas
  - add svg boards (visualization) for better understanding and better workflow
  - maybe a simple web ui for drag and drop pgn
  - creating profiles for better learning recommendations 
