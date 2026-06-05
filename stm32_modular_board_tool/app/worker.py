from __future__ import annotations

from PyQt6.QtCore import QThread, pyqtSignal

from stm32_modular_board_tool.core.project_runner import BuildMode, run_project
from stm32_modular_board_tool.models.records import BuildResult, BuildSettings


class BuildWorker(QThread):
    progress = pyqtSignal(str)
    succeeded = pyqtSignal(object)
    failed = pyqtSignal(str)

    def __init__(self, settings: BuildSettings, mode: BuildMode) -> None:
        super().__init__()
        self._settings = settings
        self._mode = mode

    def run(self) -> None:
        try:
            result: BuildResult = run_project(self._settings, self._mode, self.progress.emit)
        except Exception as exc:
            self.failed.emit(str(exc))
            return
        self.succeeded.emit(result)
