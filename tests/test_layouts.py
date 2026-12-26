"""Run with: python -m unittest discover tests"""

import csv
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

from PIL import Image

from covergen.collage import CollageConfig, generate_collage, grid_layout, pages_layout, rows_layout, split_evenly
from covergen.cover_fetcher import fetch_covers_for_books
from covergen.csv_parser import Book, parse_goodreads_csv

SIZES = [(200, 300), (240, 300), (200, 310), (300, 300), (200, 300), (230, 300), (200, 300)]


class Layouts(unittest.TestCase):
    def test_grid_wraps_after_the_last_column(self):
        boxes = grid_layout(4, 620, 3, 10)
        self.assertEqual(boxes[0], (0, 0, 200, 300))
        self.assertEqual(boxes[3], (0, 310, 200, 300))

    def test_split_keeps_order_and_every_item(self):
        runs = split_evenly([5, 1, 1, 1, 1, 1], 2)
        self.assertEqual([list(run) for run in runs], [[0], [1, 2, 3, 4, 5]])

    def test_every_row_fills_the_width_without_cropping(self):
        boxes = rows_layout(SIZES, 1000, 10, rows=2)
        for y in {box[1] for box in boxes}:
            row = [box for box in boxes if box[1] == y]
            self.assertEqual(row[0][0], 0)
            self.assertEqual(row[-1][0] + row[-1][2], 1000)
        for (w, h), box in zip(SIZES, boxes):
            self.assertAlmostEqual(box[2] / box[3], w / h, delta=0.01)

    def test_area_follows_page_count(self):
        pages = [100, 400, 1600, 100, 100, 100, 100]
        areas = [w * h for _, _, w, h in pages_layout(SIZES, pages, 2000, 10, rows=2)]
        self.assertAlmostEqual(areas[1] / areas[0], 4, delta=0.1)
        self.assertAlmostEqual(areas[2] / areas[0], 16, delta=0.4)

    def test_books_stand_on_the_shelf_inside_the_width(self):
        boxes = pages_layout(SIZES, [100, 400, None, 100, 900, 100, 100], 1000, 10, rows=2)
        self.assertEqual(len({y + h for _, y, _, h in boxes}), 2)
        self.assertLessEqual(max(x + w for x, _, w, _ in boxes), 1000)

    def test_one_book_and_more_rows_than_books(self):
        for layout in (rows_layout, lambda *a, **k: pages_layout(a[0], [100] * len(a[0]), *a[1:], **k)):
            self.assertEqual(len(layout(SIZES[:1], 1000, 10)), 1)
            self.assertEqual(len(layout(SIZES[:2], 1000, 10, rows=5)), 2)


class Collage(unittest.TestCase):
    def test_every_layout_draws_covers_and_placeholders(self):
        with tempfile.TemporaryDirectory() as folder:
            cover = Path(folder) / 'cover.png'
            Image.new('RGB', (200, 300), 'red').save(cover)
            broken = Path(folder) / 'broken.png'
            broken.write_text('not an image')
            books = [(Book(str(i), 'A', None, None, None, 100), path) for i, path in enumerate([cover, None, broken])]
            for layout in ('grid', 'rows', 'pages'):
                output, failed = generate_collage(books, CollageConfig(layout=layout, columns=3, title='T'), Path(folder) / f'{layout}.png')
                with Image.open(output) as image:
                    self.assertEqual(image.width, 1440)
                self.assertEqual([book.title for book in failed], ['2'])


class Order(unittest.TestCase):
    def test_books_come_in_the_order_they_were_finished(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'books.csv'
            with open(path, 'w', newline='', encoding='utf-8') as f:
                csv.writer(f).writerows([
                    ['Title', 'Author', 'Number of Pages', 'Date Read'],
                    ['C', '', '', '2025/12/01'], ['A', '', '142', '2025/01/02'], ['B', '', '0', '2025/06/01'], ['Old', '', '9', '2024/01/01'],
                ])
            books = parse_goodreads_csv(path, year=2025)
        self.assertEqual([(book.title, book.pages) for book in books], [('A', 142), ('B', None), ('C', None)])

    def test_slow_downloads_do_not_change_the_order(self):
        def fetch(cache_dir, isbn, title, author):
            time.sleep(0.05 if title == 'slow' else 0)
            return Path(title)

        books = [Book(title, '', None, None, None) for title in ('slow', 'quick')]
        with patch('covergen.cover_fetcher.fetch_cover', fetch):
            self.assertEqual([path.name for _, path in fetch_covers_for_books(books)], ['slow', 'quick'])


if __name__ == '__main__':
    unittest.main()
