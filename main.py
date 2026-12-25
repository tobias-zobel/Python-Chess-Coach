import os

import chess
import chess.engine
import chess.pgn
import chess.svg
from dotenv import load_dotenv
from google import genai

load_dotenv()
API_KEY = os.getenv("API_KEY")

PGN_FILE = "chess_game.pgn"
STOCKFISH_PATH = "./stockfish/stockfish-windows-x86-64-universal.exe"

# Threshold/Delta when a blunder is being added to the report
Centipawn_loss = 100


# function to analyze a given pgn with stockfish
def analyze_game(PGN_FILE, STOCKFISH_PATH):
    blunder_list = []

    with open(PGN_FILE, encoding="utf-8") as pgn:
        game = chess.pgn.read_game(pgn)

    if game is None:
        raise ValueError("PGN file is empty or invalid.")

    board = game.board()
    engine = chess.engine.SimpleEngine.popen_uci(STOCKFISH_PATH)

    for move_index, move in enumerate(game.mainline_moves(), start=1):
        # Analyzing current position
        last_analysis = engine.analyse(board, chess.engine.Limit(time=0.1))
        last_eval = last_analysis["score"].pov(board.turn).score(mate_score=10000)

        best_move = last_analysis.get("pv", [None])[0]
        best_move_notation = board.san(best_move) if best_move else "Unknown"
        last_fen = board.fen()

        played_move_notation = board.san(move)
        on_move = "White" if board.turn == chess.WHITE else "Black"

        # Save board state BEFORE pushing the move (needed for SVG)
        board_before = board.copy()

        # Moving to next position
        board.push(move)

        # Analyzing new position after the move (negated because turn switched!)
        new_analysis = engine.analyse(board, chess.engine.Limit(time=0.1))
        new_eval = -new_analysis["score"].pov(board.turn).score(mate_score=10000)

        loss = last_eval - new_eval

        if (
            loss > Centipawn_loss
            and best_move_notation != played_move_notation
            and best_move
        ):
            blunder_list.append(
                {
                    "move": f"{(move_index + 1) // 2}. ({on_move})",
                    "played_move": played_move_notation,
                    "best_move": best_move_notation,
                    "centipawn_loss": round(loss / 100, 1),
                    "fen": last_fen,
                    # Extra fields for Board (SVG) generation (not sent to Gemini)
                    "_board_before": board_before,
                    "_played_move_obj": move,
                    "_best_move_obj": best_move,
                }
            )

    engine.quit()
    blunder_list.sort(key=lambda x: x["centipawn_loss"], reverse=True)

    return blunder_list[:3], dict(game.headers)


# Function to generate a svg (image) of the position the blunder occurs
def generate_board_svg(
    board: chess.Board, played_move: chess.Move, best_move: chess.Move, filename: str
) -> str:
    # Draw arrows for the played move and the best move
    board_data = chess.svg.board(
        board=board,
        arrows=[(best_move.from_square, best_move.to_square)],
        lastmove=played_move,
        orientation=board.turn,
        size=400,
    )

    os.makedirs("images", exist_ok=True)
    filepath = os.path.join("images", filename)

    with open(filepath, "w", encoding="utf-8") as f:
        f.write(board_data)

    return filepath


# Function to generate a report/summary of the analyzed blunders of a match
def generate_summary(blunders, headers):
    client = genai.Client(api_key=API_KEY)

    # Filter out the internal chess objects before sending to Gemini
    blunders_for_prompt = [
        {k: v for k, v in b.items() if not k.startswith("_")} for b in blunders
    ]

    prompt = f"""
    You are a chess coach. 
    Analyze the following chess game between {headers.get("White", "White")} and {headers.get("Black", "Black")}. 
    The result of the game was {headers.get("Result", "?")}.
    Here are the top blunders stockfish found in the game: {blunders_for_prompt}
   
    Task: Provide a detailed summary of the game, mistakes, and blunders made by both players. 
    Also give a very brief explanation of the value of centipawn loss. 
    Offer insights into how these blunders affected the outcome of the game and suggest strategies for improvement.
    
    Format your answer as markdown. For each blunder you discuss, include the exact markdown image tag using its provided `image_path` (e.g. `![Blunder 1](images/blunder_1.svg)`) directly inside that blunder's section, right below the heading/metadata and before your explanation. 
    Also include the move number, the player who made the blunder, the move played, the best move suggested by Stockfish, the FEN notation, and the centipawn loss for each blunder.

    IMPORTANT:
    Also include the ideas of each tactic or strategy that was missed due to the blunder. Explain why the best move was better and how it could have changed the course of the game.
"""

    response = client.models.generate_content(
        model="gemini-3.5-flash",
        contents=prompt,
    )

    return response.text


if __name__ == "__main__":
    print("Analyzing the chess game...")
    blunders, headers = analyze_game(PGN_FILE, STOCKFISH_PATH)

    if not blunders:
        print("No significant blunders found in the game.")
    else:
        print(f"{len(blunders)} blunders found. Generating position images...")
        for i, b in enumerate(blunders, start=1):
            img_name = f"blunder_{i}.svg"
            img_path = generate_board_svg(
                b["_board_before"],
                b["_played_move_obj"],
                b["_best_move_obj"],
                img_name,
            )
            b["image_path"] = img_path.replace("\\", "/")

        print("Generating summary...")
        summary = generate_summary(blunders, headers)

        with open("game_summary.md", "w", encoding="utf-8") as summary_file:
            summary_file.write(summary)

        print("Done: Game summary generated and saved to 'game_summary.md'.")
