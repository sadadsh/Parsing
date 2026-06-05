from __future__ import annotations

import os
from pathlib import Path

from PyQt6.QtCore import QUrl
from PyQt6.QtGui import QDesktopServices
from PyQt6.QtWidgets import (
    QAbstractItemView,
    QApplication,
    QCheckBox,
    QComboBox,
    QFileDialog,
    QFormLayout,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QPlainTextEdit,
    QSpinBox,
    QTableWidget,
    QTableWidgetItem,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from stm32_modular_board_tool.app.app_theme import APP_STYLESHEET
from stm32_modular_board_tool.app.worker import BuildWorker
from stm32_modular_board_tool.app_widgets.lqfp_package_graphics_view import LqfpPackageGraphicsView
from stm32_modular_board_tool.core.app_settings import StoredAppSettings, load_settings, save_settings
from stm32_modular_board_tool.core.paths import ProjectPaths, clear_generated_tree, repo_root_from_file
from stm32_modular_board_tool.core.project_runner import read_dashboard_stats
from stm32_modular_board_tool.database.connection import connect
from stm32_modular_board_tool.models.records import BuildResult, BuildSettings


class MainWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("STM32 Modular Board Tool")
        self.resize(1180, 760)
        self._repo_root = repo_root_from_file()
        self._stored = load_settings()
        self._worker: BuildWorker | None = None
        self._build_ui()
        self._apply_loaded_settings()
        self._refresh_status()

    def _build_ui(self) -> None:
        QApplication.instance().setStyleSheet(APP_STYLESHEET)
        central = QWidget()
        self.setCentralWidget(central)
        root = QVBoxLayout(central)

        self.tabs = QTabWidget()
        root.addWidget(self.tabs)

        self.tabs.addTab(self._settings_tab(), "Run Settings")
        self.tabs.addTab(self._health_tab(), "Database Health")
        self.tabs.addTab(self._visualizer_tab(), "Package Visualizer")
        self.tabs.addTab(self._logs_tab(), "Logs")

    def _settings_tab(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)

        paths_box = QGroupBox("Paths")
        paths_layout = QGridLayout(paths_box)
        self.cube_path_edit = QLineEdit()
        self.output_path_edit = QLineEdit()
        self.database_path_label = QLabel("")
        browse_cube = QPushButton("Choose CubeMX Folder")
        browse_cube.clicked.connect(self._choose_cube_path)
        browse_output = QPushButton("Choose Output Folder")
        browse_output.clicked.connect(self._choose_output_path)
        paths_layout.addWidget(QLabel("STM32CubeMX database folder"), 0, 0)
        paths_layout.addWidget(self.cube_path_edit, 0, 1)
        paths_layout.addWidget(browse_cube, 0, 2)
        paths_layout.addWidget(QLabel("Generated output folder"), 1, 0)
        paths_layout.addWidget(self.output_path_edit, 1, 1)
        paths_layout.addWidget(browse_output, 1, 2)
        paths_layout.addWidget(QLabel("SQLite database"), 2, 0)
        paths_layout.addWidget(self.database_path_label, 2, 1, 1, 2)
        layout.addWidget(paths_box)

        options_box = QGroupBox("Run Options")
        options_layout = QFormLayout(options_box)
        self.lqfp64_check = QCheckBox("LQFP64")
        self.lqfp100_check = QCheckBox("LQFP100")
        package_row = QWidget()
        package_layout = QHBoxLayout(package_row)
        package_layout.setContentsMargins(0, 0, 0, 0)
        package_layout.addWidget(self.lqfp64_check)
        package_layout.addWidget(self.lqfp100_check)
        package_layout.addStretch(1)
        self.rebuild_database_check = QCheckBox("Rebuild SQLite database before import")
        self.export_reports_check = QCheckBox("Reports")
        self.export_kicad_check = QCheckBox("KiCad files")
        self.export_firmware_check = QCheckBox("Firmware/runtime package")
        exports_row = QWidget()
        exports_layout = QHBoxLayout(exports_row)
        exports_layout.setContentsMargins(0, 0, 0, 0)
        exports_layout.addWidget(self.export_reports_check)
        exports_layout.addWidget(self.export_kicad_check)
        exports_layout.addWidget(self.export_firmware_check)
        exports_layout.addStretch(1)
        self.max_mcus_spin = QSpinBox()
        self.max_mcus_spin.setRange(0, 50000)
        self.max_mcus_spin.setSpecialValueText("All")
        options_layout.addRow("Packages", package_row)
        options_layout.addRow("", self.rebuild_database_check)
        options_layout.addRow("Exports", exports_row)
        options_layout.addRow("Max MCUs to import", self.max_mcus_spin)
        layout.addWidget(options_box)

        buttons_box = QGroupBox("Actions")
        buttons_layout = QHBoxLayout(buttons_box)
        self.run_full_button = QPushButton("Run Full Build")
        self.run_full_button.setObjectName("primaryButton")
        self.import_only_button = QPushButton("Import Only")
        self.export_only_button = QPushButton("Export Only")
        self.clear_button = QPushButton("Clear Generated Files")
        self.clear_button.setObjectName("dangerButton")
        self.open_exports_button = QPushButton("Open Exports Folder")
        self.save_button = QPushButton("Save Settings")
        self.run_full_button.clicked.connect(lambda: self._start_worker("full"))
        self.import_only_button.clicked.connect(lambda: self._start_worker("import_only"))
        self.export_only_button.clicked.connect(lambda: self._start_worker("export_only"))
        self.clear_button.clicked.connect(self._clear_generated)
        self.open_exports_button.clicked.connect(self._open_exports)
        self.save_button.clicked.connect(self._save_current_settings)
        for button in (
            self.run_full_button,
            self.import_only_button,
            self.export_only_button,
            self.clear_button,
            self.open_exports_button,
            self.save_button,
        ):
            buttons_layout.addWidget(button)
        buttons_layout.addStretch(1)
        layout.addWidget(buttons_box)
        layout.addStretch(1)
        return page

    def _health_tab(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        stats_box = QGroupBox("Database Stats")
        stats_layout = QFormLayout(stats_box)
        self.stat_labels: dict[str, QLabel] = {}
        for key, label in (
            ("mcu_count", "Imported MCUs"),
            ("lqfp64_count", "LQFP64 MCUs"),
            ("lqfp100_count", "LQFP100 MCUs"),
            ("baseline_pin_count", "Baseline Pins"),
            ("lane_requirement_count", "Lane Requirements"),
            ("hardware_cell_count", "Hardware Cell Templates"),
        ):
            widget = QLabel("0")
            widget.setObjectName("statLabel")
            self.stat_labels[key] = widget
            stats_layout.addRow(label, widget)
        layout.addWidget(stats_box)

        self.mcu_table = QTableWidget(0, 5)
        self.mcu_table.setHorizontalHeaderLabels(["Part", "Package", "Pins", "Score", "Status"])
        self.mcu_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.mcu_table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        layout.addWidget(self.mcu_table)

        refresh = QPushButton("Refresh")
        refresh.clicked.connect(self._refresh_status)
        layout.addWidget(refresh)
        return page

    def _visualizer_tab(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        top = QHBoxLayout()
        self.package_combo = QComboBox()
        self.package_combo.addItems(["LQFP64", "LQFP100"])
        self.package_combo.currentTextChanged.connect(self._refresh_visualizer)
        refresh = QPushButton("Refresh Visualizer")
        refresh.clicked.connect(self._refresh_visualizer)
        top.addWidget(QLabel("Package"))
        top.addWidget(self.package_combo)
        top.addWidget(refresh)
        top.addStretch(1)
        layout.addLayout(top)
        self.package_view = LqfpPackageGraphicsView()
        layout.addWidget(self.package_view)
        return page

    def _logs_tab(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        self.log_edit = QPlainTextEdit()
        self.log_edit.setReadOnly(True)
        layout.addWidget(self.log_edit)
        clear_log = QPushButton("Clear Log")
        clear_log.clicked.connect(self.log_edit.clear)
        layout.addWidget(clear_log)
        return page

    def _apply_loaded_settings(self) -> None:
        self.cube_path_edit.setText(self._stored.cube_db_path)
        self.output_path_edit.setText(self._stored.output_root or str(self._repo_root / "generated"))
        packages = set(self._stored.packages or ["LQFP64", "LQFP100"])
        self.lqfp64_check.setChecked("LQFP64" in packages)
        self.lqfp100_check.setChecked("LQFP100" in packages)
        self.rebuild_database_check.setChecked(self._stored.rebuild_database)
        self.export_reports_check.setChecked(self._stored.export_reports)
        self.export_kicad_check.setChecked(self._stored.export_kicad)
        self.export_firmware_check.setChecked(self._stored.export_firmware)
        self.max_mcus_spin.setValue(self._stored.max_mcus)
        self._update_database_path_label()

    def _choose_cube_path(self) -> None:
        folder = QFileDialog.getExistingDirectory(self, "Choose STM32CubeMX Database Folder", self.cube_path_edit.text() or str(Path.home()))
        if folder:
            self.cube_path_edit.setText(folder)
            self._save_current_settings(silent=True)

    def _choose_output_path(self) -> None:
        folder = QFileDialog.getExistingDirectory(self, "Choose Generated Output Folder", self.output_path_edit.text() or str(self._repo_root / "generated"))
        if folder:
            self.output_path_edit.setText(folder)
            self._update_database_path_label()
            self._save_current_settings(silent=True)

    def _collect_settings(self) -> BuildSettings | None:
        packages: list[str] = []
        if self.lqfp64_check.isChecked():
            packages.append("LQFP64")
        if self.lqfp100_check.isChecked():
            packages.append("LQFP100")
        if not packages:
            QMessageBox.warning(self, "Missing Package", "Select at least one package.")
            return None
        output_root = Path(self.output_path_edit.text().strip() or self._repo_root / "generated")
        return BuildSettings(
            cube_db_path=Path(self.cube_path_edit.text().strip()),
            output_root=output_root,
            selected_packages=tuple(packages),
            rebuild_database=self.rebuild_database_check.isChecked(),
            export_reports=self.export_reports_check.isChecked(),
            export_kicad=self.export_kicad_check.isChecked(),
            export_firmware=self.export_firmware_check.isChecked(),
            max_mcus=int(self.max_mcus_spin.value()),
        )

    def _start_worker(self, mode: str) -> None:
        settings = self._collect_settings()
        if settings is None:
            return
        if mode in {"full", "import_only"}:
            if not settings.cube_db_path.exists() or not settings.cube_db_path.is_dir():
                QMessageBox.warning(self, "Missing CubeMX Folder", "Choose a valid STM32CubeMX database folder first.")
                return
        self._save_current_settings(silent=True)
        self._set_busy(True)
        self.tabs.setCurrentIndex(3)
        self._log(f"Starting {mode.replace('_', ' ')}...")
        self._worker = BuildWorker(settings, mode)  # type: ignore[arg-type]
        self._worker.progress.connect(self._log)
        self._worker.succeeded.connect(self._worker_succeeded)
        self._worker.failed.connect(self._worker_failed)
        self._worker.start()

    def _worker_succeeded(self, result: BuildResult) -> None:
        self._set_busy(False)
        self._log("")
        self._log("Build result:")
        self._log(f"  Database: {result.database_path}")
        self._log(f"  Exports: {result.export_root}")
        self._log(f"  Imported MCUs: {result.imported_mcus}")
        self._log(f"  Source files seen: {result.source_files_seen}")
        self._log(f"  Baseline pins: {result.baseline_pins}")
        self._log(f"  Lane requirements: {result.lane_requirements}")
        self._log(f"  Firmware profiles: {result.firmware_profiles}")
        if result.warnings:
            self._log("  Warnings:")
            for warning in result.warnings[:25]:
                self._log(f"    {warning}")
        self._refresh_status()
        self._refresh_visualizer()

    def _worker_failed(self, message: str) -> None:
        self._set_busy(False)
        self._log(f"Failed: {message}")
        QMessageBox.critical(self, "Build Failed", message)

    def _clear_generated(self) -> None:
        paths = self._paths()
        reply = QMessageBox.question(
            self,
            "Clear Generated Files",
            f"Clear generated files under this folder?\n\n{paths.generated_root}",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if reply != QMessageBox.StandardButton.Yes:
            return
        try:
            clear_generated_tree(paths)
        except Exception as exc:
            QMessageBox.critical(self, "Clear Failed", str(exc))
            return
        self._log(f"Cleared generated files: {paths.generated_root}")
        self._refresh_status()
        self._refresh_visualizer()

    def _open_exports(self) -> None:
        paths = self._paths()
        paths.ensure()
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(paths.export_root)))

    def _save_current_settings(self, silent: bool = False) -> None:
        packages: list[str] = []
        if self.lqfp64_check.isChecked():
            packages.append("LQFP64")
        if self.lqfp100_check.isChecked():
            packages.append("LQFP100")
        save_settings(
            StoredAppSettings(
                cube_db_path=self.cube_path_edit.text().strip(),
                output_root=self.output_path_edit.text().strip(),
                packages=packages,
                rebuild_database=self.rebuild_database_check.isChecked(),
                export_reports=self.export_reports_check.isChecked(),
                export_kicad=self.export_kicad_check.isChecked(),
                export_firmware=self.export_firmware_check.isChecked(),
                max_mcus=int(self.max_mcus_spin.value()),
            )
        )
        self._update_database_path_label()
        if not silent:
            self._log("Settings saved.")

    def _refresh_status(self) -> None:
        paths = self._paths()
        self._update_database_path_label()
        stats = read_dashboard_stats(paths.database_path)
        for key, value in stats.items():
            if key in self.stat_labels:
                self.stat_labels[key].setText(str(value))
        self._load_mcu_table(paths.database_path)

    def _load_mcu_table(self, database_path: Path) -> None:
        self.mcu_table.setRowCount(0)
        if not database_path.exists():
            return
        try:
            with connect(database_path) as conn:
                rows = conn.execute(
                    """
                    SELECT m.part_number, m.package_name, m.pin_count,
                           s.completeness_score, s.validation_status
                    FROM mcu m
                    LEFT JOIN mcu_status s ON s.mcu_id = m.id
                    ORDER BY m.package_name, m.part_number
                    LIMIT 500
                    """
                ).fetchall()
        except Exception as exc:
            self._log(f"Could not read MCU table: {exc}")
            return
        self.mcu_table.setRowCount(len(rows))
        for row_index, row in enumerate(rows):
            values = [
                row["part_number"],
                row["package_name"],
                row["pin_count"],
                row["completeness_score"],
                row["validation_status"],
            ]
            for col, value in enumerate(values):
                self.mcu_table.setItem(row_index, col, QTableWidgetItem("" if value is None else str(value)))
        self.mcu_table.resizeColumnsToContents()

    def _refresh_visualizer(self) -> None:
        self.package_view.load_package(self._paths().database_path, self.package_combo.currentText())

    def _paths(self) -> ProjectPaths:
        output = Path(self.output_path_edit.text().strip() or self._repo_root / "generated")
        return ProjectPaths.from_repo_root(self._repo_root, output)

    def _update_database_path_label(self) -> None:
        self.database_path_label.setText(str(self._paths().database_path))

    def _set_busy(self, busy: bool) -> None:
        for button in (
            self.run_full_button,
            self.import_only_button,
            self.export_only_button,
            self.clear_button,
            self.open_exports_button,
            self.save_button,
        ):
            button.setEnabled(not busy)

    def _log(self, message: str) -> None:
        self.log_edit.appendPlainText(message)
        self.log_edit.verticalScrollBar().setValue(self.log_edit.verticalScrollBar().maximum())

    def closeEvent(self, event) -> None:
        self._save_current_settings(silent=True)
        super().closeEvent(event)
