"""PyQt6 controls for timestamp-based MQTT replay."""

from __future__ import annotations

import sys
from datetime import datetime
from pathlib import Path
from threading import Thread
from time import monotonic

from PyQt6.QtCore import QSignalBlocker, Qt, QTimer, pyqtSignal
from PyQt6.QtGui import QCloseEvent, QTextCursor
from PyQt6.QtWidgets import (
    QApplication,
    QCheckBox,
    QComboBox,
    QFileDialog,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMessageBox,
    QPlainTextEdit,
    QProgressBar,
    QPushButton,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from publisher.data_loader import Dataset, Frame, load_dataset
from publisher.mqtt_client import MqttSession
from shared.protocol import (
    SHARED_DIR,
    build_topic,
    encode_sensor_payload,
    get_zones_map,
)

SAMPLE_DIR = SHARED_DIR / "sample_data" / "zones"
METRIC_LABELS = {"temperature": "温度 (℃)", "humidity": "相对湿度 (%)", "pressure": "气压 (hPa)"}
INTERVALS = {"1×": 1.0, "5×": 0.2, "10×": 0.1}


class PublisherMainWindow(QMainWindow):
    log_received = pyqtSignal(str)
    session_closed = pyqtSignal()

    def __init__(self) -> None:
        super().__init__()
        self.dataset: Dataset | None = None
        self.frames: list[Frame] = []
        self.position = 0
        self.pending: Frame | None = None
        self.reset_pending = False
        self.session: MqttSession | None = None
        self.playing = False
        self.next_due = 0.0
        self.disconnecting = False
        self.exit_requested = False
        self.was_ready = False

        self.setWindowTitle("微气候 MQTT 发布端")
        self.setMinimumSize(780, 590)
        self.resize(960, 720)
        self._build_controls()
        self.log_received.connect(self._append_log)
        self.session_closed.connect(self._finish_disconnect)
        self.timer = QTimer(self)
        self.timer.setTimerType(Qt.TimerType.PreciseTimer)
        self.timer.timeout.connect(self._tick)
        self.timer.start(20)
        if SAMPLE_DIR.is_dir():
            self._load(SAMPLE_DIR)
        else:
            self._refresh_controls()

    def _build_controls(self) -> None:
        root = QWidget()
        root.setObjectName("publisher")
        self.setCentralWidget(root)
        layout = QVBoxLayout(root)
        layout.setContentsMargins(24, 18, 24, 20)
        layout.setSpacing(14)

        heading = QHBoxLayout()
        title = QLabel("微气候数据回放")
        title.setObjectName("title")
        self.connection_status = QLabel()
        heading.addWidget(title)
        heading.addStretch()
        heading.addWidget(self.connection_status)
        layout.addLayout(heading)

        broker_box = QGroupBox("MQTT Broker")
        broker = QHBoxLayout(broker_box)
        self.host_input = QLineEdit("127.0.0.1")
        self.host_input.setAccessibleName("Broker 主机地址")
        self.port_input = QSpinBox()
        self.port_input.setRange(1, 65535)
        self.port_input.setValue(1883)
        self.port_input.setAccessibleName("Broker 端口")
        self.client_id_input = QLineEdit()
        self.client_id_input.setAccessibleName("客户端 ID 前缀")
        self.client_id_input.setPlaceholderText("自动生成")
        self.client_id_input.setToolTip("每个区域都会附加独立后缀，例如 pub-01-Zone_A")
        self.btn_connect = QPushButton("连接")
        self.btn_connect.clicked.connect(self._toggle_connection)
        broker.addWidget(QLabel("主机"))
        broker.addWidget(self.host_input, 3)
        broker.addWidget(QLabel("端口"))
        broker.addWidget(self.port_input)
        broker.addSpacing(10)
        broker.addWidget(QLabel("客户端 ID 前缀"))
        broker.addWidget(self.client_id_input, 2)
        broker.addWidget(self.btn_connect)
        layout.addWidget(broker_box)

        source_box = QGroupBox("数据源")
        source = QVBoxLayout(source_box)
        source_row = QHBoxLayout()
        self.source_path = QLineEdit()
        self.source_path.setReadOnly(True)
        self.source_path.setPlaceholderText("导入 .txt 文件或包含数据的目录")
        self.btn_files = QPushButton("选择文件")
        self.btn_files.clicked.connect(self._choose_files)
        self.btn_folder = QPushButton("选择目录")
        self.btn_folder.clicked.connect(self._choose_folder)
        source_row.addWidget(self.source_path, 1)
        source_row.addWidget(self.btn_files)
        source_row.addWidget(self.btn_folder)
        source.addLayout(source_row)
        self.source_summary = QLabel("尚未导入数据")
        self.source_summary.setWordWrap(True)
        source.addWidget(self.source_summary)
        layout.addWidget(source_box)

        replay_box = QGroupBox("回放控制")
        replay = QVBoxLayout(replay_box)
        filters = QFormLayout()
        station_labels = {key: f"{key}  {cfg['name']}" for key, cfg in get_zones_map().items()}
        self.zone_checks = self._add_checks(filters, "区域", station_labels)
        self.metric_checks = self._add_checks(filters, "指标", METRIC_LABELS)
        replay.addLayout(filters)
        self.selection_summary = QLabel()
        self.selection_summary.setObjectName("selection")
        replay.addWidget(self.selection_summary)
        controls = QHBoxLayout()
        self.speed = QComboBox()
        self.speed.addItems(INTERVALS)
        self.speed.setAccessibleName("回放速率")
        self.speed.setToolTip("1× 每秒回放一个采样时刻")
        self.btn_start = QPushButton("开始")
        self.btn_start.setObjectName("primary")
        self.btn_pause = QPushButton("暂停")
        self.btn_step = QPushButton("单步")
        self.btn_reset = QPushButton("重置")
        self.btn_start.clicked.connect(self._start)
        self.btn_pause.clicked.connect(self._pause)
        self.btn_step.clicked.connect(self._step)
        self.btn_reset.clicked.connect(self._reset)
        controls.addWidget(QLabel("倍速"))
        controls.addWidget(self.speed)
        for button in (self.btn_start, self.btn_pause, self.btn_step, self.btn_reset):
            controls.addWidget(button)
        controls.addStretch()
        self.replay_position = QLabel()
        controls.addWidget(self.replay_position)
        replay.addLayout(controls)
        self.progress = QProgressBar()
        self.progress.setTextVisible(False)
        self.progress.setAccessibleName("回放进度")
        replay.addWidget(self.progress)
        layout.addWidget(replay_box)

        log_header = QHBoxLayout()
        log_header.addWidget(QLabel("实时日志"))
        log_header.addStretch()
        self.current_sample = QLabel()
        log_header.addWidget(self.current_sample)
        layout.addLayout(log_header)
        self.log_box = QPlainTextEdit()
        self.log_box.setReadOnly(True)
        self.log_box.setMaximumBlockCount(1800)
        self.log_box.setLineWrapMode(QPlainTextEdit.LineWrapMode.NoWrap)
        layout.addWidget(self.log_box, 1)

        root.setStyleSheet("""
            QWidget { color: #173141; font-size: 13px; }
            QWidget#publisher { background: #edf3f5; }
            QLabel#title { color: #103747; font-size: 26px; font-weight: bold; }
            QLabel#selection { color: #106b67; font-weight: bold; padding: 4px 0; }
            QGroupBox {
                background: white; border: 1px solid #c6d6dd; border-radius: 7px;
                margin-top: 8px; padding-top: 8px; font-weight: bold;
            }
            QGroupBox::title { subcontrol-origin: margin; left: 12px; padding: 0 4px; }
            QCheckBox { background: white; spacing: 7px; padding: 3px; border-radius: 4px; }
            QCheckBox:checked { color: #075653; background: #e2f4f1; }
            QCheckBox:disabled { color: #617680; }
            QCheckBox::indicator:unchecked {
                width: 12px; height: 12px; border: 1px solid #95acb9; border-radius: 3px;
            }
            QComboBox QAbstractItemView {
                background: white; color: #173141; selection-background-color: #106b67;
                selection-color: white;
            }
            QLineEdit, QSpinBox, QComboBox, QPushButton {
                background: white; border: 1px solid #aebfc8; border-radius: 4px;
                padding: 5px 9px;
            }
            QPushButton:hover { background: #e3f2f1; }
            QPushButton { min-width: 46px; }
            QPushButton#primary { background: #106b67; color: white; }
            QPushButton#primary:hover { background: #075653; }
            QPushButton:disabled, QPushButton#primary:disabled {
                background: #e8eef1; color: #596c77;
            }
            QProgressBar { background: #dfe9eb; border: none; border-radius: 3px; max-height: 7px; }
            QProgressBar::chunk { background: #1d8580; border-radius: 3px; }
            QPlainTextEdit {
                background: #142a35; color: #e1f2f4; border: none; border-radius: 6px;
                padding: 7px;
            }
        """)

    def _add_checks(
        self, layout: QFormLayout, label: str, names: dict[str, str],
    ) -> dict[str, QCheckBox]:
        row = QHBoxLayout()
        checks = {}
        for key, name in names.items():
            box = QCheckBox(name)
            box.toggled.connect(self._refresh_frames)
            checks[key] = box
            row.addWidget(box)
        layout.addRow(label, row)
        return checks

    def _choose_files(self) -> None:
        files, _ = QFileDialog.getOpenFileNames(self, "选择数据文件", "", "数据文件 (*.txt)")
        if files:
            self._load([Path(file) for file in files])

    def _choose_folder(self) -> None:
        folder = QFileDialog.getExistingDirectory(self, "选择数据目录")
        if folder:
            self._load(Path(folder))

    def _load(self, paths: Path | list[Path]) -> None:
        try:
            dataset = load_dataset(paths)
        except (OSError, ValueError) as error:
            self._append_log(f"导入失败 · {error}")
            QMessageBox.warning(self, "导入失败", str(error))
            self._refresh_controls()
            return

        self.dataset = dataset
        series = dataset.series
        for checks, index in ((self.zone_checks, 0), (self.metric_checks, 1)):
            for value, box in checks.items():
                available = any(key[index] == value for key in series)
                with QSignalBlocker(box):
                    box.setChecked(available)

        if paths == SAMPLE_DIR:
            label = "内置样本 · 三区温度、湿度与气压"
        else:
            label = str(paths) if isinstance(paths, Path) else "，".join(str(p) for p in paths)
        self.source_path.setText(label)
        self.source_path.setCursorPosition(0)
        self.source_path.setToolTip(label)
        total, empty = dataset.source_counts()
        origin = "原始文件" if dataset.from_raw else "分区文件"
        summary = f"{origin}共 {total:,} 条，含空值 {empty:,} 条"
        if dataset.from_raw:
            summary += "，已按区域配置生成 B、C 区数据"
        self.source_summary.setText(summary)
        self._append_log(summary)
        self._refresh_frames()

    def _refresh_frames(self) -> None:
        zones = [key for key, box in self.zone_checks.items() if box.isChecked()]
        metrics = [key for key, box in self.metric_checks.items() if box.isChecked()]
        self.frames = self.dataset.frames(zones, metrics) if self.dataset else []
        if self.frames:
            total = sum(len(frame.readings) for frame in self.frames)
            empty = sum(item.value == "" for frame in self.frames for item in frame.readings)
            first, last = self.frames[0].timestamp, self.frames[-1].timestamp
            self.selection_summary.setText(
                f"已选 {total:,} 条，含空值 {empty:,} 条　　{first} 至 {last}"
            )
        else:
            self.selection_summary.setText("请选择有数据的区域和指标")
        self.position = 0
        self._refresh_controls()

    def _toggle_connection(self) -> None:
        if self.session is not None:
            self._begin_disconnect()
            return
        host = self.host_input.text().strip()
        if not host:
            QMessageBox.warning(self, "缺少主机", "请输入 Broker 主机名或 IP 地址。")
            self.host_input.setFocus()
            return
        zones = [key for key, box in self.zone_checks.items() if box.isChecked()]
        session = MqttSession(self.log_received.emit)
        try:
            session.connect(
                host, self.port_input.value(), zones, client_id_prefix=self.client_id_input.text(),
            )
        except (OSError, ValueError, RuntimeError) as error:
            self._append_log(f"连接失败 · {error}")
            QMessageBox.warning(self, "连接失败", str(error))
            return
        self.session = session
        self.was_ready = False
        self._refresh_controls()

    def _begin_disconnect(self) -> None:
        if self.disconnecting or self.session is None:
            return
        self.playing = False
        self.disconnecting = True
        self._refresh_controls()
        session = self.session

        def close_session() -> None:
            try:
                session.close()
            finally:
                self.session_closed.emit()

        Thread(target=close_session, name="mqtt-shutdown").start()

    def _finish_disconnect(self) -> None:
        self.session = None
        self.pending = None
        self.disconnecting = False
        if self.reset_pending:
            self._reset()
        else:
            self._refresh_controls()
        if self.exit_requested:
            self.close()

    def _start(self) -> None:
        self.playing = True
        self.next_due = monotonic()
        self._append_log(f"开始回放 · {self.speed.currentText()}")
        self._refresh_controls()

    def _pause(self) -> None:
        self.playing = False
        self._append_log("已暂停回放，等待当前时刻确认" if self.pending else "已暂停回放")
        self._refresh_controls()

    def _step(self) -> None:
        self.pending = self.frames[self.position]
        self._refresh_controls()

    def _reset(self) -> None:
        self.playing = False
        # A QoS 1 publication already handed to Paho can still be acknowledged.
        self.reset_pending = self.pending is not None
        if self.reset_pending:
            self._append_log("等待当前时刻确认后重置")
        else:
            self.position = 0
            self._append_log("已重置到首个采样时刻")
        self._refresh_controls()

    def _tick(self) -> None:
        if self.session is None or self.disconnecting:
            return
        ready = self.session.is_ready
        if ready != self.was_ready:
            self.was_ready = ready
            self._refresh_controls()
        if not ready:
            return

        now = monotonic()
        if self.pending is None and self.playing and now >= self.next_due:
            self.pending = self.frames[self.position]
            interval = INTERVALS[self.speed.currentText()]
            self.next_due += interval
            if self.next_due <= now:
                self.next_due = now + interval
        if self.pending is None or not self.session.publish_frame(self.pending):
            return

        frame = self.pending
        self.pending = None
        self.position += 1
        self._append_log("\n".join(
            f"{build_topic(reading.zone_id, reading.metric)}  "
            f"{encode_sensor_payload(frame.timestamp, reading.value)}"
            for reading in frame.readings
        ))
        if self.reset_pending:
            self._reset()
            return
        if self.position == len(self.frames):
            self.playing = False
            self._append_log("回放完成")
        self._refresh_controls()

    def _refresh_controls(self) -> None:
        active = self.session is not None
        ready = active and self.session.is_ready and not self.disconnecting
        idle = not self.playing and self.pending is None and not self.disconnecting
        has_data = self.position < len(self.frames)
        selectable = self.dataset.series if self.dataset else {}
        self.btn_connect.setText("断开" if active else "连接")
        self.btn_connect.setEnabled(not self.disconnecting and (active or bool(self.frames)))
        for field in (self.host_input, self.port_input, self.client_id_input, self.btn_folder, self.btn_files):
            field.setEnabled(not active)
        for zone, box in self.zone_checks.items():
            box.setEnabled(not active and any(key[0] == zone for key in selectable))
        for metric, box in self.metric_checks.items():
            box.setEnabled(idle and any(key[1] == metric for key in selectable))
        self.btn_start.setEnabled(ready and idle and has_data)
        self.btn_start.setText("继续" if idle and self.position and has_data else "开始")
        self.btn_step.setEnabled(ready and idle and has_data)
        self.btn_pause.setEnabled(self.playing)
        can_reset = self.playing or self.position > 0 or self.pending is not None
        self.btn_reset.setEnabled(can_reset and not self.disconnecting and not self.reset_pending)
        self.progress.setRange(0, max(1, len(self.frames)))
        self.progress.setValue(self.position)
        self.replay_position.setText(f"{self.position:,} / {len(self.frames):,} 个采样时刻")
        sample = self.frames[self.position - 1].timestamp if self.position else ""
        self.current_sample.setText(f"最近确认的采样时间  {sample}" if sample else "")

        if self.disconnecting:
            status, color = "正在断开", "#896317"
        elif ready:
            status, color = "已连接", "#106b67"
        elif active:
            status, color = "连接中 / 重连中", "#896317"
        else:
            status, color = "未连接", "#526775"
        self.connection_status.setText(f"●  {status}")
        self.connection_status.setStyleSheet(f"color: {color};")

    def _append_log(self, message: str) -> None:
        stamp = datetime.now().strftime("%H:%M:%S")
        self.log_box.appendPlainText(f"[{stamp}] {message}")
        self.log_box.moveCursor(QTextCursor.MoveOperation.End)

    def closeEvent(self, event: QCloseEvent) -> None:
        if self.session is not None:
            event.ignore()
            self.exit_requested = True
            self._begin_disconnect()
            return
        event.accept()


def run_gui() -> int:
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    window = PublisherMainWindow()
    window.show()
    return app.exec()
