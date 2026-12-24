import sys
import random
from pathlib import Path
from PyQt5.QtCore import Qt, QTimer, QPointF
from PyQt5.QtGui import QPainter, QPixmap, QColor, QPainterPath, QFont
from PyQt5.QtWidgets import QApplication, QWidget, QMenu

CELL = 16
SCALE = 4
SIZE = CELL * SCALE
WINDOW = SIZE + 40

ANIMS = {
    "sit":   {"base": 22, "cols": [0, 1, 2, 3], "fps": 8,  "loop": False},
    "walk":  {"base": 4,  "cols": [0, 1, 2, 3], "fps": 10, "loop": True},
    "sleep": {"base": 22, "cols": [3],         "fps": 1,  "loop": True},
    "drag":  {"base": 4,  "cols": [0],         "fps": 1,  "loop": True},
}

HEART = QColor(255, 105, 140)
INK = QColor(61, 43, 31)


class Sheet:
    def __init__(self, path):
        self.pix = QPixmap(str(path))
        if self.pix.isNull():
            raise RuntimeError(f"Could not load sprite sheet: {path}")
        self.cache = {}

    def frame(self, row, col):
        key = (row, col)
        if key not in self.cache:
            cell = self.pix.copy(col * CELL, row * CELL, CELL, CELL)
            self.cache[key] = cell.scaled(
                SIZE, SIZE, Qt.KeepAspectRatio, Qt.FastTransformation
            )
        return self.cache[key]


class CatPet(QWidget):
    IDLE, WALK, SLEEP, DRAG = range(4)

    def __init__(self, sheet_path):
        super().__init__()
        self.sheet = Sheet(sheet_path)
        self.setWindowFlags(
            Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool
        )
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WA_NoSystemBackground, True)
        self.setAttribute(Qt.WA_ShowWithoutActivating, True)
        self.resize(WINDOW, WINDOW)

        self.state = self.IDLE
        self.dir = 1
        self.t = 0
        self.idle_time = 0
        self.walk_left = 0
        self.next_act = random.randint(120, 400)
        self.wander = True
        self.drag_off = None
        self.hearts = []

        self.anim = "sit"
        self.frame_i = 0
        self.anim_t = 0.0
        self.anim_done = False

        self.timer = QTimer(self)
        self.timer.timeout.connect(self.tick)
        self.timer.start(33)

        scr = QApplication.primaryScreen().availableGeometry()
        self.move(scr.right() - WINDOW - 80, scr.bottom() - WINDOW - 80)

    def set_anim(self, name):
        self.anim = name
        self.frame_i = 0
        self.anim_t = 0.0
        self.anim_done = False

    def tick(self):
        self.t += 1
        self.hearts = [[x, y - 0.7, l - 1] for x, y, l in self.hearts if l > 1]

        if not self.anim_done:
            spec = ANIMS[self.anim]
            self.anim_t += 1 / 30
            idx = int(self.anim_t * spec["fps"])
            total = len(spec["cols"])
            if idx >= total:
                if spec["loop"]:
                    idx %= total
                else:
                    idx = total - 1
                    self.anim_done = True
            self.frame_i = idx

        if self.state == self.IDLE:
            self.idle_time += 1
            if self.idle_time > 600:
                self.state = self.SLEEP
                self.set_anim("sleep")
            elif self.wander and self.t >= self.next_act:
                self.state = self.WALK
                self.dir = random.choice((-1, 1))
                self.walk_left = random.randint(60, 150)
                self.next_act = self.t + random.randint(200, 500)
                self.set_anim("walk")

        elif self.state == self.WALK:
            self.walk_left -= 1
            scr = QApplication.primaryScreen().availableGeometry()
            nx = self.x() + self.dir
            if nx < scr.left() + 5 or nx > scr.right() - self.width() - 5:
                self.dir *= -1
            else:
                self.move(nx, self.y())
            if self.walk_left <= 0:
                self.state = self.IDLE
                self.idle_time = 0
                self.set_anim("sit")

        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing, True)

        spec = ANIMS[self.anim]
        row = spec["base"] + (6 if self.dir == 1 else 2)
        col = spec["cols"][self.frame_i]
        pix = self.sheet.frame(row, col)

        x = (self.width() - SIZE) // 2
        y = (self.height() - SIZE) // 2 + 4
        p.drawPixmap(x, y, pix)

        for hx, hy, life in self.hearts:
            a = int(255 * min(1.0, life / 45.0))
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(HEART.red(), HEART.green(), HEART.blue(), a))
            hp = QPainterPath()
            hp.moveTo(hx, hy + 5)
            hp.cubicTo(hx - 7, hy - 1, hx - 5, hy - 7, hx, hy - 3)
            hp.cubicTo(hx + 5, hy - 7, hx + 7, hy - 1, hx, hy + 5)
            p.drawPath(hp)

        if self.state == self.SLEEP:
            for i in range(3):
                ph = ((self.t * 0.012) + i * 0.33) % 1.0
                a = int(220 * (1 - ph))
                p.setPen(QColor(INK.red(), INK.green(), INK.blue(), a))
                f = QFont()
                f.setPointSize(int(9 + ph * 9))
                f.setBold(True)
                p.setFont(f)
                p.drawText(QPointF(72 + ph * 14, 30 - ph * 32), "Z")

        p.end()

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton:
            self.drag_off = e.globalPos() - self.pos()
            self.state = self.DRAG
            self.idle_time = 0
            self.set_anim("drag")
            self.hearts.append([WINDOW // 2, 30, 45])
            e.accept()

    def mouseMoveEvent(self, e):
        if self.drag_off is not None and (e.buttons() & Qt.LeftButton):
            self.move(e.globalPos() - self.drag_off)
            e.accept()

    def mouseReleaseEvent(self, e):
        if e.button() == Qt.LeftButton:
            self.drag_off = None
            self.state = self.IDLE
            self.idle_time = 0
            self.set_anim("sit")
            e.accept()

    def contextMenuEvent(self, e):
        menu = QMenu(self)
        a1 = menu.addAction("Wander  " + ("✓" if self.wander else "✗"))
        a2 = menu.addAction("Wake up")
        menu.addSeparator()
        a3 = menu.addAction("Quit")
        r = menu.exec_(e.globalPos())

        if r == a3:
            QApplication.quit()
        elif r == a1:
            self.wander = not self.wander
        elif r == a2:
            self.state = self.IDLE
            self.idle_time = 0
            self.set_anim("sit")


if __name__ == "__main__":
    app = QApplication(sys.argv)
    sheet_path = Path(__file__).parent / "assets" / "Cats" / "orange-00.png"
    cat = CatPet(sheet_path)
    cat.show()
    sys.exit(app.exec_())