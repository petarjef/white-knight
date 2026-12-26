"""Material questions: what does a capture win, and does a move give up a piece."""
from __future__ import annotations

import chess

VALUES = {chess.PAWN: 1, chess.KNIGHT: 3, chess.BISHOP: 3, chess.ROOK: 5, chess.QUEEN: 9, chess.KING: 0}


def captured_value(board: chess.Board, move: chess.Move) -> int:
    if board.is_en_passant(move):
        return 1
    victim = board.piece_type_at(move.to_square)
    return VALUES[victim] if victim and not board.is_castling(move) else 0


def capture_gain(board: chess.Board, square: chess.Square) -> int:
    """Material the side to move wins by capturing on one square, with best recaptures.

    Uses legal moves, so pinned defenders and attackers are handled.
    """
    captures = [m for m in board.generate_legal_moves(to_mask=chess.BB_SQUARES[square]) if board.is_capture(m)]
    if not captures:
        return 0
    move = min(captures, key=lambda m: (VALUES[board.piece_type_at(m.from_square)], -(m.promotion or 0)))
    gain = captured_value(board, move)
    if move.promotion:
        gain += VALUES[move.promotion] - 1
    board.push(move)
    gain -= capture_gain(board, square)
    board.pop()
    return max(0, gain)


def best_capture_gain(board: chess.Board) -> int:
    targets = {m.to_square for m in board.generate_legal_captures()}
    return max((capture_gain(board, square) for square in targets), default=0)


def is_sacrifice(board: chess.Board, move: chess.Move) -> bool:
    """Whether the move lets the opponent win a piece (not just a pawn) by force on one square."""
    won = captured_value(board, move)
    if move.promotion:
        won += VALUES[move.promotion] - 1
    mover = board.turn
    after = board.copy(stack=False)
    after.push(move)
    for square in chess.SquareSet(after.occupied_co[mover] & ~after.pawns & ~after.kings):
        lost = capture_gain(after, square)
        if lost - won < 2:
            continue
        # A trade in disguise is no sacrifice: taking the piece leaves as much hanging in return.
        for reply in after.generate_legal_moves(to_mask=chess.BB_SQUARES[square]):
            then = after.copy(stack=False)
            then.push(reply)
            if best_capture_gain(then) < lost - 1 or any(_mates(then, m) for m in then.legal_moves):
                return True
    return False


def _mates(board: chess.Board, move: chess.Move) -> bool:
    if not board.gives_check(move):
        return False
    board.push(move)
    mate = board.is_checkmate()
    board.pop()
    return mate
