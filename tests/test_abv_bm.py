import unittest
from abv_bm.core import OriginalABVBM, ImprovedABVBM, BloomFilter, MerkleTree


class TestABVBM(unittest.TestCase):
    def setUp(self):
        self.data = {"A": "uno", "B": "dos", "C": "tres", "D": "cuatro", "E": "cinco"}
        self.original = OriginalABVBM(self.data)
        self.improved = ImprovedABVBM(self.data, batch_size=2)

    def test_existing_records_are_verified(self):
        for structure in (self.original, self.improved):
            result = structure.query("A")
            self.assertEqual(result.status, "EXISTE Y ES ÍNTEGRO")
            self.assertEqual(result.value, "uno")

    def test_missing_key(self):
        for structure in (self.original, self.improved):
            self.assertEqual(structure.query("NO-ESTA").status, "NO EXISTE")

    def test_empty_filter(self):
        bloom = BloomFilter(10, 0.01)
        self.assertFalse(bloom.might_contain("x"))

    def test_merkle_proof_and_tampering(self):
        records = [b"a", b"b", b"c"]
        tree = MerkleTree(records)
        proof = tree.proof(1)
        self.assertTrue(MerkleTree.verify(b"b", proof, tree.root))
        self.assertFalse(MerkleTree.verify(b"alterado", proof, tree.root))

    def test_invalid_parameters(self):
        with self.assertRaises(ValueError):
            BloomFilter(0)
        with self.assertRaises(ValueError):
            ImprovedABVBM(self.data, batch_size=0)

    def test_empty_dataset_rejected(self):
        with self.assertRaises(ValueError):
            OriginalABVBM({})


if __name__ == "__main__":
    unittest.main()
