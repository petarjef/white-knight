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


def _won_by(board: chess.Board, move: chess.Move) -> int:
    return captured_value(board, move) + (VALUES[move.promotion] - 1 if move.promotion else 0)


def given_up(board: chess.Board, move: chess.Move) -> list[chess.Square]:
    """Where the move lets the opponent win a piece (not just a pawn) by force."""
    won = _won_by(board, move)
    mover = board.turn
    after = board.copy(stack=False)
    after.push(move)
    squares = []
    for square in chess.SquareSet(after.occupied_co[mover] & ~after.pawns & ~after.kings):
        lost = capture_gain(after, square)
        if lost - won < 2:
            continue
        # A trade in disguise is no sacrifice: taking the piece leaves as much hanging in return.
        # Compared with the whole piece, because taking back on its square is one of those returns.
        whole = VALUES[after.piece_type_at(square)]
        for reply in after.generate_legal_moves(to_mask=chess.BB_SQUARES[square]):
            then = after.copy(stack=False)
            then.push(reply)
            if best_capture_gain(then) < whole - 1 or any(_mates(then, m) for m in then.legal_moves):
                squares.append(square)
                break
    return squares


def net_loss(board: chess.Board, move: chess.Move) -> int:
    """The most the opponent can win with the next capture, less what the move itself won."""
    after = board.copy(stack=False)
    after.push(move)
    return best_capture_gain(after) - _won_by(board, move)


def unavoidable_loss(board: chess.Board) -> int:
    """What the side to move loses even with the most careful move. Below 2 every piece can be kept."""
    least = 100
    for move in board.legal_moves:
        least = min(least, net_loss(board, move))
        if least < 2:
            break
    return least


def is_threat(board: chess.Board, move: chess.Move) -> bool:
    """Whether the move threatens mate next, or attacks two valuable pieces at once with one piece."""
    mover = board.turn
    after = board.copy(stack=False)
    after.push(move)
    if not after.is_check():
        again = after.copy(stack=False)
        again.push(chess.Move.null())
        if any(_mates(again, reply) for reply in list(again.legal_moves)):
            return True
    if capture_gain(after, move.to_square):
        return False
    own = VALUES[after.piece_type_at(move.to_square)]
    targets = 0
    for square in after.attacks(move.to_square) & after.occupied_co[not mover]:
        kind = after.piece_type_at(square)
        loose = VALUES[kind] >= 3 and not after.attackers(not mover, square)
        targets += kind == chess.KING or loose or VALUES[kind] > max(own, 2)
    return targets >= 2


def _balance(board: chess.Board, color: chess.Color) -> int:
    return sum(VALUES[p.piece_type] * (1 if p.color == color else -1) for p in board.piece_map().values())


def material_after(board: chess.Board, line: list[str], plies: int = 6, settled: bool = False) -> int:
    """Material gained or lost by the side to move after the first moves of an engine line,
    and after the captures that follow them if it has to be settled."""
    mover, start = board.turn, _balance(board, board.turn)
    board = board.copy(stack=False)
    for ply, uci in enumerate(line):
        move = chess.Move.from_uci(uci)
        if ply >= plies and not (settled and board.is_capture(move)):
            break
        board.push(move)
    return _balance(board, mover) - start


def won_back(board: chess.Board, line: list[str], moves: int) -> bool:
    """Whether the engine's line returns an accepted sacrifice within this many further moves."""
    mover, start = board.turn, _balance(board, board.turn)
    board = board.copy(stack=False)
    taken = False
    for ply, uci in enumerate(line[:1 + 2 * moves]):
        board.push(chess.Move.from_uci(uci))
        if ply % 2:
            taken = taken or _balance(board, mover) < start
        elif ply and taken and _balance(board, mover) - best_capture_gain(board) >= start:
            return True
    return False


def _mates(board: chess.Board, move: chess.Move) -> bool:
    if not board.gives_check(move):
        return False
    board.push(move)
    mate = board.is_checkmate()
    board.pop()
    return mate
