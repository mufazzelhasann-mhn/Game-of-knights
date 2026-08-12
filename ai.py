import math
import random

import chess


CHECKMATE_SCORE = 100000
QUIESCENCE_DEPTH = 1

PIECE_VALUES = {
    chess.PAWN: 100,
    chess.KNIGHT: 320,
    chess.BISHOP: 330,
    chess.ROOK: 500,
    chess.QUEEN: 900,
    chess.KING: 0,
}

DIFFICULTIES = [
    {"name": "Amateur AI", "depth": 0, "mistake_chance": 1.0, "top_moves": 20, "noise": 0},
    {"name": "Senior AI", "depth": 1, "mistake_chance": 0.16, "top_moves": 3, "noise": 35},
    {"name": "Expert AI", "depth": 2, "mistake_chance": 0.06, "top_moves": 2, "noise": 16},
    {"name": "Master AI", "depth": 3, "mistake_chance": 0.04, "top_moves": 2, "noise": 12},
    {"name": "Senior Master AI", "depth": 3, "mistake_chance": 0.0, "top_moves": 1, "noise": 0},
]

PIECE_SQUARE_TABLES = {
    chess.PAWN: [
        0, 0, 0, 0, 0, 0, 0, 0,
        4, 8, 8, -6, -6, 8, 8, 4,
        6, 6, 12, 18, 18, 12, 6, 6,
        8, 8, 18, 32, 32, 18, 8, 8,
        14, 14, 24, 38, 38, 24, 14, 14,
        24, 24, 36, 48, 48, 36, 24, 24,
        70, 70, 70, 70, 70, 70, 70, 70,
        0, 0, 0, 0, 0, 0, 0, 0,
    ],
    chess.KNIGHT: [
        -50, -36, -28, -28, -28, -28, -36, -50,
        -36, -18, 0, 4, 4, 0, -18, -36,
        -28, 4, 12, 18, 18, 12, 4, -28,
        -28, 8, 20, 26, 26, 20, 8, -28,
        -28, 4, 20, 26, 26, 20, 4, -28,
        -28, 8, 12, 18, 18, 12, 8, -28,
        -36, -18, 0, 8, 8, 0, -18, -36,
        -50, -36, -28, -28, -28, -28, -36, -50,
    ],
    chess.BISHOP: [
        -22, -12, -12, -12, -12, -12, -12, -22,
        -12, 8, 0, 0, 0, 0, 8, -12,
        -12, 12, 12, 12, 12, 12, 12, -12,
        -12, 0, 12, 16, 16, 12, 0, -12,
        -12, 8, 12, 16, 16, 12, 8, -12,
        -12, 0, 16, 12, 12, 16, 0, -12,
        -12, 0, 0, 0, 0, 0, 0, -12,
        -22, -12, -12, -12, -12, -12, -12, -22,
    ],
    chess.ROOK: [
        0, 0, 4, 8, 8, 4, 0, 0,
        -4, 0, 0, 0, 0, 0, 0, -4,
        -4, 0, 0, 0, 0, 0, 0, -4,
        -4, 0, 0, 0, 0, 0, 0, -4,
        -4, 0, 0, 0, 0, 0, 0, -4,
        -4, 0, 0, 0, 0, 0, 0, -4,
        8, 14, 14, 14, 14, 14, 14, 8,
        0, 0, 4, 8, 8, 4, 0, 0,
    ],
    chess.QUEEN: [
        -20, -10, -10, -5, -5, -10, -10, -20,
        -10, 0, 0, 0, 0, 0, 0, -10,
        -10, 0, 5, 5, 5, 5, 0, -10,
        -5, 0, 5, 5, 5, 5, 0, -5,
        0, 0, 5, 5, 5, 5, 0, -5,
        -10, 5, 5, 5, 5, 5, 0, -10,
        -10, 0, 5, 0, 0, 0, 0, -10,
        -20, -10, -10, -5, -5, -10, -10, -20,
    ],
    chess.KING: [
        20, 30, 10, 0, 0, 10, 30, 20,
        20, 20, 0, 0, 0, 0, 20, 20,
        -10, -20, -20, -20, -20, -20, -20, -10,
        -20, -30, -30, -40, -40, -30, -30, -20,
        -30, -40, -40, -50, -50, -40, -40, -30,
        -30, -40, -40, -50, -50, -40, -40, -30,
        -30, -40, -40, -50, -50, -40, -40, -30,
        -30, -40, -40, -50, -50, -40, -40, -30,
    ],
}

KING_ENDGAME_TABLE = [
    -50, -30, -30, -30, -30, -30, -30, -50,
    -30, -10, 0, 0, 0, 0, -10, -30,
    -30, 0, 20, 30, 30, 20, 0, -30,
    -30, 0, 30, 40, 40, 30, 0, -30,
    -30, 0, 30, 40, 40, 30, 0, -30,
    -30, 0, 20, 30, 30, 20, 0, -30,
    -30, -10, 0, 0, 0, 0, -10, -30,
    -50, -30, -30, -30, -30, -30, -30, -50,
]

OPENING_BOOK = {
    (chess.STARTING_BOARD_FEN, chess.WHITE): ["e2e4", "d2d4", "g1f3", "c2c4"],
    ("rnbqkbnr/pppppppp/8/8/4P3/8/PPPP1PPP/RNBQKBNR", chess.BLACK): ["e7e5", "c7c5", "e7e6", "c7c6", "g8f6"],
    ("rnbqkbnr/pppppppp/8/8/3P4/8/PPP1PPPP/RNBQKBNR", chess.BLACK): ["d7d5", "g8f6", "e7e6", "c7c5"],
    ("rnbqkbnr/pppppppp/8/8/8/5N2/PPPPPPPP/RNBQKB1R", chess.BLACK): ["d7d5", "g8f6", "c7c5", "e7e6"],
    ("rnbqkbnr/pppppppp/8/8/2P5/8/PP1PPPPP/RNBQKBNR", chess.BLACK): ["e7e5", "g8f6", "c7c5", "e7e6"],
    ("rnbqkbnr/pppp1ppp/8/4p3/4P3/8/PPPP1PPP/RNBQKBNR", chess.WHITE): ["g1f3", "b1c3", "f1c4", "d2d4"],
    ("rnbqkbnr/pp1ppppp/8/2p5/4P3/8/PPPP1PPP/RNBQKBNR", chess.WHITE): ["g1f3", "d2d4", "b1c3", "c2c3"],
    ("rnbqkbnr/ppp1pppp/8/3p4/3P4/8/PPP1PPPP/RNBQKBNR", chess.WHITE): ["c2c4", "g1f3", "b1c3", "c1f4"],
    ("rnbqkb1r/pppppppp/5n2/8/4P3/8/PPPP1PPP/RNBQKBNR", chess.WHITE): ["e4e5", "b1c3", "g1f3", "d2d3"],
}

CENTER_SQUARES = {chess.D4, chess.E4, chess.D5, chess.E5}
EXTENDED_CENTER = {
    chess.C3, chess.D3, chess.E3, chess.F3,
    chess.C4, chess.D4, chess.E4, chess.F4,
    chess.C5, chess.D5, chess.E5, chess.F5,
    chess.C6, chess.D6, chess.E6, chess.F6,
}


class SearchTimeout(Exception):
    pass


def random_ai_move(board):
    legal_moves = list(board.legal_moves)
    if legal_moves:
        return random.choice(legal_moves)
    return None


def ai_move(board, difficulty_index):
    difficulty = DIFFICULTIES[difficulty_index]

    if difficulty["depth"] == 0:
        return random_ai_move(board)

    legal_moves = list(board.legal_moves)
    if not legal_moves:
        return None

    immediate_mate = _immediate_checkmate(board, legal_moves)
    if immediate_mate:
        return immediate_mate

    book_move = _opening_book_move(board, difficulty)
    if book_move:
        return book_move

    scored_moves = _score_root_moves(board, difficulty["depth"])
    if not scored_moves:
        return random_ai_move(board)

    scored_moves.sort(
        key=lambda item: (item[1], _move_priority(board, item[0])),
        reverse=board.turn == chess.WHITE,
    )
    if board.turn == chess.BLACK:
        scored_moves.sort(key=lambda item: (item[1], -_move_priority(board, item[0])))

    if _has_forced_mate(scored_moves, board.turn):
        return scored_moves[0][0]

    top_count = min(difficulty["top_moves"], len(scored_moves))
    candidates = scored_moves[:top_count]

    if random.random() < difficulty["mistake_chance"] and len(candidates) > 1:
        return random.choice(candidates[1:])[0]

    noise = difficulty["noise"]
    if noise:
        noisy_candidates = []
        for move, score in candidates:
            noisy_candidates.append((move, score + random.uniform(-noise, noise)))
        noisy_candidates.sort(key=lambda item: item[1], reverse=board.turn == chess.WHITE)
        return noisy_candidates[0][0]

    return scored_moves[0][0]


def suggestion_ai_move(board):
    legal_moves = list(board.legal_moves)
    if not legal_moves:
        return None

    immediate_mate = _immediate_checkmate(board, legal_moves)
    if immediate_mate:
        return immediate_mate

    expert_settings = {"depth": 4, "mistake_chance": 0.0, "top_moves": 1, "noise": 0}
    book_move = _opening_book_move(board, expert_settings)
    if book_move:
        return book_move

    scored_moves = _score_root_moves(board, expert_settings["depth"])
    if not scored_moves:
        return random_ai_move(board)

    scored_moves.sort(
        key=lambda item: (item[1], _move_priority(board, item[0])),
        reverse=board.turn == chess.WHITE,
    )
    if board.turn == chess.BLACK:
        scored_moves.sort(key=lambda item: (item[1], -_move_priority(board, item[0])))

    return scored_moves[0][0]


def _opening_book_move(board, difficulty):
    if board.fullmove_number > 4 or board.is_check():
        return None

    moves = OPENING_BOOK.get((board.board_fen(), board.turn), [])
    legal_book_moves = [chess.Move.from_uci(move) for move in moves if chess.Move.from_uci(move) in board.legal_moves]
    if not legal_book_moves:
        return None

    top_count = min(difficulty["top_moves"], len(legal_book_moves))
    if difficulty["noise"] and top_count > 1:
        return random.choice(legal_book_moves[:top_count])

    return legal_book_moves[0]


def _immediate_checkmate(board, legal_moves):
    for move in _order_moves(board, legal_moves):
        board.push(move)
        is_mate = board.is_checkmate()
        board.pop()
        if is_mate:
            return move
    return None


def _score_root_moves(board, depth):
    scored_moves = []

    for move in _order_moves(board, list(board.legal_moves)):
        board.push(move)
        score = _minimax(board, depth - 1, -math.inf, math.inf)
        board.pop()
        scored_moves.append((move, score))

    return scored_moves


def _minimax(board, depth, alpha, beta):
    if board.is_checkmate():
        ply_penalty = max(0, 10 - depth)
        return -CHECKMATE_SCORE + ply_penalty if board.turn == chess.WHITE else CHECKMATE_SCORE - ply_penalty

    if board.is_stalemate() or board.is_insufficient_material():
        return 0

    if depth == 0:
        return _quiescence(board, alpha, beta, QUIESCENCE_DEPTH)

    if board.turn == chess.WHITE:
        best_score = -math.inf
        for move in _order_moves(board, list(board.legal_moves)):
            board.push(move)
            score = _minimax(board, depth - 1, alpha, beta)
            board.pop()
            best_score = max(best_score, score)
            alpha = max(alpha, best_score)
            if alpha >= beta:
                break
        return best_score

    best_score = math.inf
    for move in _order_moves(board, list(board.legal_moves)):
        board.push(move)
        score = _minimax(board, depth - 1, alpha, beta)
        board.pop()
        best_score = min(best_score, score)
        beta = min(beta, best_score)
        if alpha >= beta:
            break
    return best_score


def _quiescence(board, alpha, beta, depth):
    stand_pat = _evaluate_board(board)

    if depth == 0:
        return stand_pat

    tactical_moves = _tactical_moves(board)
    if not tactical_moves:
        return stand_pat

    if board.turn == chess.WHITE:
        if stand_pat >= beta:
            return beta
        alpha = max(alpha, stand_pat)

        best_score = stand_pat
        for move in tactical_moves:
            board.push(move)
            score = _quiescence(board, alpha, beta, depth - 1)
            board.pop()
            best_score = max(best_score, score)
            alpha = max(alpha, score)
            if alpha >= beta:
                break
        return best_score

    if stand_pat <= alpha:
        return alpha
    beta = min(beta, stand_pat)

    best_score = stand_pat
    for move in tactical_moves:
        board.push(move)
        score = _quiescence(board, alpha, beta, depth - 1)
        board.pop()
        best_score = min(best_score, score)
        beta = min(beta, score)
        if alpha >= beta:
            break
    return best_score


def _evaluate_board(board):
    if board.is_checkmate():
        return -CHECKMATE_SCORE if board.turn == chess.WHITE else CHECKMATE_SCORE

    if board.is_stalemate() or board.is_insufficient_material():
        return 0

    score = 0
    endgame = _is_endgame(board)

    for square, piece in board.piece_map().items():
        piece_score = PIECE_VALUES[piece.piece_type]
        piece_score += _piece_square_bonus(piece, square, endgame)
        score += piece_score if piece.color == chess.WHITE else -piece_score

    score += _mobility_score(board)
    score += _pawn_structure_score(board, chess.WHITE)
    score -= _pawn_structure_score(board, chess.BLACK)
    score += _king_safety_score(board, chess.WHITE, endgame)
    score -= _king_safety_score(board, chess.BLACK, endgame)
    score += _development_score(board, chess.WHITE)
    score -= _development_score(board, chess.BLACK)
    score += _bishop_pair_score(board)
    score += _rook_activity_score(board)
    score += _threat_score(board)

    if board.is_check():
        score += -45 if board.turn == chess.WHITE else 45

    return score


def _piece_square_bonus(piece, square, endgame):
    table_square = square if piece.color == chess.WHITE else chess.square_mirror(square)

    if piece.piece_type == chess.KING and endgame:
        return KING_ENDGAME_TABLE[table_square]

    return PIECE_SQUARE_TABLES[piece.piece_type][table_square]


def _is_endgame(board):
    queens = len(board.pieces(chess.QUEEN, chess.WHITE)) + len(board.pieces(chess.QUEEN, chess.BLACK))
    minor_major_material = 0

    for piece_type in (chess.KNIGHT, chess.BISHOP, chess.ROOK):
        minor_major_material += len(board.pieces(piece_type, chess.WHITE)) * PIECE_VALUES[piece_type]
        minor_major_material += len(board.pieces(piece_type, chess.BLACK)) * PIECE_VALUES[piece_type]

    return queens == 0 or minor_major_material <= 2600


def _mobility_score(board):
    score = 0

    for square, piece in board.piece_map().items():
        if piece.piece_type in (chess.PAWN, chess.KING):
            continue

        mobility = len(board.attacks(square))
        center_control = len(board.attacks(square) & CENTER_SQUARES)
        piece_score = mobility + center_control * 3
        score += piece_score if piece.color == chess.WHITE else -piece_score

    return score


def _pawn_structure_score(board, color):
    pawns = list(board.pieces(chess.PAWN, color))
    enemy_pawns = list(board.pieces(chess.PAWN, not color))
    score = 0

    files = [0] * 8
    for square in pawns:
        files[chess.square_file(square)] += 1

    for file_index, count in enumerate(files):
        if count > 1:
            score -= 14 * (count - 1)

        if count and _is_open_file(file_index, pawns):
            score += 4

    for square in pawns:
        file_index = chess.square_file(square)
        rank_index = chess.square_rank(square)

        neighboring_files = [value for value in (file_index - 1, file_index + 1) if 0 <= value <= 7]
        if all(files[value] == 0 for value in neighboring_files):
            score -= 12

        if _is_passed_pawn(square, color, enemy_pawns):
            advancement = rank_index if color == chess.WHITE else 7 - rank_index
            score += 18 + advancement * 8

    return score


def _is_open_file(file_index, pawns):
    return not any(chess.square_file(square) == file_index for square in pawns)


def _is_passed_pawn(square, color, enemy_pawns):
    file_index = chess.square_file(square)
    rank_index = chess.square_rank(square)

    for enemy_square in enemy_pawns:
        enemy_file = chess.square_file(enemy_square)
        enemy_rank = chess.square_rank(enemy_square)

        if abs(enemy_file - file_index) > 1:
            continue

        if color == chess.WHITE and enemy_rank > rank_index:
            return False
        if color == chess.BLACK and enemy_rank < rank_index:
            return False

    return True


def _king_safety_score(board, color, endgame):
    if endgame:
        return 0

    king_square = board.king(color)
    if king_square is None:
        return 0

    score = 0
    king_file = chess.square_file(king_square)
    king_rank = chess.square_rank(king_square)

    if king_file in (1, 2, 6):
        score += 25
    elif king_file in (3, 4):
        score -= 30

    shield_rank = king_rank + (1 if color == chess.WHITE else -1)
    if 0 <= shield_rank <= 7:
        for file_index in range(max(0, king_file - 1), min(7, king_file + 1) + 1):
            shield_square = chess.square(file_index, shield_rank)
            piece = board.piece_at(shield_square)
            if piece and piece.color == color and piece.piece_type == chess.PAWN:
                score += 10
            else:
                score -= 7

    if board.has_kingside_castling_rights(color) or board.has_queenside_castling_rights(color):
        score += 10

    return score


def _development_score(board, color):
    score = 0
    start_rank = 0 if color == chess.WHITE else 7
    minor_start_squares = [
        chess.square(1, start_rank),
        chess.square(2, start_rank),
        chess.square(5, start_rank),
        chess.square(6, start_rank),
    ]

    for square in minor_start_squares:
        piece = board.piece_at(square)
        if piece and piece.color == color and piece.piece_type in (chess.KNIGHT, chess.BISHOP):
            score -= 10

    queen_start = chess.D1 if color == chess.WHITE else chess.D8
    queen = board.piece_at(queen_start)
    if queen is None or queen.color != color or queen.piece_type != chess.QUEEN:
        minor_pieces_home = sum(1 for square in minor_start_squares if board.piece_at(square))
        if minor_pieces_home >= 2 and board.fullmove_number <= 12:
            score -= 12

    return score


def _bishop_pair_score(board):
    score = 0
    if len(board.pieces(chess.BISHOP, chess.WHITE)) >= 2:
        score += 35
    if len(board.pieces(chess.BISHOP, chess.BLACK)) >= 2:
        score -= 35
    return score


def _rook_activity_score(board):
    score = 0
    for color in (chess.WHITE, chess.BLACK):
        sign = 1 if color == chess.WHITE else -1
        own_pawns = board.pieces(chess.PAWN, color)
        enemy_pawns = board.pieces(chess.PAWN, not color)

        for rook_square in board.pieces(chess.ROOK, color):
            file_index = chess.square_file(rook_square)
            own_on_file = any(chess.square_file(square) == file_index for square in own_pawns)
            enemy_on_file = any(chess.square_file(square) == file_index for square in enemy_pawns)

            if not own_on_file and not enemy_on_file:
                score += sign * 18
            elif not own_on_file:
                score += sign * 10

            rank_index = chess.square_rank(rook_square)
            if (color == chess.WHITE and rank_index == 6) or (color == chess.BLACK and rank_index == 1):
                score += sign * 15

    return score


def _threat_score(board):
    score = 0

    for square, piece in board.piece_map().items():
        if piece.piece_type == chess.KING:
            continue

        attackers = board.attackers(not piece.color, square)
        defenders = board.attackers(piece.color, square)
        if attackers and not defenders:
            hanging_penalty = min(160, PIECE_VALUES[piece.piece_type] // 3)
            score += -hanging_penalty if piece.color == chess.WHITE else hanging_penalty

    return score


def _order_moves(board, moves):
    return sorted(moves, key=lambda move: _move_priority(board, move), reverse=True)


def _tactical_moves(board):
    moves = [
        move for move in board.legal_moves
        if board.is_capture(move) or move.promotion
    ]
    return _order_moves(board, moves)


def _move_priority(board, move):
    priority = 0

    if board.is_capture(move):
        attacker = board.piece_at(move.from_square)
        victim = _captured_piece(board, move)
        if attacker and victim:
            priority += 10 * PIECE_VALUES[victim.piece_type] - PIECE_VALUES[attacker.piece_type]
        else:
            priority += 400

    if move.promotion:
        priority += PIECE_VALUES.get(move.promotion, 0)

    if board.gives_check(move):
        priority += 90

    if board.is_castling(move):
        priority += 45

    if move.to_square in CENTER_SQUARES:
        priority += 20
    elif move.to_square in EXTENDED_CENTER:
        priority += 8

    moving_piece = board.piece_at(move.from_square)
    if moving_piece and moving_piece.piece_type in (chess.KNIGHT, chess.BISHOP):
        if _is_minor_piece_development(moving_piece, move.from_square, move.to_square):
            priority += 18

    board.push(move)
    if board.is_checkmate():
        priority += CHECKMATE_SCORE
    board.pop()

    return priority


def _captured_piece(board, move):
    victim = board.piece_at(move.to_square)
    if victim:
        return victim

    if board.is_en_passant(move):
        direction = -1 if board.turn == chess.WHITE else 1
        captured_square = chess.square(chess.square_file(move.to_square), chess.square_rank(move.to_square) + direction)
        return board.piece_at(captured_square)

    return None


def _is_minor_piece_development(piece, from_square, to_square):
    start_rank = 0 if piece.color == chess.WHITE else 7
    from_rank = chess.square_rank(from_square)
    to_rank = chess.square_rank(to_square)

    if from_rank != start_rank:
        return False

    if piece.color == chess.WHITE:
        return to_rank > from_rank
    return to_rank < from_rank


def _has_forced_mate(scored_moves, turn):
    if not scored_moves:
        return False

    best_score = scored_moves[0][1]
    if turn == chess.WHITE:
        return best_score >= CHECKMATE_SCORE - 100
    return best_score <= -CHECKMATE_SCORE + 100
