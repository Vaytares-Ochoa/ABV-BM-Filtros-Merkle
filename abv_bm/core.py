"""Implementación didáctica de ABV-BM: Bloom + árbol de Merkle."""

from __future__ import annotations
import hashlib
import json
import math
from dataclasses import dataclass
from typing import Dict, Iterable, List, Optional, Tuple


def canonical_record(key: str, value: str) -> bytes:
    """Serialización determinista: mismos datos producen exactamente los mismos bytes."""
    return json.dumps(
        {"key": key, "value": value},
        ensure_ascii=False, sort_keys=True, separators=(",", ":")
    ).encode("utf-8")


class BloomFilter:
    """Filtro Bloom con doble hashing derivado de SHA-256."""

    def __init__(self, capacity: int, false_positive_rate: float = 0.01):
        if capacity < 1:
            raise ValueError("capacity debe ser mayor que cero")
        if not 0 < false_positive_rate < 1:
            raise ValueError("false_positive_rate debe estar entre 0 y 1")
        self.capacity = capacity
        self.m = max(8, math.ceil(
            -capacity * math.log(false_positive_rate) / (math.log(2) ** 2)
        ))
        self.k = max(1, round((self.m / capacity) * math.log(2)))
        self.bits = bytearray((self.m + 7) // 8)

    def _positions(self, key: str):
        digest = hashlib.sha256(key.encode("utf-8")).digest()
        h1 = int.from_bytes(digest[:16], "big")
        h2 = int.from_bytes(digest[16:], "big") | 1
        for i in range(self.k):
            yield (h1 + i * h2) % self.m

    def add(self, key: str) -> None:
        for pos in self._positions(key):
            self.bits[pos // 8] |= 1 << (pos % 8)

    def might_contain(self, key: str) -> bool:
        for pos in self._positions(key):
            if not (self.bits[pos // 8] & (1 << (pos % 8))):
                return False
        return True


def leaf_hash(record: bytes) -> bytes:
    """Dominio 0x00 reservado para hojas."""
    return hashlib.sha256(b"\x00" + record).digest()


def parent_hash(left: bytes, right: bytes) -> bytes:
    """Dominio 0x01 reservado para nodos internos."""
    return hashlib.sha256(b"\x01" + left + right).digest()


class MerkleTree:
    """Árbol binario; si un nivel tiene cantidad impar, duplica el último hash."""

    def __init__(self, records: List[bytes]):
        if not records:
            raise ValueError("MerkleTree necesita al menos un registro")
        self.levels: List[List[bytes]] = [[leaf_hash(x) for x in records]]
        while len(self.levels[-1]) > 1:
            current = self.levels[-1]
            next_level = []
            for i in range(0, len(current), 2):
                left = current[i]
                right = current[i + 1] if i + 1 < len(current) else left
                next_level.append(parent_hash(left, right))
            self.levels.append(next_level)

    @property
    def root(self) -> bytes:
        return self.levels[-1][0]

    def proof(self, index: int) -> List[Tuple[bytes, str]]:
        if not 0 <= index < len(self.levels[0]):
            raise IndexError("índice de hoja fuera de rango")
        result = []
        position = index
        for level in self.levels[:-1]:
            sibling = position ^ 1
            if sibling >= len(level):
                sibling = position
            side = "L" if sibling < position else "R"
            result.append((level[sibling], side))
            position //= 2
        return result

    @staticmethod
    def verify(record: bytes, proof: List[Tuple[bytes, str]], trusted_root: bytes) -> bool:
        current = leaf_hash(record)
        for sibling, side in proof:
            current = parent_hash(sibling, current) if side == "L" else parent_hash(current, sibling)
        return current == trusted_root


@dataclass
class QueryResult:
    status: str
    value: Optional[str] = None


class OriginalABVBM:
    """Versión original: un Bloom global y un Merkle global para todos los registros."""

    def __init__(self, records: Dict[str, str], fp_rate: float = 0.01):
        if not records:
            raise ValueError("Se necesita al menos un registro")
        self.records = dict(records)  # Simula el almacenamiento NoSQL.
        self.keys = list(self.records.keys())
        self.index = {key: i for i, key in enumerate(self.keys)}
        self.bloom = BloomFilter(len(records), fp_rate)
        for key in self.keys:
            self.bloom.add(key)
        payloads = [canonical_record(k, self.records[k]) for k in self.keys]
        self.merkle = MerkleTree(payloads)
        self.trusted_root = self.merkle.root  # Simula la raíz anclada en blockchain.

    def query(self, key: str) -> QueryResult:
        if not self.bloom.might_contain(key):
            return QueryResult("NO EXISTE")
        if key not in self.records:
            return QueryResult("INCONSISTENCIA")
        i = self.index[key]
        payload = canonical_record(key, self.records[key])
        if MerkleTree.verify(payload, self.merkle.proof(i), self.trusted_root):
            return QueryResult("EXISTE Y ES ÍNTEGRO", self.records[key])
        return QueryResult("NO VERIFICABLE")


class ImprovedABVBM:
    """
    Mejora por lotes: cada lote tiene su propio Bloom y Merkle.
    Un directorio determinista SHA-256 asigna cada clave a un único lote.
    La consulta revisa solo el lote candidato; las reconstrucciones quedan
    limitadas al lote afectado (O(b), prueba O(log b)).
    """

    def __init__(self, records: Dict[str, str], batch_size: int = 1000,
                 fp_rate: float = 0.01):
        if not records:
            raise ValueError("Se necesita al menos un registro")
        if batch_size < 1:
            raise ValueError("batch_size debe ser mayor que cero")
        self.records = dict(records)
        self.batch_size = batch_size
        self.batch_count = max(1, math.ceil(len(records) / batch_size))
        self.batches: List[dict] = [
            {"records": {}, "keys": [], "index": {}, "bloom": None, "merkle": None}
            for _ in range(self.batch_count)
        ]
        for key, value in self.records.items():
            batch_id = self._batch_id(key)
            batch = self.batches[batch_id]
            batch["records"][key] = value
            batch["keys"].append(key)

        for batch in self.batches:
            keys = batch["keys"]
            if not keys:
                continue
            batch["index"] = {key: i for i, key in enumerate(keys)}
            batch["bloom"] = BloomFilter(len(keys), fp_rate)
            for key in keys:
                batch["bloom"].add(key)
            payloads = [canonical_record(k, batch["records"][k]) for k in keys]
            batch["merkle"] = MerkleTree(payloads)
            batch["trusted_root"] = batch["merkle"].root  # Simula blockchain por lote.

    def _batch_id(self, key: str) -> int:
        digest = hashlib.sha256(key.encode("utf-8")).digest()
        return int.from_bytes(digest[:8], "big") % self.batch_count

    def query(self, key: str) -> QueryResult:
        batch = self.batches[self._batch_id(key)]
        if not batch["keys"] or not batch["bloom"].might_contain(key):
            return QueryResult("NO EXISTE")
        if key not in batch["records"]:
            return QueryResult("INCONSISTENCIA")
        i = batch["index"][key]
        payload = canonical_record(key, batch["records"][key])
        if MerkleTree.verify(payload, batch["merkle"].proof(i), batch["trusted_root"]):
            return QueryResult("EXISTE Y ES ÍNTEGRO", batch["records"][key])
        return QueryResult("NO VERIFICABLE")
