
"""Command-line interface for the Quoridor game."""

from simulation.game_controller import GameController, HUMAN_VS_HUMAN
from ai.agents_config import HUMAN_VS_AI, AI_VS_AI
from game.game_rules import validate_action
from game.wall_manager import HORIZONTAL, VERTICAL


def print_board(state):
    """Display the board with players and walls."""

    red = state["players"]["Red"]
    blue = state["players"]["Blue"]

    horizontal = state["walls"][HORIZONTAL]
    vertical = state["walls"][VERTICAL]

    print("\n" + "=" * 45)
    print("                 QUORIDOR")
    print("=" * 45)

    print(f"Red  position: {red['position']} | Walls: {red['walls_remaining']}")
    print(f"Blue position: {blue['position']} | Walls: {blue['walls_remaining']}")
    print("-" * 45)

    for row in range(9):
        line = f"{row} |"

        for col in range(9):
            position = (row, col)

            if position == red["position"]:
                line += " R "
            elif position == blue["position"]:
                line += " B "
            else:
                line += " . "

            if col < 8:
                if (row, col) in vertical or (row - 1, col) in vertical:
                    line += "|"
                else:
                    line += " "

        print(line)

        if row < 8:
            wall_line = "    "
            has_horizontal_wall = False

            for col in range(9):
                if (row, col) in horizontal or (row, col - 1) in horizontal:
                    wall_line += "---"
                    has_horizontal_wall = True
                else:
                    wall_line += "   "

                if col < 8:
                    wall_line += " "

            if has_horizontal_wall:
                print(wall_line)

    print("    " + " ".join(f"{col:^3}" for col in range(9)))
    print("-" * 45)
    print(f"Current turn: {state['current_player']}")
    print("=" * 45)


def read_human_action(state, side):
    """Read and validate a human player's action."""

    while True:
        print(f"\n{side}'s turn")
        print("Move:       m row col")
        print("Place wall: w row col h/v")
        print("Quit:       q")

        command = input("Your action: ").strip().lower()

        if command == "q":
            return None

        parts = command.split()

        try:
            if len(parts) == 3 and parts[0] == "m":
                row = int(parts[1])
                col = int(parts[2])

                action = {
                    "type": "move",
                    "destination": (row, col)
                }

            elif len(parts) == 4 and parts[0] == "w":
                row = int(parts[1])
                col = int(parts[2])

                if parts[3] == "h":
                    orientation = HORIZONTAL
                elif parts[3] == "v":
                    orientation = VERTICAL
                else:
                    print("Orientation must be h or v.")
                    continue

                action = {
                    "type": "wall",
                    "row": row,
                    "col": col,
                    "orientation": orientation
                }

            else:
                print("Invalid format. Please try again.")
                continue

            if validate_action(state, side, action):
                return action

            print("Invalid action! Choose another action.")

        except ValueError:
            print("Please enter valid numbers.")


def choose_difficulty():
    """Choose the AI search depth."""

    print("\nChoose AI difficulty:")
    print("1. Easy")
    print("2. Medium")
    print("3. Hard")

    while True:
        choice = input("Choice: ").strip()

        if choice == "1":
            return 1
        elif choice == "2":
            return 2
        elif choice == "3":
            return 3

        print("Please choose 1, 2, or 3.")


def choose_human_side():
    """Choose which side the human will play."""

    while True:
        choice = input("\nChoose your side (Red/Blue): ").strip().lower()

        if choice == "red":
            return "Red"
        elif choice == "blue":
            return "Blue"

        print("Please enter Red or Blue.")


def play_game(mode):
    """Start and run a game in the selected mode."""

    controller = GameController(
        input_provider=read_human_action,
        on_state_change=print_board
    )

    if mode == HUMAN_VS_HUMAN:
        controller.start_game(HUMAN_VS_HUMAN)

    elif mode == HUMAN_VS_AI:
        human_side = choose_human_side()
        ai_side = "Blue" if human_side == "Red" else "Red"

        depth = choose_difficulty()

        controller.start_game(
            HUMAN_VS_AI,
            ai_side=ai_side,
            red_depth=depth,
            blue_depth=depth
        )

    elif mode == AI_VS_AI:
        depth = choose_difficulty()

        controller.start_game(
            AI_VS_AI,
            red_depth=depth,
            blue_depth=depth
        )

    print("\nGame started!")

    try:
        while not controller.is_over():
            success = controller.execute_turn()

            if not success:
                if controller._last_input_empty:
                    print("\nGame stopped by the player.")
                    return

                print("\nThe action was rejected. Trying again...")

        print("\n" + "=" * 45)
        print(f"GAME OVER! Winner: {controller.state['winner']}")
        print("=" * 45)

    except KeyboardInterrupt:
        print("\n\nGame interrupted.")


def main():
    """Main CLI menu."""

    while True:
        print("\n" + "=" * 35)
        print("          QUORIDOR GAME")
        print("=" * 35)
        print("1. Human vs Human")
        print("2. Human vs AI")
        print("3. AI vs AI")
        print("4. Exit")

        choice = input("\nChoose an option: ").strip()

        if choice == "1":
            play_game(HUMAN_VS_HUMAN)

        elif choice == "2":
            play_game(HUMAN_VS_AI)

        elif choice == "3":
            play_game(AI_VS_AI)

        elif choice == "4":
            print("\nThanks for playing Quoridor!")
            break

        else:
            print("\nInvalid choice. Please choose from 1 to 4.")


if __name__ == "__main__":
    main()
