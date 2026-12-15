from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import QDialog, QFrame, QHBoxLayout, QLabel, QPlainTextEdit, QScrollArea, QToolButton, QVBoxLayout, QWidget


BADGES = {
    "Voice Harness": ("#e2e6eb", "#374151", "Local system status"),
    "TK": ("#ffe6a1", "#513800", "Text in Kindroid"),
    "VK": ("#e7d7ff", "#492476", "Voice call in Kindroid"),
    "API": ("#ccebdc", "#164a33", "Text through the API"),
    "?": ("#e2e6eb", "#374151", "History source not reported"),
}


class ChatView(QScrollArea):
    def __init__(self):
        super().__init__()
        self.setWidgetResizable(True)
        self.setAccessibleName("Conversation")
        page = QWidget()
        self.rows = QVBoxLayout(page)
        self.rows.setAlignment(Qt.AlignmentFlag.AlignTop)
        self.setWidget(page)
        self.entries = {}
        self.follow = True
        bar = self.verticalScrollBar()
        bar.rangeChanged.connect(self.follow_range)
        bar.valueChanged.connect(lambda value: setattr(self, "follow", value >= bar.maximum() - 2))

    def follow_range(self, minimum, maximum):
        if self.follow:
            self.verticalScrollBar().setValue(maximum)

    def clear(self):
        for row, _, _ in self.entries.values():
            self.rows.removeWidget(row)
            row.deleteLater()
        self.entries.clear()
        self.follow = True

    def show_tool(self):
        dialog = QDialog(self)
        dialog.setWindowTitle("Tool call")
        viewer = QPlainTextEdit(self.sender().toolTip())
        viewer.setReadOnly(True)
        QVBoxLayout(dialog).addWidget(viewer)
        dialog.resize(460, 300)
        dialog.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        dialog.show()

    def put(self, ident, speaker, origin, text, status="", tool_call=""):
        if ident not in self.entries:
            if len(self.entries) >= 500:
                oldest = next(iter(self.entries))
                row, _, _ = self.entries.pop(oldest)
                self.rows.removeWidget(row)
                row.deleteLater()
            row = QWidget()
            layout = QHBoxLayout(row)
            layout.setContentsMargins(0, 1, 0, 1)
            card = QFrame()
            card.setObjectName("chatCard")
            outgoing = speaker in ("Marc", "Codex")
            bg = "#dfefe7" if outgoing else "#eef0f6"
            card.setStyleSheet(f"QFrame#chatCard {{ background: {bg}; border-radius: 9px; }} QLabel {{ color: #24303a; }}")
            stack = QVBoxLayout(card)
            header = QHBoxLayout()
            stack.addLayout(header)
            color, ink, description = BADGES.get(origin, BADGES["?"])
            badge = QLabel("CCC" if speaker == "System" and origin == "Voice Harness" else origin)
            badge.setTextFormat(Qt.TextFormat.PlainText)
            badge.setToolTip(description)
            badge.setAccessibleName(description)
            badge.setStyleSheet(f"background: {color}; color: {ink}; padding: 1px 5px; border-radius: 4px; font-weight: bold")
            header.addWidget(badge)
            heading = QLabel()
            heading.setTextFormat(Qt.TextFormat.PlainText)
            header.addWidget(heading)
            pill = QToolButton()
            pill.setObjectName("toolCall")
            pill.setText("tool-call")
            pill.setStyleSheet("color: #24574e; background: #d7eee9; padding: 2px 8px; border-radius: 9px")
            pill.clicked.connect(self.show_tool)
            header.addWidget(pill)
            header.addStretch()
            body = QLabel()
            body.setTextFormat(Qt.TextFormat.PlainText)
            body.setWordWrap(True)
            body.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse | Qt.TextInteractionFlag.TextSelectableByKeyboard)
            stack.addWidget(body)
            if outgoing:
                layout.addStretch(1)
            layout.addWidget(card, 4)
            if not outgoing:
                layout.addStretch(1)
            self.rows.addWidget(row)
            self.entries[ident] = row, heading, body
        row, heading, body = self.entries[ident]
        pill = row.findChild(QToolButton, "toolCall")
        pill.setVisible(bool(tool_call))
        pill.setToolTip(tool_call)
        pill.setAccessibleDescription(tool_call)
        heading.setText(f"{speaker} · {status}" if status else speaker)
        body.setText(text)
        body.setVisible(bool(text))
