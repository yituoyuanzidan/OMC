
from __future__ import annotations

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QStackedWidget, QWidget


class _Placeholder(QWidget):
    def __init__(self):
        super().__init__()
        self._omc_lazy = True


class LazyStack(QStackedWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self._factories = {}
        self._built = set()
        self._pump_index = 0
        self._timer = QTimer(self)
        self._timer.setInterval(30)
        self._timer.timeout.connect(self._pump)


    def add_lazy(self, factory) -> int:
        idx = self.addWidget(_Placeholder())
        self._factories[idx] = factory
        return idx


    def is_built(self, index: int) -> bool:
        return index in self._built or index not in self._factories

    def ensure(self, index: int):
        if index in self._built or index not in self._factories:
            return self.widget(index)
        factory = self._factories.pop(index)
        page = factory()
        old = self.widget(index)
        self.insertWidget(index, page)
        if old is not None and old is not page:
            self.removeWidget(old)
            old.deleteLater()
        self._built.add(index)
        return page

    def setCurrentIndex(self, index: int):
        if 0 <= index < self.count():
            self.ensure(index)
        super().setCurrentIndex(index)


    def start_pump(self):
        self._pump_index = 0
        self._timer.start()

    def _pump(self):
        n = self.count()
        while self._pump_index < n:
            i = self._pump_index
            self._pump_index += 1
            if i in self._built or i not in self._factories:
                continue
            if i == self.currentIndex():
                continue
            try:
                self.ensure(i)
            except Exception:
                pass
            return
        self._timer.stop()
