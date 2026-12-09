"""Implementasi struktur data Antrean FIFO (First-In, First-Out) dari nol.

Modul ini dibangun murni menggunakan pointer simpul berantai (Singly Linked List)
dengan referensi head (depan) dan tail (belakang) tanpa menggunakan library
struktur data siap pakai seperti collections.deque atau queue.Queue.

Kompleksitas operasi:
- append(item) / enqueue : O(1) waktu konstan.
- popleft()    / dequeue : O(1) waktu konstan.
- __len__()    / ukuran  : O(1) waktu konstan.
"""

from __future__ import annotations

from typing import Generic, Iterator, Optional, TypeVar

T = TypeVar("T")


class _QueueNode(Generic[T]):
    """Simpul internal pada antrean berantai satu arah."""

    __slots__ = ("value", "next")

    def __init__(self, value: T) -> None:
        self.value: T = value
        self.next: Optional[_QueueNode[T]] = None


class FIFOQueue(Generic[T]):
    """Antrean FIFO (First-In, First-Out) berkapasitas dinamis tanpa batas maxlen.

    Tidak pernah membuang elemen secara diam-diam dan menjamin kompleksitas O(1)
    untuk penambahan elemen di belakang (append) serta pengambilan elemen dari
    depan (popleft).
    """

    __slots__ = ("_head", "_tail", "_size")

    def __init__(self) -> None:
        self._head: Optional[_QueueNode[T]] = None
        self._tail: Optional[_QueueNode[T]] = None
        self._size: int = 0

    def append(self, item: T) -> None:
        """Memasukkan satu elemen baru ke bagian belakang antrean (enqueue) dalam O(1)."""
        node = _QueueNode(item)
        if self._tail is None:
            self._head = node
            self._tail = node
        else:
            self._tail.next = node
            self._tail = node
        self._size += 1

    def popleft(self) -> T:
        """Mengeluarkan dan mengembalikan elemen paling depan antrean (dequeue) dalam O(1)."""
        if self._head is None:
            raise IndexError("popleft dari FIFOQueue yang kosong.")
        node = self._head
        nxt = node.next
        self._head = nxt
        if nxt is None:
            self._tail = None
        node.next = None
        self._size -= 1
        return node.value

    def peek(self) -> T:
        """Melihat elemen paling depan tanpa mengeluarkannya dari antrean dalam O(1)."""
        if self._head is None:
            raise IndexError("peek pada FIFOQueue yang kosong.")
        return self._head.value

    def clear(self) -> None:
        """Mengosongkan seluruh isi antrean dalam O(1)."""
        self._head = None
        self._tail = None
        self._size = 0

    def __len__(self) -> int:
        return self._size

    def __bool__(self) -> bool:
        return self._size > 0

    def __iter__(self) -> Iterator[T]:
        cursor = self._head
        while cursor is not None:
            yield cursor.value
            cursor = cursor.next

    def __repr__(self) -> str:
        items = ", ".join(repr(item) for item in self)
        return f"FIFOQueue([{items}])"
