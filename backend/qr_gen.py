"""Standards-compliant QR Code SVG generator in pure Python (zero dependencies).
Supports ISO/IEC 18004 Byte mode, Error Correction Level M, Versions 1 to 4
(encodes payloads up to 62 UTF-8 bytes — plenty for registration IDs & QR tokens).
"""

# GF(256) with primitive polynomial 0x11D
_EXP = [0] * 512
_LOG = [0] * 256
_x = 1
for _i in range(255):
    _EXP[_i] = _x
    _LOG[_x] = _i
    _x <<= 1
    if _x & 0x100:
        _x ^= 0x11D
for _i in range(255, 512):
    _EXP[_i] = _EXP[_i - 255]


def _gf_mul(a: int, b: int) -> int:
    if a == 0 or b == 0:
        return 0
    return _EXP[_LOG[a] + _LOG[b]]


def _rs_generator(degree: int) -> list[int]:
    poly = [1]
    for i in range(degree):
        new_poly = [0] * (len(poly) + 1)
        factor = _EXP[i]
        for j, coef in enumerate(poly):
            new_poly[j] ^= coef
            new_poly[j + 1] ^= _gf_mul(coef, factor)
        poly = new_poly
    return poly


def _rs_remainder(data: list[int], ec_len: int) -> list[int]:
    gen = _rs_generator(ec_len)
    buf = data[:] + [0] * ec_len
    for i in range(len(data)):
        coef = buf[i]
        if coef != 0:
            for j in range(1, len(gen)):
                buf[i + j] ^= _gf_mul(gen[j], coef)
    return buf[len(data):]


# (version, total_data_bytes, ec_bytes_per_block, blocks, alignment_centers) — ECC Level M
_VERSION_SPECS = [
    (1, 16, 10, 1, []),
    (2, 28, 16, 1, [6, 18]),
    (3, 44, 26, 1, [6, 22]),
    (4, 64, 18, 2, [6, 26]),
]


def _pick_version(payload_len: int):
    for ver, data_cw, ec_cw, blocks, aligns in _VERSION_SPECS:
        # 4-bit mode + 8-bit char count + payload bytes + 4-bit terminator
        if payload_len <= data_cw - 2:
            return ver, data_cw, ec_cw, blocks, aligns
    raise ValueError("QR payload too long (max 62 bytes).")


def _encode_codewords(payload: bytes, data_cw: int, ec_cw: int, blocks: int) -> list[int]:
    bits: list[int] = []

    def push(val: int, length: int):
        for i in range(length - 1, -1, -1):
            bits.append((val >> i) & 1)

    push(0b0100, 4)  # Byte mode
    push(len(payload), 8)
    for b in payload:
        push(b, 8)
    remaining = data_cw * 8 - len(bits)
    push(0, min(4, remaining))
    while len(bits) % 8 != 0:
        bits.append(0)
    data_bytes = []
    for i in range(0, len(bits), 8):
        val = 0
        for j in range(8):
            val = (val << 1) | bits[i + j]
        data_bytes.append(val)
    pads = [0xEC, 0x11]
    p_idx = 0
    while len(data_bytes) < data_cw:
        data_bytes.append(pads[p_idx % 2])
        p_idx += 1

    if blocks == 1:
        return data_bytes + _rs_remainder(data_bytes, ec_cw)

    # Interleave for multi-block (Version 4-M: 2 blocks of 32 data + 18 EC)
    block_size = data_cw // blocks
    data_blocks = [data_bytes[i * block_size:(i + 1) * block_size] for i in range(blocks)]
    ec_blocks = [_rs_remainder(db, ec_cw) for db in data_blocks]
    out = []
    for col in range(block_size):
        for b in data_blocks:
            out.append(b[col])
    for col in range(ec_cw):
        for e in ec_blocks:
            out.append(e[col])
    return out


def _place_finder(grid, reserved, r: int, c: int, size: int):
    for dr in range(-1, 8):
        for dc in range(-1, 8):
            rr, cc = r + dr, c + dc
            if 0 <= rr < size and 0 <= cc < size:
                if 0 <= dr <= 6 and 0 <= dc <= 6:
                    is_dark = (
                        dr in (0, 6)
                        or dc in (0, 6)
                        or (2 <= dr <= 4 and 2 <= dc <= 4)
                    )
                    grid[rr][cc] = 1 if is_dark else 0
                else:
                    grid[rr][cc] = 0
                reserved[rr][cc] = True


def _place_alignment(grid, reserved, r: int, c: int):
    for dr in range(-2, 3):
        for dc in range(-2, 3):
            is_dark = max(abs(dr), abs(dc)) in (0, 2)
            grid[r + dr][c + dc] = 1 if is_dark else 0
            reserved[r + dr][c + dc] = True


def _format_bits_m(mask: int) -> int:
    # ECC Level M = 00
    data = (0b00 << 3) | mask
    rem = data << 10
    poly = 0b10100110111
    for i in range(4, -1, -1):
        if rem & (1 << (i + 10)):
            rem ^= poly << i
    return ((data << 10) | rem) ^ 0b101010000010010


def _apply_format(grid, size: int, mask: int):
    bits = _format_bits_m(mask)
    for i in range(15):
        bit = (bits >> i) & 1
        # Copy 1
        if i < 6:
            grid[i][8] = bit
        elif i < 8:
            grid[i + 1][8] = bit
        else:
            grid[size - 15 + i][8] = bit
        # Copy 2
        if i < 8:
            grid[8][size - i - 1] = bit
        elif i < 9:
            grid[8][15 - i] = bit
        else:
            grid[8][15 - i - 1] = bit


def _mask_cond(mask: int, r: int, c: int) -> bool:
    if mask == 0:
        return (r + c) % 2 == 0
    if mask == 1:
        return r % 2 == 0
    if mask == 2:
        return c % 3 == 0
    if mask == 3:
        return (r + c) % 3 == 0
    if mask == 4:
        return ((r // 2) + (c // 3)) % 2 == 0
    if mask == 5:
        return ((r * c) % 2) + ((r * c) % 3) == 0
    if mask == 6:
        return (((r * c) % 2) + ((r * c) % 3)) % 2 == 0
    return (((r + c) % 2) + ((r * c) % 3)) % 2 == 0


def _penalty(grid, size: int) -> int:
    score = 0
    for r in range(size):
        run = 1
        for c in range(1, size):
            if grid[r][c] == grid[r][c - 1]:
                run += 1
            else:
                if run >= 5:
                    score += run - 2
                run = 1
        if run >= 5:
            score += run - 2
    for c in range(size):
        run = 1
        for r in range(1, size):
            if grid[r][c] == grid[r - 1][c]:
                run += 1
            else:
                if run >= 5:
                    score += run - 2
                run = 1
        if run >= 5:
            score += run - 2
    for r in range(size - 1):
        for c in range(size - 1):
            v = grid[r][c]
            if v == grid[r][c + 1] == grid[r + 1][c] == grid[r + 1][c + 1]:
                score += 3
    dark = sum(sum(row) for row in grid)
    pct = (dark * 100) / (size * size)
    score += int(abs(pct - 50) // 5) * 10
    return score


def build_qr_matrix(text: str) -> list[list[int]]:
    payload = text.encode("utf-8")
    ver, data_cw, ec_cw, blocks, aligns = _pick_version(len(payload))
    size = 17 + 4 * ver
    codewords = _encode_codewords(payload, data_cw, ec_cw, blocks)

    base = [[0] * size for _ in range(size)]
    reserved = [[False] * size for _ in range(size)]

    _place_finder(base, reserved, 0, 0, size)
    _place_finder(base, reserved, 0, size - 7, size)
    _place_finder(base, reserved, size - 7, 0, size)

    # Timing patterns
    for i in range(8, size - 8):
        val = 1 if i % 2 == 0 else 0
        base[6][i] = val
        base[i][6] = val
        reserved[6][i] = True
        reserved[i][6] = True

    # Alignment patterns
    for r in aligns:
        for c in aligns:
            if not reserved[r][c]:
                _place_alignment(base, reserved, r, c)

    # Dark module
    base[size - 8][8] = 1
    reserved[size - 8][8] = True

    # Reserve format info cells
    for i in range(9):
        reserved[8][i] = True
        reserved[i][8] = True
    for i in range(8):
        reserved[8][size - 1 - i] = True
        reserved[size - 1 - i][8] = True

    # Data bits zig-zag placement
    bit_stream = []
    for cw in codewords:
        for b in range(7, -1, -1):
            bit_stream.append((cw >> b) & 1)

    bi = 0
    col = size - 1
    upward = True
    while col > 0:
        if col == 6:
            col -= 1
        rows = range(size - 1, -1, -1) if upward else range(size)
        for r in rows:
            for dc in (0, -1):
                cc = col + dc
                if not reserved[r][cc]:
                    base[r][cc] = bit_stream[bi] if bi < len(bit_stream) else 0
                    bi += 1
        col -= 2
        upward = not upward

    # Select lowest-penalty mask
    best_grid = None
    best_score = 10**9
    for mask in range(8):
        cand = [row[:] for row in base]
        for r in range(size):
            for c in range(size):
                if not reserved[r][c] and _mask_cond(mask, r, c):
                    cand[r][c] ^= 1
        _apply_format(cand, size, mask)
        sc = _penalty(cand, size)
        if sc < best_score:
            best_score = sc
            best_grid = cand
    return best_grid


def render_qr_svg(
    text: str,
    fg: str = "#2D2622",
    bg: str = "#FFFFFF",
    quiet_zone: int = 4,
    size_px: int = 260,
) -> str:
    matrix = build_qr_matrix(text)
    dim = len(matrix)
    vb = dim + quiet_zone * 2
    rects = []
    for r, row in enumerate(matrix):
        for c, cell in enumerate(row):
            if cell:
                rects.append(f'<rect x="{c + quiet_zone}" y="{r + quiet_zone}" width="1" height="1"/>')
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {vb} {vb}" '
        f'width="{size_px}" height="{size_px}" shape-rendering="crispEdges" role="img" '
        f'aria-label="QR Code for {text}">'
        f'<rect width="{vb}" height="{vb}" fill="{bg}"/>'
        f'<g fill="{fg}">{"".join(rects)}</g>'
        f"</svg>"
    )
