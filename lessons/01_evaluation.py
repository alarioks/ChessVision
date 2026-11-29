"""Lesson 1: evaluate chess predictions without downloading any ML packages.

All boards are synthetic examples. This script does not recognize images.
Square order is a8 through h8, then a7 through h7, down to a1 through h1.
Uppercase pieces are white, lowercase pieces are black, '.' means empty.
"""

from collections import Counter


CLASSES = frozenset(".PNBRQKpnbrqk")
START = (
    "rnbqkbnr"
    "pppppppp"
    "........"
    "........"
    "........"
    "........"
    "PPPPPPPP"
    "RNBQKBNR"
)


def evaluate(targets: list[str], predictions: list[str]) -> dict[str, float]:
    """Return scores for equally sized collections of 64-square boards.

    Balanced accuracy averages recall over classes present in the targets.
    This matters: a dataset missing a class cannot measure its recall.
    """
    if not targets or len(targets) != len(predictions):
        raise ValueError("Supply equal, nonzero numbers of target/predicted boards.")
    for board in [*targets, *predictions]:
        if len(board) != 64 or not set(board) <= CLASSES:
            raise ValueError("Each board must contain 64 valid piece/empty symbols.")

    counts = Counter("".join(targets))
    correct = Counter()
    for target, prediction in zip(targets, predictions):
        for actual, guessed in zip(target, prediction):
            if actual == guessed:
                correct[actual] += 1

    return {
        "square_accuracy": sum(correct.values()) / (64 * len(targets)),
        "balanced_accuracy": sum(correct[c] / counts[c] for c in counts) / len(counts),
        "exact_board_accuracy": sum(t == p for t, p in zip(targets, predictions)) / len(targets),
    }


def main() -> None:
    # A baseline is a simple reference against which to judge future models.
    # Always guessing empty looks surprisingly good because half this board is empty.
    # Change one black rook into a black queen for the second failure case.
    one_error = "q" + START[1:]
    print("Synthetic examples on the starting position; no training has occurred.\n")
    print(f"{'Prediction':<24} {'Square':>10} {'Balanced':>10} {'Exact board':>12}")
    for name, prediction in [
        ("Always empty", "." * 64),
        ("One wrong square", one_error),
        ("Perfect", START),
    ]:
        scores = evaluate([START], [prediction])
        print(
            f"{name:<24} {scores['square_accuracy']:>10.2%}"
            f" {scores['balanced_accuracy']:>10.2%}"
            f" {scores['exact_board_accuracy']:>12.2%}"
        )

    print("\nAlways empty: 32 correct squares, but no pieces recognized.")
    print("One wrong square: 63/64 correct, but the position is still wrong.")
    print("Balanced accuracy gives each represented class equal weight.")
    print("\nThought experiment: if each square were independently 99% correct,")
    print(f"the probability of all 64 being correct would be 0.99**64 = {0.99**64:.1%}.")
    print("Real errors are correlated; this is an illustration, not a measured result.")
    print("\nTry replacing both black rooks with queens. Predict each score first.")
    print("Next: make one camera image into 64 correctly oriented square crops.")


if __name__ == "__main__":
    main()
