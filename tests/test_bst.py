"""Pengujian PriceTree. Jalankan: ``python -m unittest discover -s tests -v`` atau ``pytest``."""
import os
import random
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from bst import (BinarySearchTree, DuplicateProductIDError, InvalidRangeError,  # noqa: E402
                 ProductNotFoundError, linear_search_by_price, same_shape)
from controller import PriceTreeController  # noqa: E402
from product import PriceTreeError, Product, ValidationError  # noqa: E402
from storage import StorageError, read_products_csv, write_products_csv  # noqa: E402

DATASET = Path(__file__).resolve().parents[1] / "dataset" / "products_original.csv"


def P(pid, price, name="Item", category="Cat", stock=1):
    return Product(pid, name, category, price, stock)


def build(prices):
    tree = BinarySearchTree()
    for i, price in enumerate(prices, start=1):
        tree.insert(P(f"X{i:03d}", price))
    return tree


def shape(tree):
    """Representasi tuple (harga, kiri, kanan) untuk membandingkan struktur."""
    def rec(node):
        return None if node is None else (node.price, rec(node.left), rec(node.right))
    return rec(tree.root)


class TestProductValidation(unittest.TestCase):
    def test_invalid_price(self):
        for bad in ("abc", "", None, -5, 0, "0", 12.5, float("nan"), True):
            with self.assertRaises(ValidationError, msg=repr(bad)):
                P("A1", bad)

    def test_negative_stock(self):
        with self.assertRaises(ValidationError):
            P("A1", 1000, stock=-1)
        with self.assertRaises(ValidationError):
            P("A1", 1000, stock="abc")

    def test_empty_fields(self):
        with self.assertRaises(ValidationError):
            Product("", "n", "c", 100, 1)
        with self.assertRaises(ValidationError):
            Product("A", "  ", "c", 100, 1)

    def test_price_string_formats(self):
        self.assertEqual(P("A", "450000").price, 450000)
        self.assertEqual(P("A", "Rp 450.000").price, 450000)


class TestEmptyAndSingle(unittest.TestCase):
    def test_empty_tree(self):
        t = BinarySearchTree()
        self.assertTrue(t.is_empty())
        self.assertIsNone(t.find_min())
        self.assertIsNone(t.find_max())
        self.assertEqual(t.height(), -1)
        self.assertEqual(t.count_nodes(), 0)
        self.assertEqual(t.count_products(), 0)
        self.assertEqual(t.count_leaves(), 0)
        self.assertEqual(t.traverse("inorder"), [])
        self.assertEqual(t.traverse("levelorder"), [])
        self.assertTrue(t.validate())
        self.assertFalse(t.search(100).ok)
        self.assertEqual(t.range_search(1, 100).nodes, [])
        self.assertIsNone(t.successor(10))
        self.assertIsNone(t.snapshot())
        with self.assertRaises(ProductNotFoundError):
            t.delete("X")

    def test_single_node(self):
        t = build([500])
        self.assertEqual(t.height(), 0)
        self.assertEqual(t.count_nodes(), 1)
        self.assertEqual(t.count_leaves(), 1)
        self.assertEqual(t.find_min().price, 500)
        self.assertEqual(t.find_max().price, 500)
        self.assertEqual(t.depth(500), 0)
        res = t.delete("X001")
        self.assertEqual(res.case, "leaf")
        self.assertTrue(t.is_empty())
        self.assertTrue(t.validate())


class TestInsertSearch(unittest.TestCase):
    def setUp(self):
        self.tree = build([50, 30, 70, 20, 40, 60, 80])

    def test_multiple_nodes_structure(self):
        self.assertEqual(shape(self.tree),
                         (50, (30, (20, None, None), (40, None, None)),
                          (70, (60, None, None), (80, None, None))))
        self.assertEqual(self.tree.height(), 2)
        self.assertEqual(self.tree.count_leaves(), 4)
        self.assertTrue(self.tree.validate())

    def test_search_found_path_and_comparisons(self):
        res = self.tree.search(60)
        self.assertTrue(res.ok)
        self.assertEqual(res.path, [50, 70, 60])
        self.assertEqual(res.comparisons, 3)
        self.assertEqual([p.price for p in res.products], [60])

    def test_search_missing_price(self):
        res = self.tree.search(65)
        self.assertFalse(res.ok)
        self.assertEqual(res.path, [50, 70, 60])
        self.assertEqual(res.products, [])

    def test_search_invalid_price(self):
        for bad in ("abc", "", -1, 0):
            with self.assertRaises(ValidationError):
                self.tree.search(bad)

    def test_duplicate_prices_share_node(self):
        self.tree.insert(P("D1", 40))
        self.tree.insert(P("D2", 40))
        self.assertEqual(self.tree.count_nodes(), 7)
        self.assertEqual(self.tree.count_products(), 9)
        res = self.tree.search(40)
        self.assertEqual(sorted(p.product_id for p in res.products), ["D1", "D2", "X005"])
        self.assertTrue(self.tree.validate())

    def test_duplicate_product_id_rejected(self):
        with self.assertRaises(DuplicateProductIDError):
            self.tree.insert(P("X001", 999))
        self.assertEqual(self.tree.count_products(), 7)
        self.assertTrue(self.tree.validate())

    def test_depth(self):
        self.assertEqual(self.tree.depth(50), 0)
        self.assertEqual(self.tree.depth(20), 2)
        self.assertIsNone(self.tree.depth(999))

    def test_find_by_id_scan(self):
        product, comparisons = self.tree.find_by_id_scan("X003")
        self.assertEqual(product.price, 70)
        self.assertGreaterEqual(comparisons, 1)
        self.assertIsNone(self.tree.find_by_id_scan("NOPE")[0])


class TestTraversal(unittest.TestCase):
    def setUp(self):
        self.tree = build([50, 30, 70, 20, 40, 60, 80])

    def prices(self, order):
        return [n.price for n in self.tree.traverse(order)]

    def test_orders(self):
        self.assertEqual(self.prices("inorder"), [20, 30, 40, 50, 60, 70, 80])
        self.assertEqual(self.prices("preorder"), [50, 30, 20, 40, 70, 60, 80])
        self.assertEqual(self.prices("postorder"), [20, 40, 30, 60, 80, 70, 50])
        self.assertEqual(self.prices("levelorder"), [50, 30, 70, 20, 40, 60, 80])
        self.assertEqual(self.prices("Level Order"), [50, 30, 70, 20, 40, 60, 80])

    def test_unknown_order(self):
        with self.assertRaises(ValueError):
            self.tree.traverse("zigzag")

    def test_all_products_sorted(self):
        prices = [p.price for p in self.tree.all_products()]
        self.assertEqual(prices, sorted(prices))


class TestMinMaxNeighbours(unittest.TestCase):
    def setUp(self):
        self.tree = build([50, 30, 70, 20, 40, 60, 80])

    def test_min_max(self):
        self.assertEqual(self.tree.find_min().price, 20)
        self.assertEqual(self.tree.find_max().price, 80)
        self.assertEqual(self.tree.min_path(), [50, 30, 20])
        self.assertEqual(self.tree.max_path(), [50, 70, 80])

    def test_successor_predecessor(self):
        self.assertEqual(self.tree.successor(50).price, 60)
        self.assertEqual(self.tree.successor(45).price, 50)
        self.assertEqual(self.tree.predecessor(50).price, 40)
        self.assertEqual(self.tree.predecessor(45).price, 40)
        self.assertIsNone(self.tree.successor(80))
        self.assertIsNone(self.tree.predecessor(20))


class TestRangeSearch(unittest.TestCase):
    def setUp(self):
        self.tree = build([50, 30, 70, 20, 40, 60, 80])

    def test_range(self):
        res = self.tree.range_search(35, 65)
        self.assertEqual([n.price for n in res.nodes], [40, 50, 60])
        self.assertEqual(len(res.products), 3)

    def test_range_inclusive_and_empty(self):
        self.assertEqual([n.price for n in self.tree.range_search(20, 20).nodes], [20])
        self.assertEqual(self.tree.range_search(81, 100).nodes, [])
        self.assertFalse(self.tree.range_search(41, 49).ok)

    def test_invalid_range(self):
        with self.assertRaises(InvalidRangeError):
            self.tree.range_search(100, 10)
        with self.assertRaises(ValidationError):
            self.tree.range_search("a", 10)
        with self.assertRaises(InvalidRangeError):
            self.tree.range_search(-5, 10)

    def test_range_matches_bruteforce(self):
        rnd = random.Random(7)
        prices = rnd.sample(range(1, 1000), 120)
        tree = build(prices)
        for _ in range(100):
            lo, hi = sorted(rnd.sample(range(0, 1100), 2))
            got = [n.price for n in tree.range_search(lo, hi).nodes]
            self.assertEqual(got, sorted(p for p in prices if lo <= p <= hi))

    def test_range_prunes(self):
        tree = build(random.Random(1).sample(range(1, 10000), 500))
        res = tree.range_search(5000, 5010)
        self.assertLess(res.comparisons, 100)


class TestDeletion(unittest.TestCase):
    def test_delete_leaf(self):
        t = build([50, 30, 70, 20, 40, 60, 80])
        res = t.delete("X004")      # harga 20
        self.assertEqual(res.case, "leaf")
        self.assertEqual(shape(t)[1], (30, None, (40, None, None)))
        self.assertTrue(t.validate())

    def test_delete_one_child(self):
        t = build([50, 30, 70, 20])
        res = t.delete("X002")      # harga 30, hanya anak kiri 20
        self.assertEqual(res.case, "one-child")
        self.assertEqual(shape(t), (50, (20, None, None), (70, None, None)))
        self.assertTrue(t.validate())
        t2 = build([50, 30, 70, 80])
        self.assertEqual(t2.delete("X003").case, "one-child")   # 70 hanya anak kanan
        self.assertEqual(shape(t2), (50, (30, None, None), (80, None, None)))

    def test_delete_two_children_successor_is_right_child(self):
        t = build([50, 30, 70, 20, 40, 60, 80])
        res = t.delete("X002")      # harga 30, successor = 40 (anak kanan langsung)
        self.assertEqual(res.case, "two-children")
        self.assertEqual(shape(t)[1], (40, (20, None, None), None))
        self.assertTrue(t.validate())

    def test_delete_two_children_deep_successor(self):
        t = build([50, 30, 80, 70, 90, 60, 75])
        res = t.delete("X001")      # root 50; successor = 60 (terdalam di kiri subtree kanan)
        self.assertEqual(res.case, "two-children")
        self.assertEqual(t.root.price, 60)
        self.assertEqual(shape(t), (60, (30, None, None),
                                    (80, (70, None, (75, None, None)), (90, None, None))))
        self.assertTrue(t.validate())

    def test_delete_root_with_one_child(self):
        t = build([50, 30])
        t.delete("X001")
        self.assertEqual(t.root.price, 30)
        self.assertTrue(t.validate())

    def test_delete_only_target_when_duplicate_price(self):
        t = build([50, 30, 70])
        t.insert(P("D1", 30))
        res = t.delete("X002")
        self.assertEqual(res.case, "shared-node")
        self.assertEqual(t.count_nodes(), 3)
        self.assertEqual([p.product_id for p in t.search(30).products], ["D1"])
        res = t.delete("D1")
        self.assertEqual(res.case, "leaf")
        self.assertEqual(t.count_nodes(), 2)
        self.assertFalse(t.search(30).ok)
        self.assertTrue(t.validate())

    def test_delete_missing_id(self):
        t = build([50])
        with self.assertRaises(ProductNotFoundError):
            t.delete("NOPE")
        with self.assertRaises(ValidationError):
            t.delete("  ")

    def test_id_reusable_after_delete(self):
        t = build([50, 30])
        t.delete("X002")
        t.insert(P("X002", 99))
        self.assertTrue(t.validate())

    def test_randomized_against_reference_model(self):
        rnd = random.Random(2024)
        tree = BinarySearchTree()
        model = {}
        counter = 0
        for step in range(3000):
            if model and rnd.random() < 0.45:
                pid = rnd.choice(list(model))
                tree.delete(pid)
                del model[pid]
            else:
                counter += 1
                pid = f"R{counter}"
                price = rnd.randint(1, 150)          # banyak duplikat
                tree.insert(P(pid, price))
                model[pid] = price
            if step % 50 == 0:
                self.assertTrue(tree.validate(), tree.validation_errors())
        self.assertTrue(tree.validate())
        self.assertEqual(tree.count_products(), len(model))
        self.assertEqual(sorted(p.price for p in tree.all_products()), sorted(model.values()))
        self.assertEqual(tree.count_nodes(), len(set(model.values())))


class TestUpdate(unittest.TestCase):
    def setUp(self):
        self.tree = build([50, 30, 70, 20, 40, 60, 80])

    def test_update_non_price_fields(self):
        before = shape(self.tree)
        res = self.tree.update("X002", name="Baru", category="Kat", stock=99)
        self.assertEqual(res.case, "in-place")
        p = self.tree.get_product("X002")
        self.assertEqual((p.name, p.category, p.stock, p.price), ("Baru", "Kat", 99, 30))
        self.assertEqual(shape(self.tree), before)

    def test_update_price_moves_node(self):
        res = self.tree.update("X002", price=65)
        self.assertEqual(res.case, "reinsert")
        self.assertFalse(self.tree.search(30).ok)
        self.assertTrue(self.tree.search(65).ok)
        self.assertEqual(self.tree.get_product("X002").price, 65)
        self.assertTrue(self.tree.validate())
        self.assertEqual(self.tree.count_products(), 7)

    def test_update_price_into_existing_price(self):
        self.tree.update("X002", price=70)
        self.assertEqual(len(self.tree.search(70).products), 2)
        self.assertTrue(self.tree.validate())

    def test_update_invalid_leaves_tree_untouched(self):
        before = shape(self.tree)
        for kwargs in ({"price": "abc"}, {"price": -1}, {"stock": -3}, {"name": " "}):
            with self.assertRaises(ValidationError):
                self.tree.update("X002", **kwargs)
        self.assertEqual(shape(self.tree), before)
        self.assertEqual(self.tree.get_product("X002").price, 30)
        self.assertTrue(self.tree.validate())

    def test_update_missing_id(self):
        with self.assertRaises(ProductNotFoundError):
            self.tree.update("NOPE", stock=1)


class TestTraceFidelity(unittest.TestCase):
    """Langkah animasi harus berasal dari algoritma nyata."""

    def test_search_trace_matches_path(self):
        t = build([50, 30, 70, 20, 40, 60, 80])
        res = t.search(40, trace=True)
        currents = [next(p for p, r in s.states.items() if r == "current")
                    for s in res.steps if "current" in s.states.values()]
        self.assertEqual(list(dict.fromkeys(currents)), [50, 30])
        self.assertEqual(res.path, [50, 30, 40])
        self.assertEqual(res.steps[-1].states.get(40), "target")
        self.assertTrue(all(s.snapshot is not None for s in res.steps))

    def test_insert_trace_final_snapshot_matches_tree(self):
        t = build([50, 30, 70])
        res = t.insert(P("N1", 40), trace=True)
        self.assertTrue(same_shape(res.steps[-1].snapshot, t.snapshot()))
        self.assertFalse(same_shape(res.steps[0].snapshot, t.snapshot()))
        self.assertIn("inserted", res.steps[-2].states.values())

    def test_delete_trace_final_snapshot_matches_tree(self):
        for prices, pid in (([50, 30, 70, 20, 40, 60, 80], "X001"),
                            ([50, 30, 80, 70, 90, 60, 75], "X001"),
                            ([50, 30, 70], "X002"),
                            ([50, 30, 20], "X002")):
            t = build(prices)
            res = t.delete(pid, trace=True)
            self.assertTrue(same_shape(res.steps[-1].snapshot, t.snapshot()), (prices, pid))
            self.assertTrue(any("deleted" in s.states.values() for s in res.steps)
                            or res.case == "shared-node")

    def test_trace_does_not_change_outcome(self):
        a, b = build([50, 30, 70, 20]), build([50, 30, 70, 20])
        a.insert(P("N", 25), trace=True)
        b.insert(P("N", 25), trace=False)
        self.assertEqual(shape(a), shape(b))


class TestStructuralPatterns(unittest.TestCase):
    def test_ascending_degenerates_to_list(self):
        t = build(range(1, 201))
        self.assertEqual(t.height(), 199)
        self.assertEqual(t.search(200).comparisons, 200)
        self.assertTrue(t.validate())

    def test_deep_tree_no_recursion_error(self):
        t = build(range(1, 5001))
        self.assertEqual(t.height(), 4999)
        self.assertTrue(t.validate())
        self.assertEqual(len(t.traverse("postorder")), 5000)
        self.assertIsNotNone(t.snapshot())
        self.assertEqual(t.clone().count_nodes(), 5000)

    def test_clone_is_independent(self):
        t = build([50, 30, 70])
        c = t.clone()
        c.delete("X001")
        self.assertEqual(t.count_products(), 3)
        self.assertEqual(c.count_products(), 2)

    def test_linear_search(self):
        items = [P(f"L{i}", price) for i, price in enumerate([5, 7, 9, 7], 1)]
        matches, comps = linear_search_by_price(items, 7)
        self.assertEqual((len(matches), comps), (1, 2))
        matches, comps = linear_search_by_price(items, 7, find_all=True)
        self.assertEqual((len(matches), comps), (2, 4))
        self.assertEqual(linear_search_by_price(items, 1), ([], 4))


class TestValidatorDetectsCorruption(unittest.TestCase):
    def test_detects_bad_order(self):
        t = build([50, 30, 70])
        t.root.left.price = 99
        self.assertFalse(t.validate())


class TestStorageAndController(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        self.csv = self.dir / "work.csv"
        self.csv.write_text(DATASET.read_text(encoding="utf-8"), encoding="utf-8")

    def tearDown(self):
        self.tmp.cleanup()

    def test_dataset_has_at_least_30_products_with_duplicate_prices(self):
        products = read_products_csv(DATASET)
        self.assertGreaterEqual(len(products), 30)
        tree = BinarySearchTree.from_products(products)
        self.assertLess(tree.count_nodes(), tree.count_products())
        self.assertTrue(tree.validate())

    def test_load_add_edit_delete_keep_csv_in_sync(self):
        c = PriceTreeController(self.csv)
        c.load_initial()
        n = c.tree.count_products()
        c.add_product("P900", "Item Baru", "Test", "123.000", "5")
        c.edit_product("P900", price=124000, stock=7)
        c.delete_product("P001")
        reloaded = BinarySearchTree.from_products(read_products_csv(self.csv))
        self.assertEqual(reloaded.count_products(), n)
        self.assertEqual(reloaded.get_product("P900").price, 124000)
        self.assertIsNone(reloaded.get_product("P001"))
        self.assertEqual(shape(reloaded), shape(c.tree))     # CSV mempertahankan bentuk BST
        self.assertEqual(sorted(p.product_id for p in reloaded.all_products()),
                         sorted(p.product_id for p in c.tree.all_products()))
        self.assertEqual(len(c.dataframe()), n)

    def test_controller_rejects_bad_input_without_side_effects(self):
        c = PriceTreeController(self.csv)
        c.load_initial()
        before = c.tree.count_products()
        for args in (("", "n", "c", 100, 1), ("Z1", "n", "c", "abc", 1),
                     ("Z1", "n", "c", -5, 1), ("Z1", "n", "c", 100, -1),
                     ("P001", "n", "c", 100, 1)):
            with self.assertRaises(PriceTreeError):
                c.add_product(*args)
        self.assertEqual(c.tree.count_products(), before)
        self.assertTrue(c.tree.validate())

    def test_import_invalid_csv_keeps_current_data(self):
        c = PriceTreeController(self.csv)
        c.load_initial()
        before = c.tree.count_products()
        cases = {
            "missing_col.csv": "product_id,name,price\nA,B,100\n",
            "empty.csv": "product_id,name,category,price,stock\n",
            "bad_price.csv": "product_id,name,category,price,stock\nA,B,C,abc,1\n",
            "neg_stock.csv": "product_id,name,category,price,stock\nA,B,C,100,-1\n",
            "dup_id.csv": "product_id,name,category,price,stock\nA,B,C,100,1\nA,B,C,200,1\n",
            "garbage.csv": "",
        }
        for filename, text in cases.items():
            path = self.dir / filename
            path.write_text(text, encoding="utf-8")
            with self.assertRaises(StorageError, msg=filename):
                c.import_csv(path)
        with self.assertRaises(StorageError):
            c.import_csv(self.dir / "tidak_ada.csv")
        self.assertEqual(c.tree.count_products(), before)

    def test_import_export_roundtrip(self):
        c = PriceTreeController(self.csv)
        c.load_initial()
        out = self.dir / "export.csv"
        c.export_csv(out)
        other = PriceTreeController(self.dir / "other.csv")
        count = other.import_csv(out)
        self.assertEqual(count, c.tree.count_products())
        self.assertEqual(other.stats(), c.stats())
        self.assertEqual(shape(other.tree), shape(c.tree))   # bentuk pohon terjaga
        self.assertTrue((self.dir / "other.csv").exists())

    def test_export_empty_dataset(self):
        c = PriceTreeController(self.dir / "new.csv")
        with self.assertRaises(StorageError):
            c.export_csv(self.dir / "x.csv")

    def test_startup_with_missing_csv_is_graceful(self):
        c = PriceTreeController(self.dir / "absent.csv")
        c.load_initial()
        self.assertEqual(c.tree.count_products(), 0)
        self.assertEqual(c.stats()["min_price"], None)

    def test_search_id_is_linear_scan(self):
        c = PriceTreeController(self.csv)
        c.load_initial()
        found = c.search_id("P003")
        self.assertEqual(found["product"].price, 1800000)
        self.assertEqual(c.search_id("ZZZ")["product"], None)
        with self.assertRaises(ValidationError):
            c.search_id("")

    def test_simulation_does_not_mutate_until_applied(self):
        c = PriceTreeController(self.csv)
        c.load_initial()
        before = c.tree.count_products()
        params = dict(product_id="S1", name="Sim", category="T", price=333333, stock=2)
        sim = c.simulate("insert", **params)
        self.assertEqual(c.tree.count_products(), before)
        self.assertTrue(c.apply_simulation("insert", sim, **params))
        self.assertEqual(c.tree.count_products(), before + 1)
        sim = c.simulate("delete", product_id="P003")
        self.assertEqual(c.tree.count_products(), before + 1)
        self.assertTrue(c.apply_simulation("delete", sim, product_id="P003"))
        self.assertTrue(c.tree.validate())

    def test_preorder_reload_reproduces_same_shape(self):
        tree = BinarySearchTree.from_products(read_products_csv(DATASET))
        again = BinarySearchTree.from_products(tree.products_preorder())
        self.assertEqual(shape(tree), shape(again))
        self.assertEqual(tree.height(), again.height())

    def test_write_csv_roundtrip_types(self):
        path = self.dir / "w.csv"
        write_products_csv(path, [P("A1", 1500, "N", "C", 3)])
        (item,) = read_products_csv(path)
        self.assertEqual((item.price, item.stock), (1500, 3))


class TestRenderingSmoke(unittest.TestCase):
    def test_render_all_states(self):
        import matplotlib
        matplotlib.use("Agg")
        from matplotlib.figure import Figure
        from visualizer import compute_layout, render_tree

        t = build(random.Random(3).sample(range(1, 500), 60))
        fig = Figure()
        render_tree(fig, t.snapshot(), states={t.root.price: "current"}, labels={t.root.price: 1},
                    show_legend=True, title="x")
        self.assertGreater(fig.get_size_inches()[0], 3)
        render_tree(Figure(), None)
        # tidak ada node bertumpuk dan anak kiri selalu di kiri parent
        for mode in ("tidy", "inorder"):
            layout = compute_layout(t.snapshot(), mode)
            self.assertEqual(len(layout), t.count_nodes())
            xs = {n.key: n.x for n in layout}
            by_depth = {}
            for n in layout:
                by_depth.setdefault(n.depth, []).append(n.x)
            for depth, values in by_depth.items():
                values.sort()
                for a, b in zip(values, values[1:]):
                    self.assertGreaterEqual(b - a, 1.0 - 1e-9, (mode, depth))
            for n in layout:
                if n.node.left is not None:
                    self.assertLess(xs[id(n.node.left)], n.x)
                if n.node.right is not None:
                    self.assertGreater(xs[id(n.node.right)], n.x)

    def test_node_boxes_match_layout_and_do_not_overlap(self):
        from visualizer import node_boxes
        tree = build(random.Random(9).sample(range(1, 3000), 80))
        boxes = node_boxes(tree.snapshot())
        self.assertEqual(sorted(b[0] for b in boxes), sorted(n.price for n in tree.traverse("inorder")))
        for i, (_, x1, y1, w1, h1) in enumerate(boxes):
            for _, x2, y2, w2, h2 in boxes[i + 1:]:
                overlap_x = abs(x1 - x2) < (w1 + w2) / 2 - 1e-9
                overlap_y = abs(y1 - y2) < (h1 + h2) / 2 - 1e-9
                self.assertFalse(overlap_x and overlap_y)
        self.assertEqual(node_boxes(None), [])

    def test_tidy_layout_is_narrower_than_inorder_for_balanced_tree(self):
        from visualizer import compute_layout
        t = BinarySearchTree.from_products(read_products_csv(DATASET))
        tidy = max(n.x for n in compute_layout(t.snapshot(), "tidy"))
        flat = max(n.x for n in compute_layout(t.snapshot(), "inorder"))
        self.assertLess(tidy, flat * 0.6)

    def test_layout_random_trees_no_overlap(self):
        from visualizer import compute_layout
        rnd = random.Random(11)
        for _ in range(40):
            tree = build(rnd.sample(range(1, 5000), rnd.randint(1, 150)))
            layout = compute_layout(tree.snapshot(), "tidy")
            xs = {n.key: n.x for n in layout}
            seen = {}
            for n in layout:
                for other in seen.get(n.depth, []):
                    self.assertGreaterEqual(abs(other - n.x), 1.0 - 1e-9)
                seen.setdefault(n.depth, []).append(n.x)
                if n.node.left is not None:
                    self.assertLess(xs[id(n.node.left)], n.x)
                if n.node.right is not None:
                    self.assertGreater(xs[id(n.node.right)], n.x)


if __name__ == "__main__":
    unittest.main(verbosity=2)
