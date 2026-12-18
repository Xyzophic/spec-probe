"""Independent interpretation of the eight natural-language briefs."""


def intended(item: str, x: int, y: int) -> int:
    """Return the mask with bit z set for every permitted output byte z."""
    match item:
        case "channel":
            online = 0
            if x != 255:
                online |= 1 << x
            if y != 255:
                online |= 1 << y
            return online or (1 << 0)

        case "passes":
            if y == 0 or x < y:
                return 1 << 2
            return 1 << (1 if x == y else 0)

        case "pump":
            low, high = max(x, 12), min(y, 60)
            if low > high:
                return 1 << 0
            return (1 << (high + 1)) - (1 << low)

        case "refill":
            take = min(x, y, 30)
            allowed = 1 << take
            if take == x:
                allowed |= 1 << 0
            return allowed

        case "studio":
            if not (1 <= x <= 90 and y <= x):
                return 1 << 0
            return 1 << (1 if x <= 15 else 2)

        case "bids":
            if max(x, y) < 20:
                return 1 << 0
            if x == y:
                return (1 << 1) | (1 << 2)
            return 1 << (1 if x > y else 2)

        case "archive":
            if x == 0 or y == 0:
                return 1 << max(x, y)
            return 1 << min(x, y, 200)

        case "retry":
            if x == 0:
                return 1 << 0
            if y == 0:
                return (1 << (x + 1)) - 2
            return (1 << min(x, y)) | (1 << x)

        case _:
            raise ValueError(f"Unknown item {item!r}")
