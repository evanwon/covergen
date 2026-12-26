"""Parse Goodreads CSV export files."""

import csv
from dataclasses import dataclass
from pathlib import Path
from typing import Optional


@dataclass
class Book:
    """Represents a book from Goodreads export."""
    title: str
    author: str
    isbn: Optional[str]
    isbn13: Optional[str]
    date_read: Optional[str]
    pages: Optional[int] = None

    @property
    def best_isbn(self) -> Optional[str]:
        """Return ISBN13 if available, otherwise ISBN10."""
        # Clean up ISBNs - Goodreads wraps them in ="..."
        isbn13 = self._clean_isbn(self.isbn13)
        isbn = self._clean_isbn(self.isbn)
        return isbn13 or isbn

    @staticmethod
    def _clean_isbn(value: Optional[str]) -> Optional[str]:
        """Remove Goodreads formatting from ISBN values."""
        if not value:
            return None
        # Remove ="..." wrapper that Goodreads uses
        cleaned = value.strip().strip('="').strip('"')
        if not cleaned or cleaned == "":
            return None
        return cleaned


def _parse_pages(value: Optional[str]) -> Optional[int]:
    """Goodreads leaves the page count empty (or 0) for some editions."""
    try:
        return int(value) or None
    except (TypeError, ValueError):
        return None


def parse_goodreads_csv(
    filepath: Path,
    year: Optional[int] = None
) -> list[Book]:
    """
    Parse a Goodreads CSV export and return list of books.

    Args:
        filepath: Path to the Goodreads CSV export file
        year: Optional year to filter by (based on Date Read)

    Returns:
        List of Book objects, in the order they were finished
    """
    books = []

    with open(filepath, newline='', encoding='utf-8') as f:
        reader = csv.DictReader(f)

        for row in reader:
            book = Book(
                title=row.get('Title', ''),
                author=row.get('Author', ''),
                isbn=row.get('ISBN', ''),
                isbn13=row.get('ISBN13', ''),
                date_read=row.get('Date Read', ''),
                pages=_parse_pages(row.get('Number of Pages')),
            )

            # Filter by year if specified
            if year is not None:
                if not book.date_read:
                    continue
                # Date Read format is YYYY/MM/DD
                try:
                    read_year = int(book.date_read.split('/')[0])
                    if read_year != year:
                        continue
                except (ValueError, IndexError):
                    continue

            books.append(book)

    # Oldest first, so a collage reads in the order the books were finished.
    # YYYY/MM/DD sorts as text; undated books go last.
    books.sort(key=lambda b: b.date_read or '9999')
    return books
