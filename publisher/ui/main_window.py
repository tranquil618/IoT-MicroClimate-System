"""PyQt6 Main Window skeleton for Module B (Publisher GUI).

Member B TODO checklist:
1. 完善连接配置区（Broker IP / Port / Client ID / 连接状态指示灯）
2. 完善数据源导入区（默认加载 shared/sample_data/zones/，支持手动选择目录并展示总条数/空值数/时间范围）
3. 完善发送控制区（勾选 Zone_A/B/C、勾选温湿压、倍速/间隔设置、开始/暂停/单步/重置按钮、进度条）
4. 使用 QTimer 或 QThread 执行周期发包，避免阻塞 UI 主线程
5. 实时滚动日志框展示发出的 Topic + Payload
"""

from __future__ import annotations

from PyQt6.QtWidgets import (
    QApplication,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMainWindow,
    QPushButton,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)


class PublisherMainWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("微气候数据采集与发布端 (MQTT Publisher)")
        self.resize(900, 620)
        self._init_ui()

    def _init_ui(self) -> None:
        root = QWidget()
        layout = QVBoxLayout(root)

        # 1. 连接配置栏（骨架示例）
        conn_row = QHBoxLayout()
        conn_row.addWidget(QLabel("Broker IP:"))
        self.host_input = QLineEdit("127.0.0.1")
        conn_row.addWidget(self.host_input)
        conn_row.addWidget(QLabel("端口:"))
        self.port_input = QLineEdit("1883")
        self.port_input.setFixedWidth(80)
        conn_row.addWidget(self.port_input)
        self.btn_connect = QPushButton("连接 Broker")
        conn_row.addWidget(self.btn_connect)
        layout.addLayout(conn_row)

        # 2. TODO: 数据源加载区 + 区域/指标勾选区 + 倍速控制区
        placeholder = QLabel(
            "TODO (模块 B)：在此补充数据源导入、多区域选择（Zone_A/B/C）、指标勾选、倍速与单步发包控制面板。"
        )
        layout.addWidget(placeholder)

        # 3. 实时发送日志框
        self.log_box = QTextEdit()
        self.log_box.setReadOnly(True)
        self.log_box.append("[INIT] Publisher GUI 骨架已启动，请参照 docs/interface_spec.md 完善逻辑。")
        layout.addWidget(self.log_box)

        self.setCentralWidget(root)


def run_gui() -> None:
    import sys

    app = QApplication(sys.argv)
    win = PublisherMainWindow()
    win.show()
    sys.exit(app.exec())
