"""Simple text tables for the console."""


def format_table(headers: list[str], rows: list[list]) -> str:
    """Return a text table with aligned columns. Every cell is turned into text."""
    text_rows = [[str(cell) for cell in row] for row in rows]
    widths = [len(header) for header in headers]
    for row in text_rows:
        for index, cell in enumerate(row):
            widths[index] = max(widths[index], len(cell))

    def make_line(cells: list[str]) -> str:
        return " | ".join(cell.ljust(widths[i]) for i, cell in enumerate(cells))

    lines = [make_line(headers), "-+-".join("-" * width for width in widths)]
    lines.extend(make_line(row) for row in text_rows)
    return "\n".join(lines)


def print_table(headers: list[str], rows: list[list]) -> None:
    """Print a table to the console."""
    print(format_table(headers, rows))
